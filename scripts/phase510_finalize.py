#!/usr/bin/env python3
"""Persist the Phase 5.10 Revision 5 outcome without any model call.

The audit contract is:
* Revision 5 becomes accepted/working only when the fresh audit passes and Candidate
  Acceptance accepts;
* otherwise the audited candidate is persisted as rejected, with its full audit
  report and correct parent lineage, and Revision 1 stays working.

This script makes no paid call.  It never approves or publishes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sqlite3
import sys
from datetime import UTC, datetime
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from pypdf import PdfReader  # noqa: E402

from sowsprint.agents import ScopingSession  # noqa: E402
from sowsprint.agents.nodes import _snapshot  # noqa: E402
from sowsprint.config import EmbeddingProvider, Settings, VectorBackend  # noqa: E402
from sowsprint.export.sow_pdf import render_sow_pdf, revision_status_note  # noqa: E402
from sowsprint.models import SOWDocument  # noqa: E402
from sowsprint.review.audit_status import audit_passed_value  # noqa: E402
from sowsprint.review.pdf_consistency import verify_pdf_consistency  # noqa: E402
from sowsprint.storage.store import RevisionRecord, RunStore  # noqa: E402

RUN_ID = "run-0627ffc6a2ac"
DOCS = ROOT / "docs" / "fin-509"
DEFAULT_RESULT = DOCS / "phase5.10-audit-result.json"
INPUT_JSON = DOCS / "phase5.10-revision-5-audited-input.json"
BUDGET_FILE = DOCS / "phase5.10-budget.json"
FINAL_PDF = DOCS / "phase5.10-revision-5-final.pdf"
FINAL_STATE = DOCS / "phase5.10-final-state.json"
PHASE59_FILES = {
    "phase5.9-revision-5-candidate.json": DOCS / "phase5.9-revision-5-candidate.json",
    "phase5.9-revision-5-candidate.pdf": DOCS / "phase5.9-revision-5-candidate.pdf",
    "phase5.9-readiness-report.md": DOCS / "phase5.9-readiness-report.md",
    "phase5.9-revision-5-diff.md": DOCS / "phase5.9-revision-5-diff.md",
    "phase5.9-owner-decisions.md": DOCS / "phase5.9-owner-decisions.md",
}


class _DummyPipeline:
    auto_ingest = False
    is_indexed = False


def _sha(value: object) -> str:
    if isinstance(value, str):
        material = value
    else:
        material = json.dumps(
            value, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False
        )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _file_sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_rows(path: pathlib.Path, query: str, params: tuple[Any, ...]) -> list[dict[str, Any]]:
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in connection.execute(query, params).fetchall()]
    finally:
        connection.close()


def _count(path: pathlib.Path, table: str) -> int:
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return int(connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] or 0)
    finally:
        connection.close()


def historical_snapshot() -> dict[str, Any]:
    revisions = _read_rows(
        ROOT / "data" / "runs.db",
        "SELECT * FROM revisions WHERE run_id = ? AND number BETWEEN 1 AND 4 ORDER BY number",
        (RUN_ID,),
    )
    answers = _read_rows(
        ROOT / "data" / "clarifications.db",
        "SELECT * FROM clarification_requests WHERE run_id = ? ORDER BY request_id",
        (RUN_ID,),
    )
    return {
        "revision_hashes": {str(row["number"]): _sha(row) for row in revisions},
        "answer_hashes": {row["request_id"]: _sha(row) for row in answers},
        "revision_count": len(revisions),
        "answer_count": len(answers),
        "combined_sha256": _sha({"revisions": revisions, "answers": answers}),
        "revisions": revisions,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-result", type=pathlib.Path, default=DEFAULT_RESULT)
    args = parser.parse_args(argv)
    audit_path = (
        args.audit_result
        if args.audit_result.is_absolute()
        else (ROOT / args.audit_result).resolve()
    )
    result = json.loads(audit_path.read_text(encoding="utf-8"))
    artifact = json.loads(INPUT_JSON.read_text(encoding="utf-8"))
    document = artifact["document"]
    if _sha(document) != result.get("input_document_sha256") or _sha(document) != artifact.get(
        "document_sha256"
    ):
        raise ValueError("candidate document hash does not match the audit result/input artifact")
    if _file_sha(INPUT_JSON) != result.get("input_artifact_sha256"):
        raise ValueError("audited input artifact file hash changed after the audit")
    before = historical_snapshot()
    if before["revision_hashes"] != (
        artifact.get("validations", {}).get("historical_integrity", {}).get("revision_hashes") or {}
    ):
        raise ValueError("Revision 1–4 row hashes changed")
    if before["answer_hashes"] != (
        artifact.get("validations", {}).get("historical_integrity", {}).get("answer_hashes") or {}
    ):
        raise ValueError("stored answer hashes changed")
    for name, path in PHASE59_FILES.items():
        expected = (artifact.get("input_hashes", {}).get("phase59_artifacts_sha256") or {}).get(
            name
        )
        if expected and _file_sha(path) != expected:
            raise ValueError(f"preserved Phase 5.9 artifact changed: {name}")

    store = RunStore.from_url(f"sqlite:///{ROOT / 'data' / 'runs.db'}")
    parent = store.get_revision(RUN_ID, 1)
    reference = store.get_revision(RUN_ID, 4)
    if parent is None or reference is None:
        raise RuntimeError("saved Revision 1 or 4 not found")
    existing = store.get_revision(RUN_ID, 5)

    settings = Settings(
        dry_run_integrations=True,
        vector_backend=VectorBackend.MEMORY,
        embedding_provider=EmbeddingProvider.HASH,
        log_json=False,
    )
    session = ScopingSession.restore(
        RUN_ID,
        settings=settings,
        session_id=f"phase510-finalize-{datetime.now(UTC).timestamp():.0f}",
        pipeline=_DummyPipeline(),
    )
    state = dict(session.state)
    state["draft_sow"] = document
    state["blueprint"] = state.get("blueprint") or json.loads(
        (ROOT / "data" / "artifacts" / RUN_ID / "backlog.json").read_text(encoding="utf-8")
    )
    snapshot = _snapshot(state)
    expected_snapshot = str(result.get("snapshot_hash") or "")
    expected_audit_id = str(result.get("audit_id") or "")
    if expected_snapshot and snapshot.digest != expected_snapshot:
        raise ValueError("Revision 5 snapshot hash does not match the audit lineage")
    if expected_audit_id and snapshot.audit_id != expected_audit_id:
        raise ValueError("Revision 5 audit id does not match the audit lineage")

    final_audit = dict(result["audit_report"])
    accepted = bool(result.get("final_decision", {}).get("accepted"))
    reason = str(result.get("final_decision", {}).get("reason") or "")
    statuses = dict(result.get("statuses") or {})
    if existing is not None:
        # Idempotent only if the stored row is already the same outcome and lineage.
        if (
            existing.status != ("accepted" if accepted else "rejected")
            or existing.audit_id != snapshot.audit_id
            or existing.parent_number != 1
        ):
            raise RuntimeError("Revision 5 already exists with a different status/lineage")
        revision_5_summary = {
            "number": existing.number,
            "status": existing.status,
            "audit_passed": existing.audit_passed,
            "parent_number": existing.parent_number,
            "parent_digest": existing.parent_digest,
            "parent_audit_id": existing.parent_audit_id,
            "audit_id": existing.audit_id,
            "snapshot_hash": existing.snapshot_hash,
            "reason": existing.reason,
        }
    else:
        row = RevisionRecord(
            run_id=RUN_ID,
            number=5,
            snapshot_hash=snapshot.digest,
            audit_passed=audit_passed_value(final_audit),
            audit_report=final_audit,
            plan_hash=snapshot.plan_hash,
            mode="dry_run",
            destinations=list(snapshot.destinations),
            document=document,
            parent_digest=parent.snapshot_hash,
            parent_number=1,
            parent_audit_id=parent.audit_id,
            audit_id=snapshot.audit_id,
            status="accepted" if accepted else "rejected",
            reason=reason,
        )
        store.save_revision(row)
        revision_5_summary = {
            "number": row.number,
            "status": row.status,
            "audit_passed": row.audit_passed,
            "parent_number": row.parent_number,
            "parent_digest": row.parent_digest,
            "parent_audit_id": row.parent_audit_id,
            "audit_id": row.audit_id,
            "snapshot_hash": row.snapshot_hash,
            "reason": row.reason,
        }

    if accepted:
        # Make the accepted Revision 5 the working document and keep the checkpoint consistent.
        evidence_path = ROOT / "docs" / "fin-509" / "phase5.10-evidence-block.txt"
        evidence_text = (
            evidence_path.read_text(encoding="utf-8")
            if evidence_path.is_file()
            else state.get("evidence", "")
        )
        session.graph.update_state(
            session._config,
            {
                "draft_sow": document,
                "critique": final_audit,
                "evidence": evidence_text,
                "approved": False,
                "approved_snapshot": "",
            },
        )
    working_revision = int(
        store.working_revision_number(RUN_ID, document if accepted else parent.document)
    )

    status_note = revision_status_note(document, final_audit)
    render_sow_pdf(SOWDocument.model_validate(document), FINAL_PDF, status_note=status_note)
    reader = PdfReader(str(FINAL_PDF))
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    pdf_consistency = verify_pdf_consistency(document, pdf_text, require_all_schedules=True)

    after = historical_snapshot()
    phase59_after = {name: _file_sha(path) for name, path in PHASE59_FILES.items()}
    phase59_unchanged = all(
        phase59_after[name]
        == (artifact.get("input_hashes", {}).get("phase59_artifacts_sha256") or {}).get(name)
        for name in PHASE59_FILES
    )
    budget = json.loads(BUDGET_FILE.read_text(encoding="utf-8")) if BUDGET_FILE.is_file() else {}
    run = _read_rows(ROOT / "data" / "runs.db", "SELECT * FROM runs WHERE run_id = ?", (RUN_ID,))
    run_row = run[0] if run else {}
    final_state = {
        "phase": "5.10",
        "run_id": RUN_ID,
        "candidate_revision": 5,
        "final_status": "accepted" if accepted else "rejected",
        "working_revision": working_revision,
        "revision_1_is_working": working_revision == 1,
        "revision_5": revision_5_summary,
        "statuses": statuses,
        "final_decision": result.get("final_decision"),
        "audit_result": {
            "path": str(audit_path.relative_to(ROOT)),
            "sha256": _file_sha(audit_path),
            "attempt": result.get("attempt"),
            "audit_id": result.get("audit_id"),
            "snapshot_hash": result.get("snapshot_hash"),
        },
        "audited_input": {
            "path": str(INPUT_JSON.relative_to(ROOT)),
            "sha256": _file_sha(INPUT_JSON),
            "document_sha256": artifact.get("document_sha256"),
            "evidence_block_sha256": artifact.get("evidence", {}).get("evidence_block_sha256"),
        },
        "final_pdf": {
            "path": str(FINAL_PDF.relative_to(ROOT)),
            "sha256": _file_sha(FINAL_PDF),
            "pages": len(reader.pages),
            "status_note": status_note,
            "pdf_consistency_ok": bool(pdf_consistency.get("ok")),
            "schedules_checked": pdf_consistency.get("schedules_checked"),
        },
        "budget": {
            "phase_5_10_cap_usd": 3.0,
            "phase_5_10_spent_usd": budget.get("spent_usd"),
            "phase_5_10_remaining_usd": budget.get("remaining_usd"),
            "total_approved_spent_usd": budget.get("total_approved_spent_usd"),
            "total_approved_remaining_usd": budget.get("total_approved_remaining_usd"),
            "attempts": len(budget.get("attempts") or []),
            "actual_calls": sum(1 for item in (budget.get("attempts") or []) if item.get("called")),
        },
        "historical_integrity": {
            "revisions_1_4_unchanged": before["revision_hashes"] == after["revision_hashes"],
            "answers_unchanged": before["answer_hashes"] == after["answer_hashes"],
            "phase59_artifacts_unchanged": phase59_unchanged,
            "answer_count": after["answer_count"],
            "revision_hashes": after["revision_hashes"],
            "answer_hashes": after["answer_hashes"],
        },
        "approval_publication": {
            "human_approval_status": statuses.get("human_approval_status"),
            "publication_eligibility": statuses.get("publication_eligibility"),
            "approved": bool((run_row or {}).get("status") == "approved"),
            "note": "Approval and publication were not requested or performed.",
        },
        "run_row_unchanged": {
            "status": run_row.get("status"),
            "cost_usd": run_row.get("cost_usd"),
            "operations": _count(ROOT / "data" / "runs.db", "operations"),
            "decisions": _count(ROOT / "data" / "runs.db", "decisions"),
        },
        "additional_audits": 0,
        "deterministic_fixes_applied": 0,
        "stop_reason": (
            "The fresh audit found a high-severity unconfirmed liability-cap finding (LG-3), which requires "
            "written Customer confirmation and qualified legal review and cannot be repaired deterministically. "
            "Additional findings include legal/employment-law and scope/acceptance questions; no additional "
            "audit was authorised because the stop condition (owner/legal decision) was met."
            if not accepted
            else ""
        ),
        "created_at_utc": datetime.now(UTC).isoformat(),
    }
    FINAL_STATE.write_text(
        json.dumps(final_state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"wrote {FINAL_STATE.relative_to(ROOT)}")
    print(
        f"final_status={final_state['final_status']} working_revision={working_revision} "
        f"statuses={statuses} pdf_ok={pdf_consistency.get('ok')} "
        f"phase510_spent={budget.get('spent_usd')} remaining={budget.get('remaining_usd')}"
    )
    return 0 if (accepted or working_revision == 1) and pdf_consistency.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
