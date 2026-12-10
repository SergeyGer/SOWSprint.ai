#!/usr/bin/env python
"""Write or check a review export.

An export is a file that leaves the building. Two things follow:

* it is written **without the application, the database or the vector store** being needed to read
  it — `--verify` imports nothing from this package beyond the export format itself;
* it is **checked against its own manifest**, so an edited export is detectable by whoever receives
  it, not only by whoever produced it.

Usage::

    python scripts/export_review.py --verify review.json
    python scripts/export_review.py --demo --json out/review.json

Exit codes: 0 clean, 1 a problem was found, 2 the file could not be read.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.export.review import (
    DecisionSummary,
    ExportFinding,
    Locator,
    ReviewExport,
    label_for,
    verify_export,
)


def _demo() -> ReviewExport:
    """A representative export, so the format can be inspected without a run."""
    return ReviewExport(
        run_id="demo-run",
        label=label_for(mode="dry_run", decision=""),
        revision=1,
        snapshot_hash="demo-snapshot",
        corpus="bundled",
        jurisdiction="EU",
        mode="dry_run",
        findings=[
            ExportFinding(
                clause_id="c2",
                severity="blocking",
                status="contradicted",
                detail="The draft states 30 days; the corpus states 60 for the same obligation.",
                source_excerpt="The Supplier shall notify the Client within 60 days of a breach.",
                locator=Locator(location="Clause 4", version=1, chunk_id="eu-breach-011", citation="Clause 4 — Breach"),
                suggestion="Align the notification period with the corpus.",
            )
        ],
        decision=DecisionSummary(),
        limitations=[
            "The corpus is the bundled set, not the customer's own.",
            "Labels were generated, not reviewed by a person.",
        ],
        planned_actions=[],
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("path", nargs="?", type=pathlib.Path, help="export file to check")
    parser.add_argument("--verify", action="store_true", help="check an existing export")
    parser.add_argument("--demo", action="store_true", help="write a representative export")
    parser.add_argument("--json", type=pathlib.Path, help="where to write the export")
    parser.add_argument("--csv", type=pathlib.Path, help="also write a CSV of the findings")
    parser.add_argument("--markdown", type=pathlib.Path, help="also write the readable form")
    args = parser.parse_args(argv)

    if args.verify:
        if args.path is None:
            print("  ✗ --verify needs a file", file=sys.stderr)
            return 2
        try:
            payload = json.loads(args.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"  ✗ cannot read {args.path}: {exc}", file=sys.stderr)
            return 2
        problems = verify_export(payload)
        if problems:
            print(f"  ✗ {args.path.name} does not check out:")
            for problem in problems:
                print(f"    ! {problem}")
            return 1
        manifest = payload.get("manifest", {})
        print(f"  ✓ {args.path.name} checks out")
        print(f"    run {manifest.get('run_id')} · revision {manifest.get('revision')} · "
              f"{manifest.get('findings')} finding(s) · {manifest.get('label')}")
        print(f"    digest {payload.get('manifest_digest')}")
        return 0

    if not args.demo:
        parser.error("pass --demo to write one, or --verify to check one")

    export = _demo()
    written: list[str] = []
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(export.render_json(), encoding="utf-8")
        written.append(str(args.json))
    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        args.csv.write_text(export.render_csv(), encoding="utf-8")
        written.append(str(args.csv))
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(export.render_markdown(), encoding="utf-8")
        written.append(str(args.markdown))

    print(export.render_markdown())
    for item in written:
        print(f"written to {item}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
