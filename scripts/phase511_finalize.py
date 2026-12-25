#!/usr/bin/env python3
"""Persist the Phase 5.11 Revision 6 audit outcome without any model call.

Revision 6 is rejected because the second controlled audit still fails document
quality.  This script persists the audited candidate as rejected with parent
Revision 1 and the correct audit lineage, renders the final PDF and writes the
final state.  It makes no paid call and never approves or publishes.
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
AUDIT1 = DOCS / "phase5.11-audit-result.json"
AUDIT2 = DOCS / "phase5.11-audit-result-2.json"
INPUT = DOCS / "phase5.11-revision-6-audit2-input.json"
INPUT_DEFAULT = DOCS / "phase5.11-revision-6-audited-input.json"
FINAL_PDF = DOCS / "phase5.11-revision-6-final.pdf"
FINAL_STATE = DOCS / "phase5.11-final-state.json"
LINEAGE = DOCS / "phase5.11-audit-lineage.json"
BUDGET_FILE = DOCS / "phase5.11-budget.json"
OWNER_JSON = DOCS / "phase5.11-owner-decisions.json"
PROTECTED_GLOBS = (
    "phase5.5-customer-answers.json",
    "phase5.6-customer-answers.json",
    "phase5.7-customer-answers.json",
    "phase5.8-customer-answers.json",
    "phase5.9-*",
    "phase5.10-*",
)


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


def _protected_files() -> dict[str, str]:
    hashes: dict[str, str] = {}
    for pattern in PROTECTED_GLOBS:
        for path in sorted(DOCS.glob(pattern)):
            if path.is_file():
                hashes[path.name] = _file_sha(path)
    return hashes


def historical_snapshot() -> dict[str, Any]:
    revisions = _read_rows(
        ROOT / "data" / "runs.db",
        "SELECT * FROM revisions WHERE run_id = ? AND number BETWEEN 1 AND 5 ORDER BY number",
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
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-result", type=pathlib.Path, default=AUDIT2)
    args = parser.parse_args(argv)
    audit_path = (
        args.audit_result
        if args.audit_result.is_absolute()
        else (ROOT / args.audit_result).resolve()
    )
    result = json.loads(audit_path.read_text(encoding="utf-8"))
    artifact = json.loads(INPUT.read_text(encoding="utf-8"))
    default_artifact = json.loads(INPUT_DEFAULT.read_text(encoding="utf-8"))
    if artifact != default_artifact:
        raise ValueError("the archived audit-2 input differs from the default Phase 5.11 input artifact")
    document = artifact["document"]
    if _sha(document) != result.get("input_document_sha256") or _sha(document) != artifact.get(
        "document_sha256"
    ):
        raise ValueError("candidate document hash does not match the audit result/input artifact")
    if _file_sha(INPUT) != result.get("input_artifact_sha256"):
        raise ValueError("audited audit-2 input artifact file hash changed after the audit")

    before = historical_snapshot()
    historical = artifact.get("validations", {}).get("historical_integrity", {})
    if before["revision_hashes"] != historical.get("revision_hashes"):
        raise ValueError("Revision 1–5 row hashes changed")
    if before["answer_hashes"] != historical.get("answer_hashes"):
        raise ValueError("stored answer hashes changed")
    protected_before = _protected_files()
    if protected_before != historical.get("phase5_10_artifacts_sha256"):
        raise ValueError("Phase 5.9 or 5.10 protected artifacts changed")

    store = RunStore.from_url(f"sqlite:///{ROOT / 'data' / 'runs.db'}")
    parent = store.get_revision(RUN_ID, 1)
    rev5 = store.get_revision(RUN_ID, 5)
    if parent is None or rev5 is None:
        raise RuntimeError("saved Revision 1 or 5 not found")
    if rev5.status != "rejected":
        raise ValueError("Revision 5 must remain rejected")

    settings = Settings(
        dry_run_integrations=True,
        vector_backend=VectorBackend.MEMORY,
        embedding_provider=EmbeddingProvider.HASH,
        log_json=False,
    )
    session = ScopingSession.restore(
        RUN_ID,
        settings=settings,
        session_id=f"phase511-finalize-{datetime.now(UTC).timestamp():.0f}",
        pipeline=_DummyPipeline(),
    )
    state = dict(session.state)
    state["draft_sow"] = document
    state["blueprint"] = artifact["blueprint"]
    snapshot = _snapshot(state)
    expected_snapshot = str(result.get("snapshot_hash") or "")
    expected_audit_id = str(result.get("audit_id") or "")
    if expected_snapshot and snapshot.digest != expected_snapshot:
        raise ValueError("Revision 6 snapshot hash does not match the audit lineage")
    if expected_audit_id and snapshot.audit_id != expected_audit_id:
        raise ValueError("Revision 6 audit id does not match the audit lineage")

    final_audit = dict(result["audit_report"])
    accepted = bool(result.get("final_decision", {}).get("accepted"))
    if accepted:
        raise ValueError("Phase 5.11 finalization is for the audited rejected candidate; the audit did not pass")
    reason = str(result.get("final_decision", {}).get("reason") or "")
    statuses = dict(result.get("statuses") or {})
    existing = store.get_revision(RUN_ID, 6)
    if existing is not None:
        if (
            existing.status != "rejected"
            or existing.audit_id != snapshot.audit_id
            or existing.parent_number != 1
        ):
            raise RuntimeError("Revision 6 already exists with a different status/lineage")
        revision_6_summary = {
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
            number=6,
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
            status="rejected",
            reason=reason,
        )
        store.save_revision(row)
        revision_6_summary = {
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

    working_revision = int(store.working_revision_number(RUN_ID, parent.document))
    status_note = revision_status_note(document, final_audit)
    render_sow_pdf(SOWDocument.model_validate(document), FINAL_PDF, status_note=status_note)
    reader = PdfReader(str(FINAL_PDF))
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    pdf_consistency = verify_pdf_consistency(
        document,
        pdf_text,
        require_all_schedules=True,
        expected_schedules=tuple(f"Schedule {number}" for number in range(1, 7)),
    )

    audit1 = json.loads(AUDIT1.read_text(encoding="utf-8"))
    budget = json.loads(BUDGET_FILE.read_text(encoding="utf-8"))
    after = historical_snapshot()
    protected_after = _protected_files()
    run = _read_rows(ROOT / "data" / "runs.db", "SELECT * FROM runs WHERE run_id = ?", (RUN_ID,))
    run_row = run[0] if run else {}
    final_state = {
        "phase": "5.11",
        "run_id": RUN_ID,
        "candidate_revision": 6,
        "final_status": "rejected",
        "working_revision": working_revision,
        "revision_1_is_working": working_revision == 1,
        "revision_6": revision_6_summary,
        "statuses": statuses,
        "final_decision": result.get("final_decision"),
        "audit_results": {
            "attempt_1": {
                "path": str(AUDIT1.relative_to(ROOT)),
                "sha256": _file_sha(AUDIT1),
                "attempt": audit1.get("attempt"),
                "audit_id": audit1.get("audit_id"),
                "snapshot_hash": audit1.get("snapshot_hash"),
                "input_artifact_sha256": audit1.get("input_artifact_sha256"),
                "input_document_sha256": audit1.get("input_document_sha256"),
                "statuses": audit1.get("statuses"),
                "quality": audit1.get("quality"),
                "cost_usd": audit1.get("call", {}).get("actual_cost_usd"),
            },
            "attempt_2": {
                "path": str(audit_path.relative_to(ROOT)),
                "sha256": _file_sha(audit_path),
                "attempt": result.get("attempt"),
                "audit_id": result.get("audit_id"),
                "snapshot_hash": result.get("snapshot_hash"),
                "input_artifact_sha256": result.get("input_artifact_sha256"),
                "input_document_sha256": result.get("input_document_sha256"),
                "statuses": result.get("statuses"),
                "quality": result.get("quality"),
                "cost_usd": result.get("call", {}).get("actual_cost_usd"),
            },
        },
        "audited_input": {
            "path": str(INPUT.relative_to(ROOT)),
            "sha256": _file_sha(INPUT),
            "document_sha256": artifact.get("document_sha256"),
            "blueprint_sha256": artifact.get("blueprint_identity", {}).get("blueprint_sha256"),
            "evidence_block_sha256": artifact.get("evidence", {}).get("evidence_block_sha256"),
        },
        "blueprint": artifact.get("blueprint_identity"),
        "owner_decisions": {
            "path": str(OWNER_JSON.relative_to(ROOT)),
            "sha256": _file_sha(OWNER_JSON),
            "record_version": "5.11-1",
            "decision_count": 9,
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
            "phase_5_11_cap_usd": 3.0,
            "phase_5_11_spent_usd": budget.get("spent_usd"),
            "phase_5_11_remaining_usd": budget.get("remaining_usd"),
            "total_approved_spent_usd": budget.get("total_approved_spent_usd"),
            "total_approved_remaining_usd": budget.get("total_approved_remaining_usd"),
            "attempts": len(budget.get("attempts") or []),
            "actual_calls": sum(1 for item in (budget.get("attempts") or []) if item.get("called")),
            "additional_audits_used": 1,
            "additional_audits_authorized": 2,
            "additional_audits_remaining": 1,
        },
        "historical_integrity": {
            "revisions_1_5_unchanged": before["revision_hashes"] == after["revision_hashes"],
            "answers_unchanged": before["answer_hashes"] == after["answer_hashes"],
            "phase5_9_5_10_artifacts_unchanged": protected_before == protected_after,
            "answer_count": after["answer_count"],
            "revision_hashes": after["revision_hashes"],
            "answer_hashes": after["answer_hashes"],
            "phase5_10_artifacts_sha256": protected_after,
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
            "current_version": run_row.get("current_version"),
            "operations": _count(ROOT / "data" / "runs.db", "operations"),
            "decisions": _count(ROOT / "data" / "runs.db", "decisions"),
        },
        "deterministic_fixes_between_audits": [
            "Clause 6.9 story-level Definition of Done procedure added (audit 1 finding 1).",
            "Clause 14.2(b) erasure qualified for legally required retention (audit 1 finding 2).",
            "Clauses 10.2(e) and 14.2 direct data-subject request forwarding added (audit 1 finding 3).",
            "Clauses 5(g)(v), 18.2 and 18.8 and Schedule 4 availability / service-credit fallback clarified (audit 1 finding 4).",
        ],
        "remaining_owner_decisions": [
            "Definition of Done product-owner acceptance vs milestone deemed acceptance: audit 2 blocking finding. Requires an authorized versioned Blueprint change or a revised acceptance procedure.",
            "Availability target: Clause 18.2/Schedule 4 and Blueprint REL-3 still disagree on whether 99.5% is a default or requires Customer confirmation. Requires a Customer confirmation or authorized Blueprint reconciliation.",
            "Clause 4.6(d): shared/external/disputed causes need a Steering Committee deadline and an objective fallback allocation or independent determination for the EUR 6,000 report payment.",
            "Clause 23.3: convenience termination should address the separate EUR 6,000 success-report fee and report work in progress, with no double recovery.",
            "Service-credit terms: explicit no-credit fallback until Customer confirmation; confirmation still outstanding.",
        ],
        "remaining_legal_gates": [
            "LG-1 sub-processor authorisation.",
            "LG-2 AI Act risk classification, responsibility allocation and production approval.",
            "LG-3 qualified legal review of the liability caps (commercial parameters confirmed for the synthetic demo only).",
            "LG-4 Works Council agreement, conciliation-committee decision or legally reviewed non-applicability justification.",
            "Warranty and statutory limitation interaction legal review.",
            "Governing-law and mandatory-law applicability legal review.",
            "Customer DPO approval of the Article 30 register and retention schedule (Customer decision, not simulated).",
        ],
        "additional_audit_not_run": (
            "One authorized additional audit was left unused. The remaining audit-2 findings require owner decisions or an "
            "authorized versioned Blueprint change (DoD/acceptance, availability, payment allocation and termination fee). "
            "Spending the remaining budget on a re-audit without those decisions would not be a concrete deterministic fix."
        ),
        "created_at_utc": datetime.now(UTC).isoformat(),
    }
    FINAL_STATE.write_text(
        json.dumps(final_state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    lineage = {
        "phase": "5.11",
        "run_id": RUN_ID,
        "candidate_revision": 6,
        "attempts": [
            {
                "attempt": 1,
                "result_path": str(AUDIT1.relative_to(ROOT)),
                "result_sha256": _file_sha(AUDIT1),
                "input_artifact_sha256": audit1.get("input_artifact_sha256"),
                "input_document_sha256": audit1.get("input_document_sha256"),
                "snapshot_hash": audit1.get("snapshot_hash"),
                "audit_id": audit1.get("audit_id"),
                "statuses": audit1.get("statuses"),
                "quality": audit1.get("quality"),
                "cost_usd": audit1.get("call", {}).get("actual_cost_usd"),
                "note": (
                    "The first audit's input artifact file was superseded during deterministic fix preparation; its "
                    "SHA-256 values and full raw response remain archived in the audit result. No historical revision "
                    "row or Phase 5.9/5.10 report was changed."
                ),
            },
            {
                "attempt": 2,
                "result_path": str(audit_path.relative_to(ROOT)),
                "result_sha256": _file_sha(audit_path),
                "input_artifact": str(INPUT.relative_to(ROOT)),
                "input_artifact_sha256": result.get("input_artifact_sha256"),
                "input_artifact_file_sha256": _file_sha(INPUT),
                "input_document_sha256": result.get("input_document_sha256"),
                "snapshot_hash": result.get("snapshot_hash"),
                "audit_id": result.get("audit_id"),
                "statuses": result.get("statuses"),
                "quality": result.get("quality"),
                "cost_usd": result.get("call", {}).get("actual_cost_usd"),
                "note": "Audited candidate persisted as rejected Revision 6 with parent Revision 1.",
            },
        ],
        "additional_audits_used": 1,
        "additional_audits_authorized": 2,
        "additional_audits_remaining": 1,
        "additional_audit_not_run": final_state["additional_audit_not_run"],
        "created_at_utc": datetime.now(UTC).isoformat(),
    }
    LINEAGE.write_text(json.dumps(lineage, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {FINAL_STATE.relative_to(ROOT)}")
    print(f"wrote {LINEAGE.relative_to(ROOT)}")
    print(
        f"final_status=rejected working_revision={working_revision} "
        f"statuses={statuses} pdf_ok={pdf_consistency.get('ok')} "
        f"phase511_spent={budget.get('spent_usd')} remaining={budget.get('remaining_usd')}"
    )
    return 0 if working_revision == 1 and pdf_consistency.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
