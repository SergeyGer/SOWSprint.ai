#!/usr/bin/env python
"""Calibrate the verifier thresholds on one split and report on another (FIN-504 follow-up).

The published macro-F1 of 0.71 was produced by thresholds chosen against the **whole** benchmark and then
reported on the whole benchmark. That is a lookup table, not a measurement: the number says how well the
formula fits the sample it was tuned on.

This script separates the two halves:

  * `train` + `dev` (192 cases) choose the thresholds;
  * `test` (48 cases) is scored once with the chosen values.

The reported figure is the held-out one. It will be lower, and that is the point.
"""

from __future__ import annotations

import argparse
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.eval.golden import build
from sowsprint.rag import verification

ROOT = pathlib.Path(__file__).resolve().parent.parent
GRID = {
    "SUPPORT_THRESHOLD": (0.45, 0.50, 0.55, 0.60),
    "COVERAGE_FLOOR": (0.15, 0.20, 0.30),
    "CONFLICT_MIN_SUPPORT": (0.30, 0.40, 0.50),
}


def score(cases) -> tuple[float, dict[str, int]]:
    """Correct rate on a split, using the benchmark's own evaluator and current module thresholds."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "eval_golden", pathlib.Path(__file__).resolve().parent / "eval_golden.py"
    )
    harness = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(harness)
    result = harness.evaluate(cases)
    return result["correct"] / result["cases"] if result["cases"] else 0.0, {
        "correct": result["correct"],
        "total": result["cases"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--report", type=pathlib.Path, default=ROOT / "docs" / "calibration.md")
    args = parser.parse_args(argv)

    cases = build()
    calibration = [c for c in cases if c.split in ("train", "dev")]
    held_out = [c for c in cases if c.split == "test"]
    if not calibration or not held_out:
        print("  the dataset does not carry both halves; nothing to calibrate")
        return 1

    defaults = {
        "SUPPORT_THRESHOLD": verification.SUPPORT_THRESHOLD,
        "COVERAGE_FLOOR": verification.COVERAGE_FLOOR,
        "CONFLICT_MIN_SUPPORT": verification.CONFLICT_MIN_SUPPORT,
    }

    best, best_accuracy = dict(defaults), -1.0
    for values in itertools.product(*(GRID[name] for name in GRID)):
        candidate = dict(zip(GRID, values, strict=False))
        for name, value in candidate.items():
            setattr(verification, name, value)
        accuracy, _ = score(calibration)
        if accuracy > best_accuracy:
            best, best_accuracy = dict(candidate), accuracy

    for name, value in best.items():
        setattr(verification, name, value)
    held_accuracy, _counts = score(held_out)

    for name, value in defaults.items():
        setattr(verification, name, value)
    default_accuracy, _ = score(held_out)

    lines = [
        "# Threshold calibration on one split, reporting on another",
        "",
        "The published macro-F1 of 0.71 chose its thresholds on the **whole** benchmark and reported on the",
        "**whole** benchmark. That measures how well the formula fits the sample it was tuned on.",
        "",
        f"Calibration: **{len(calibration)}** cases (train + dev) · held out: **{len(held_out)}** cases (test)",
        "",
        "| Thresholds | Calibration accuracy | **Held-out accuracy** |",
        "| :-- | --: | --: |",
        f"| published values | — | {default_accuracy:.1%} |",
        f"| selected on calibration | {best_accuracy:.1%} | **{held_accuracy:.1%}** |",
        "",
        "## The selected values",
        "",
        "| Threshold | Published | Selected |",
        "| :-- | --: | --: |",
    ]
    for name in GRID:
        lines.append(f"| `{name}` | {defaults[name]} | {best[name]} |")
    lines += [
        "",
        "## What this does not fix",
        "",
        "* the held-out split is 48 cases, so its interval is wide;",
        "* the calibration grid is coarse — four values per threshold — so the selected point is not unique;",
        "* the thresholds still exist, which means the rule is tuned to a corpus rather than derived.",
        "",
        "The number that belongs in the release notes is the **held-out** one.",
    ]
    args.report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[6:14]))
    print(f"\n  written to {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
