#!/usr/bin/env python
"""Deterministically write the Scenario B offline fixtures.

This script makes no network or provider call.  It writes only under
``docs/fin-509/scenario-b`` and only files whose names are defined by the Scenario B builder.
Use ``--write`` to materialise them; without it, the script lists what it would write.
"""

from __future__ import annotations

import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.review.scenario_b import (  # noqa: E402
    build_derived_fixtures,
    load_source_scenario_b,
    scenario_b_dir,
)
from sowsprint.review.scenario_b_fixtures import build_source_fixtures  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write",
        action="store_true",
        help="write the generated fixtures under docs/fin-509/scenario-b",
    )
    args = parser.parse_args(argv)
    target = scenario_b_dir()
    source_files = build_source_fixtures()
    print(f"Scenario B fixture directory: {target.relative_to(ROOT)}")
    print(f"Deterministic source fixtures: {len(source_files)}")
    for relative in sorted(source_files):
        print(f"  source  {relative}")
    if not args.write:
        print("Dry listing only; pass --write to materialise the fixtures.")
        return 0

    for relative, text in source_files.items():
        path = target / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    scenario = load_source_scenario_b(target)
    derived = build_derived_fixtures(scenario)
    for relative, text in derived.items():
        path = target / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(f"  derived {relative}")
    print("Scenario B fixtures written. No live/model/network call was made.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
