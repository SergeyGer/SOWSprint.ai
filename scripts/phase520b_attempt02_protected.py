#!/usr/bin/env python3
"""Before/after hash evidence for the protected Scenario B state (Attempt 02)."""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sqlite3
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import phase520b_attempt02_common as a02  # noqa: E402

from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_phase520b_attempt02 as attempt  # noqa: E402

BASELINE = a02.ATTEMPT02_PROTECTED_BASELINE


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def protected_files() -> list[pathlib.Path]:
    files: list[pathlib.Path] = [
        ROOT / "data" / "scenario_b_live" / "runs.db",
        ROOT / "data" / "scenario_b_live" / "clarifications.db",
        ROOT / "docs" / "fin-509" / "phase5.12b-budget.json",
    ]
    files.extend(
        path
        for path in sorted(
            (ROOT / "data" / "scenario_b_live" / "audit-trail").rglob("*")
        )
        if path.is_file()
    )
    for pattern in (
        "docs/fin-509/phase5.20b-*",
        "docs/fin-509/phase5.20a1-*",
        "docs/fin-509/phase5.20a-*",
        "docs/fin-509/scenario-b/*",
    ):
        for path in sorted(ROOT.glob(pattern)):
            if not path.is_file():
                continue
            if path.name.startswith("phase5.20b-attempt02-"):
                continue
            files.append(path)
    # Stable de-duplication.
    seen: set[pathlib.Path] = set()
    unique: list[pathlib.Path] = []
    for path in files:
        if path in seen or not path.is_file():
            continue
        seen.add(path)
        unique.append(path)
    return unique


def _logical_state() -> dict[str, Any]:
    paths = a02.live_paths()
    row = attempt.read_revision_row(paths.runs_db)
    run = attempt.read_run_row(paths.runs_db)
    audit = trail_summary(paths.audit_root)
    clarifications = clarifications_summary(paths.clarifications_db)
    return {
        "row9": {
            "status": row.get("status"),
            "audit_passed": row.get("audit_passed"),
            "audit_id": row.get("audit_id"),
            "snapshot_hash": row.get("snapshot_hash"),
            "reason": row.get("reason"),
            "audit_report_sha256": a02.json_sha(row.get("audit_report") or {}),
            "document_sha256": a02.json_sha(row.get("document") or {}),
        },
        "run": {
            "status": run.get("status"),
            "stage": run.get("stage"),
            "current_version": run.get("current_version"),
            "cost_usd": run.get("cost_usd"),
            "halt_reason": run.get("halt_reason"),
        },
        "audit_trail": audit,
        "clarifications": clarifications,
    }


def trail_summary(root: pathlib.Path) -> dict[str, Any]:
    from sowsprint.review import scenario_b_audit_trail as trail

    records = trail.list_audit_records(root)
    verification = trail.verify_audit_store(root)
    return {
        "record_count": len(records),
        "entry_ids": [str(record.get("audit_entry_id") or "") for record in records],
        "revision_9_entry_ids": [
            str(record.get("audit_entry_id") or "")
            for record in records
            if int((record.get("identifiers") or {}).get("revision") or 0) == 9
        ],
        "verify_ok": bool(verification.get("ok")),
    }


def clarifications_summary(path: pathlib.Path) -> dict[str, Any]:
    with sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True) as connection:
        rows = connection.execute(
            "SELECT status, COUNT(*) FROM clarification_requests WHERE run_id = ? GROUP BY status",
            (sb.LIVE_RUN_ID,),
        ).fetchall()
    statuses = {str(row[0]): int(row[1]) for row in rows}
    return {"total": sum(statuses.values()), "statuses": statuses}


def snapshot() -> dict[str, Any]:
    files = protected_files()
    return {
        "phase": attempt.PHASE,
        "attempt": attempt.ATTEMPT_NUMBER,
        "generated_at_utc": attempt.utc_now(),
        "file_count": len(files),
        "files": {
            str(path.relative_to(ROOT)): {
                "sha256": sha256(path),
                "size": path.stat().st_size,
            }
            for path in files
        },
        "logical_state": _logical_state(),
        "core_hashes": {
            "runs_db_sha256": sha256(ROOT / "data" / "scenario_b_live" / "runs.db"),
            "clarifications_db_sha256": sha256(
                ROOT / "data" / "scenario_b_live" / "clarifications.db"
            ),
            "audit_trail_sha256": a02.sha256_tree(
                ROOT / "data" / "scenario_b_live" / "audit-trail"
            ),
            "budget_ledger_sha256": sha256(
                ROOT / "docs" / "fin-509" / "phase5.12b-budget.json"
            ),
            "old_authorization_sha256": sha256(
                ROOT / "docs" / "fin-509" / "phase5.20b-owner-authorization.json"
            ),
            "old_journal_sha256": sha256(
                ROOT / "docs" / "fin-509" / "phase5.20b-call-journal.jsonl"
            ),
        },
    }


def compare(baseline_path: pathlib.Path = BASELINE) -> dict[str, Any]:
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    current = snapshot()
    changed: list[str] = []
    missing: list[str] = []
    added: list[str] = []
    for name, binding in (baseline.get("files") or {}).items():
        path = ROOT / name
        if not path.is_file():
            missing.append(name)
        elif sha256(path) != binding.get("sha256"):
            changed.append(name)
    for name in (current.get("files") or {}):
        if name not in (baseline.get("files") or {}):
            added.append(name)
    return {
        "baseline_path": str(baseline_path),
        "baseline_generated_at_utc": baseline.get("generated_at_utc"),
        "current_generated_at_utc": current.get("generated_at_utc"),
        "baseline_file_count": baseline.get("file_count"),
        "current_file_count": current.get("file_count"),
        "changed": sorted(changed),
        "missing": sorted(missing),
        "added": sorted(added),
        "logical_state_unchanged": baseline.get("logical_state") == current.get("logical_state"),
        "core_hashes_unchanged": baseline.get("core_hashes") == current.get("core_hashes"),
        "unchanged": not changed and not missing and not added
        and baseline.get("logical_state") == current.get("logical_state"),
        "baseline_logical_state": baseline.get("logical_state"),
        "current_logical_state": current.get("logical_state"),
        "baseline_core_hashes": baseline.get("core_hashes"),
        "current_core_hashes": current.get("core_hashes"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args(argv)
    if args.baseline:
        payload = snapshot()
        payload["path"] = str(BASELINE)
        BASELINE.parent.mkdir(parents=True, exist_ok=True)
        BASELINE.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(
            json.dumps(
                {
                    "baseline": str(BASELINE),
                    "file_count": payload["file_count"],
                    "core_hashes": payload["core_hashes"],
                    "logical_state": payload["logical_state"],
                },
                indent=2,
                ensure_ascii=False,
                sort_keys=True,
            )
        )
        return 0
    if args.compare:
        payload = compare()
        print(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True))
        return 0 if payload["unchanged"] else 1
    parser.error("choose --baseline or --compare")


if __name__ == "__main__":
    raise SystemExit(main())
