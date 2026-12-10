#!/usr/bin/env python
"""Write, validate or reproduce an evidence report.

Three operations, each usable on a machine with none of this software's state:

| Command | What it does |
| :-- | :-- |
| `--fixture PATH` | write the fixture report, used by the tests and the Wiki |
| `--validate PATH` | check a report against the published schema and its integrity digest |
| `--reproduce PATH` | re-render from the snapshot inside the report and compare bytes |

Exit codes: 0 clean, 1 a problem was found, 2 the file could not be read.

Authorisation
-------------
The **full** profile quotes the contract, so writing one requires an actor id: an export without an
attributable reader is a leak with no trail. The **redacted** profile carries no contract text and
needs no actor.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.export.evidence import (
    SCHEMA,
    ClaimRecord,
    EvidenceRef,
    RedactionProfile,
    Snapshot,
    render,
    reproduce,
    verify_integrity,
)

SCHEMA_PATH = pathlib.Path(__file__).resolve().parent.parent / "schemas" / "evidence-report-v1.json"


def _fixture_snapshot() -> Snapshot:
    return Snapshot(
        run_id="fixture-run-001",
        revision=2,
        snapshot_hash="fixture-snapshot-digest",
        corpus="bundled",
        jurisdiction="EU",
        claims=(
            ClaimRecord(
                claim_id="c1-1",
                clause_id="c1",
                text="The Supplier shall process Personal Data only on documented instructions.",
                status="supported",
                evidence_class="stated",
                modality="mandatory",
                roles=("obligation", "definition"),
                rationale="evidence covers the claim",
                evidence=(
                    EvidenceRef("eu-gdpr-process-1", "Clause 3 — Processing", "The processor shall process only on documented instructions.", True),
                ),
            ),
            ClaimRecord(
                claim_id="c2-1",
                clause_id="c2",
                text="The Supplier shall notify the Client within 30 days of a breach.",
                status="contradicted",
                evidence_class="stated",
                modality="mandatory",
                roles=("obligation",),
                rationale="the corpus states 60 days for this obligation",
                evidence=(
                    EvidenceRef("eu-breach-notice-2", "Clause 4 — Breach notification", "The Supplier shall notify within 60 days.", True),
                    EvidenceRef("eu-breach-old-1", "Clause 4 (previous revision)", "Notify within 30 days.", False, "superseded revision"),
                ),
            ),
            ClaimRecord(
                claim_id="c3-1",
                clause_id="c3",
                text="Liability is capped at the fees paid in the preceding 12 months.",
                status="missing_evidence",
                evidence_class="stated",
                modality="mandatory",
                roles=("obligation",),
                rationale="no passage in the corpus addresses a liability cap",
                evidence=(),
            ),
        ),
        limitations=(
            "The corpus is the bundled set, not the customer's own.",
            "Labels were generated, not reviewed by a person.",
            "This report measures agreement with the corpus, not legal correctness.",
        ),
    )


def _validate(payload: dict) -> list[str]:
    problems = verify_integrity(payload)
    try:
        import jsonschema
    except ImportError:  # pragma: no cover - jsonschema is a dev dependency
        problems.append("jsonschema is not installed, so the schema could not be checked")
        return problems
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8")) if SCHEMA_PATH.is_file() else SCHEMA
    try:
        jsonschema.validate(payload, schema)
    except jsonschema.ValidationError as exc:
        problems.append(f"schema validation failed at {list(exc.absolute_path) or '/'}: {exc.message}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--fixture", type=pathlib.Path, help="write the fixture report")
    action.add_argument("--validate", type=pathlib.Path, help="check an existing report")
    action.add_argument("--reproduce", type=pathlib.Path, help="re-render from the snapshot and compare")
    parser.add_argument("--csv", type=pathlib.Path, help="also write the CSV")
    parser.add_argument(
        "--profile", choices=[p.value for p in RedactionProfile], default=RedactionProfile.FULL.value
    )
    parser.add_argument("--actor", default="", help="who is exporting; required for the full profile")
    args = parser.parse_args(argv)

    profile = RedactionProfile(args.profile)

    if args.fixture:
        if profile is RedactionProfile.FULL and not args.actor:
            print("  ✗ the full profile quotes the contract: name the actor with --actor", file=sys.stderr)
            return 2
        report = render(_fixture_snapshot(), profile=profile)
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(report.as_json(), encoding="utf-8")
        print(f"  ✓ wrote {args.fixture} ({profile.description})")
        print(f"    integrity {report.integrity[:16]}…")
        if args.csv:
            args.csv.parent.mkdir(parents=True, exist_ok=True)
            args.csv.write_text(report.as_csv(), encoding="utf-8")
            print(f"    CSV {args.csv}")
        return 0

    target: pathlib.Path = args.validate or args.reproduce
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"  ✗ cannot read {target}: {exc}", file=sys.stderr)
        return 2

    if args.validate:
        problems = _validate(payload)
        if problems:
            print(f"  ✗ {target.name} does not validate:")
            for problem in problems:
                print(f"    ! {problem}")
            return 1
        print(f"  ✓ {target.name} validates against {SCHEMA.get('$id')}")
        print(f"    schema v{payload.get('schema_version')} · {payload.get('summary', {}).get('claims')} claim(s) · "
              f"profile {payload.get('profile')}")
        return 0

    rebuilt = reproduce(payload)
    if rebuilt.as_json() == target.read_text(encoding="utf-8"):
        print(f"  ✓ {target.name} reproduces byte-identically from its snapshot")
        return 0
    print(f"  ✗ {target.name} does not reproduce from its snapshot", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
