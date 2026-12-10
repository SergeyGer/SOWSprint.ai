#!/usr/bin/env python
"""Check the interface's rendered output and palette; write an artefact.

Exit codes: 0 passed, 1 failed. The artefact is written even on success, because a report that only
exists when something is wrong gives a reader nothing to compare against.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.testing.ui_quality import suite


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json", type=pathlib.Path, default=pathlib.Path("data/ui-quality/report.json")
    )
    args = parser.parse_args(argv)

    report = suite()
    print(report.render())

    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report.as_dict(), indent=2, sort_keys=True) + "\n")
    print(f"\nartefact written to {args.json}")
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
