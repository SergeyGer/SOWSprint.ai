#!/usr/bin/env python
"""Write the adversarial case set and check it against its own pair structure.

Every case belongs to a pair except the missing-evidence ones, and a pair must give its two variants
**different** verdicts — otherwise it is not testing the dimension it names.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.eval.adversarial import (
    as_jsonl,
    build,
    disclosure,
    group_counts,
    pair_integrity,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "data" / "golden" / "adversarial.jsonl"

REQUIRED_MINIMUMS = {
    "exception": 30,
    "supersession_and_conflict": 20,
    "missing_evidence": 15,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=pathlib.Path, default=DEFAULT_OUT)
    parser.add_argument("--check", action="store_true", help="verify an existing file, write nothing")
    args = parser.parse_args(argv)

    cases = build()
    counts = group_counts(cases)
    supersession_and_conflict = counts.get("supersession", 0) + counts.get("conflict", 0)
    delivered = {
        "exception": counts.get("exception", 0),
        "supersession_and_conflict": supersession_and_conflict,
        "missing_evidence": counts.get("missing_evidence", 0),
    }

    problems: list[str] = []
    for group, minimum in REQUIRED_MINIMUMS.items():
        if delivered[group] < minimum:
            problems.append(f"{group}: {delivered[group]} cases, the specification requires {minimum}")
    problems.extend(pair_integrity(cases))

    payload = {
        "synthetic": True,
        "note": "Adversarial paired cases. Every label states what a careful reader should conclude.",
        "disclosure": disclosure(),
        "counts": {**counts, "total": len(cases), "minimums": REQUIRED_MINIMUMS, "delivered": delivered},
        "cases": [case.as_dict() for case in cases],
    }

    if not args.check:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(as_jsonl(cases), encoding="utf-8")
        (args.out.parent / "adversarial.meta.json").write_text(
            json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"  wrote {len(cases)} case(s) to {args.out}")

    if problems:
        print(f"  ✗ {len(problems)} problem(s):")
        for problem in problems:
            print(f"    ! {problem}")
        return 1

    print(
        f"  ✓ {len(cases)} cases — exception/reference {delivered['exception']}, "
        f"supersession/conflict {delivered['supersession_and_conflict']}, "
        f"missing-evidence {delivered['missing_evidence']}; every pair differs"
    )
    dimensions = sorted({case.dimension.value for case in cases})
    print(f"    dimensions: {', '.join(dimensions)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
