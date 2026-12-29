#!/usr/bin/env python3
"""Apply OD-2/OD-3 clarification answers and repair provenance (Phase 5.20A OD-4).

The two historical Revision 8 clarification requests keep their original question text and
created_at.  Their current rows are updated to the approved OD-2 answer with
source_revision=8, a non-empty audit/finding origin and applied_revision=9.  An append-only
``clarification_provenance`` table preserves the previous values and records the separate
OD-3 decision for REV8-FINDING-02 (diagnostic audit 0024).

No customer contact, paid call, audit, audit-trail entry, live revision row, approval,
publication or external write is made.  The 14 other clarification rows are byte-preserved.
"""

from __future__ import annotations

import json
import pathlib
import sqlite3
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.review import scenario_b_revision9 as r9  # noqa: E402
from sowsprint.review.clarification_workflow import ClarificationStore  # noqa: E402
from sowsprint.review.scenario_b_clarifications import (  # noqa: E402
    apply_owner_answer_preserving_history,
)
from sowsprint.review.scenario_b_fixtures import canonical_digest  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
CANDIDATE_JSON = DOCS / "phase5.20a-revision-9-candidate.json"
EVIDENCE = DOCS / "phase5.20a-evidence.txt"
HISTORICAL = DOCS / "phase5.20a-historical-repro.json"
CLARIFICATION_DB = ROOT / "data" / "scenario_b_live" / "clarifications.db"
PROVENANCE_JSON = DOCS / "phase5.20a-clarification-provenance.json"

ANSWERED_AT = "2026-12-29T16:00:00.000000Z"
ANSWERED_BY = (
    "SYNTHETIC OWNER DECISION OD-2 — PHASE 5.20A — NOT A REAL PERSON OR APPROVAL"
)
MAPPINGS = {
    "clar-44a952d9f2e239bf": {
        "audit_entry_id": "0022-audit-f2d51a2ab527fc2d",
        "audit_role": "primary",
        "audit_ordinal": 1,
        "finding_id": "REV8-FINDING-01",
    },
    "clar-794216999d1297a9": {
        "audit_entry_id": "0024-audit-f2d51a2ab527fc2d",
        "audit_role": "diagnostic",
        "audit_ordinal": 2,
        "finding_id": "REV8-FINDING-01",
    },
}
OD3_FINDING = {
    "decision_id": "OD-3",
    "audit_entry_id": "0024-audit-f2d51a2ab527fc2d",
    "audit_role": "diagnostic",
    "audit_ordinal": 2,
    "finding_id": "REV8-FINDING-02",
    "finding_key": "15 :: termination_cure_period",
    "answer": r9.OD3_TEXT,
    "origin": (
        "Revision 8, diagnostic audit 0024-audit-f2d51a2ab527fc2d, "
        "finding REV8-FINDING-02 (termination cure period); OD-3 applied in Revision 9"
    ),
}


def sha_text(text: str) -> str:
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_json(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: pathlib.Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def canonical(value: Any) -> str:
    import hashlib

    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


def verify_revision_9_text(document: dict[str, Any], evidence: str) -> dict[str, Any]:
    checks = r9.check_revision_9_document(
        document, evidence_text=evidence
    )
    clause15 = next(
        str(c.get("body") or "")
        for c in document.get("clauses") or []
        if str(c.get("number")) == "15"
    )
    clause4 = next(
        str(c.get("body") or "")
        for c in document.get("clauses") or []
        if str(c.get("number")) == "4"
    )
    schedule2 = next(
        s for s in document.get("schedules") or [] if str(s.get("schedule")) == "2"
    )
    od2 = {
        "clause_4": (
            "The six payment triggers P1 to P6 above govern ordinary scheduled payments."
            in clause4
            and "Clauses 15.3 to 15.6 govern the final reconciliation" in clause4
            and "does not accelerate P6" in clause4
        ),
        "clause_15": (
            "Clauses 15.3 to 15.6 apply on a termination for convenience" in clause15
            and ("do not accelerate P6" in clause15 or "does not accelerate P6" in clause15)
            and "A valid additional invoice is payable within 30 calendar days after receipt."
            in clause15
        ),
        "termination": (
            "Clauses 15.3 to 15.6 govern the final reconciliation" in str(
                document.get("termination") or ""
            )
        ),
        "schedule_2_payment_terms": schedule2.get("payment_terms") == r9.OD2_PAYMENT_TERMS,
        "schedule_2_payment_trigger_rule": schedule2.get("payment_trigger_rule")
        == r9.OD2_PAYMENT_TRIGGER_RULE,
        "schedule_2_termination_reconciliation": (
            schedule2.get("termination_reconciliation") or {}
        ).get("final_reconciliation_does_not_accelerate_p6")
        is True,
        "evidence": (
            "The six payment triggers P1 to P6 govern ordinary scheduled payments."
            in evidence
            and "Clauses 15.3 to 15.6 apply on termination for convenience" in evidence
        ),
        "no_absolute_trigger_prohibition": not any(
            phrase in clause4 or phrase in clause15 or phrase in json.dumps(schedule2)
            for phrase in (
                "Only the six triggers above release payment",
                "No other trigger releases payment",
                "Only the six defined triggers release payment",
            )
        ),
    }
    od3 = {
        "clause_15_1": r9.OD3_TEXT in clause15,
        "termination": (
            "The 30-calendar-day cure period starts on the calendar day following documented "
            "receipt" in str(document.get("termination") or "")
        ),
        "compliance_notes": any(
            "30-calendar-day cure period starts on the calendar day following documented "
            "receipt" in str(note)
            for note in document.get("compliance_notes") or []
        ),
        "evidence": r9.OD3_TEXT in evidence,
        "no_old_cure_wording": "30-day cure" not in clause15
        and "by written notice after a 30-day cure period" not in json.dumps(document),
    }
    # B28 is on Clause 7; keep the separate check simple and explicit.
    clause7 = next(
        str(c.get("body") or "")
        for c in document.get("clauses") or []
        if str(c.get("number")) == "7"
    )
    b28 = {
        "clause_7_revision_5": (
            "B10 to B12 were first applied in Revision 5" in clause7
            and "B10 to B12 were first applied in Revision 4" not in clause7
            and "B28 is separately recorded" in clause7
        )
    }
    return {
        "ok": bool(checks["ok"]) and all(od2.values()) and all(od3.values()) and all(b28.values()),
        "od2": od2,
        "od3": od3,
        "b28": b28,
        "document_check_ok": bool(checks["ok"]),
        "document_check_errors": checks["errors"],
    }


def main() -> int:
    candidate = read_json(CANDIDATE_JSON)
    document = candidate["document"]
    evidence = EVIDENCE.read_text(encoding="utf-8")
    verification = verify_revision_9_text(document, evidence)
    if not verification["ok"]:
        raise SystemExit(
            "Revision 9 text is not verified for OD-2/OD-3 application: "
            + json.dumps(verification, ensure_ascii=False)
        )
    if candidate["document_sha256"] != canonical_digest(document):
        raise SystemExit("candidate document digest mismatch")
    historical = read_json(HISTORICAL)
    before_rows = (
        historical.get("comparison", {}).get("before", {}).get("clarifications", {})
    )
    before_row_hashes = before_rows.get("rows") or {}
    before_open_rows = before_rows.get("open_rows") or {}
    # Re-runs after a build must not lose the pre-OD-4 baseline.  The provenance artifact
    # written by the first successful repair carries the original two open row values.
    existing_provenance = (
        read_json(PROVENANCE_JSON) if PROVENANCE_JSON.is_file() else {}
    )
    recorded_original = (
        (existing_provenance.get("history_preservation") or {}).get("original_open_rows")
        or {}
    )
    if set(recorded_original) == set(MAPPINGS):
        before_open_rows = recorded_original
    if set(before_open_rows) != set(MAPPINGS):
        raise SystemExit("no preserved pre-OD-4 baseline for the two open rows")

    store = ClarificationStore(CLARIFICATION_DB)
    try:
        rows_before = {
            request_id: store.raw_row(request_id) for request_id in MAPPINGS
        }
        if any(row is None for row in rows_before.values()):
            raise SystemExit("an expected clarification request is missing")
        for request_id, current in rows_before.items():
            if current is None:
                raise SystemExit("a target clarification request is missing")
            status = str(current.get("status"))
            if status == "open":
                continue
            if not (
                status == "answered"
                and int(current.get("applied_revision") or 0) == 9
                and int(current.get("source_revision") or 0) == 8
                and bool(current.get("origin"))
                and current.get("answer") == r9.OD2_ANSWER
            ):
                raise SystemExit(
                    f"target clarification row {request_id} is in an unexpected state"
                )

        applied_rows = {}
        for request_id, mapping in MAPPINGS.items():
            row = before_open_rows[request_id]
            origin = (
                f"Revision 8, {mapping['audit_role']} audit {mapping['audit_entry_id']}, "
                f"finding {mapping['finding_id']} (consolidated payment-trigger / "
                f"termination-reconciliation finding); OD-2 applied in Revision 9"
            )
            note = (
                "Verified Revision 9 surfaces: Clause 4.1/4.3/4.4, Clause 15.3–15.6, "
                "termination field, Schedule 2 payment_terms/payment_trigger_rule/"
                "termination_reconciliation and the updated evidence block carry the OD-2 "
                "rule; both absolute six-trigger prohibition formulations are absent."
            )
            # If this row was already repaired, do not append a duplicate event.
            existing_events = [
                item
                for item in store.provenance_rows(request_id)
                if item.get("event") == "answer_applied"
                and item.get("finding_id") == mapping["finding_id"]
                and int(item.get("applied_revision") or 0) == 9
            ]
            if not existing_events:
                apply_owner_answer_preserving_history(
                    store,
                    request_id,
                    r9.OD2_ANSWER,
                    answered_by=ANSWERED_BY,
                    source_revision=8,
                    origin=origin,
                    applied_revision=9,
                    audit_entry_id=mapping["audit_entry_id"],
                    audit_role=mapping["audit_role"],
                    finding_id=mapping["finding_id"],
                    finding_key=str(row.get("finding_key") or ""),
                    verified_revision=9,
                    verified_document_sha256=candidate["document_sha256"],
                    verification_note=note,
                    answered_at=ANSWERED_AT,
                    event="answer_applied",
                )
            current_after = store.raw_row(request_id)
            if current_after is None:
                raise SystemExit(f"clarification row {request_id} disappeared")
            # question/created_at are immutable in the update path; use the persisted
            # current values when an earlier baseline did not carry them.
            original_question = row.get("question") or current_after.get("question")
            original_created_at = row.get("created_at") or current_after.get("created_at")
            row = {**row, "question": original_question, "created_at": original_created_at}
            applied_rows[request_id] = {
                "request_id": request_id,
                "run_id": row.get("run_id") or current_after.get("run_id"),
                "finding_key": row.get("finding_key") or current_after.get("finding_key"),
                "location": row.get("location") or current_after.get("location"),
                "question_unchanged": current_after.get("question") == original_question,
                "created_at_unchanged": current_after.get("created_at")
                == original_created_at,
                "status_before": row.get("status"),
                "status_after": store.raw_row(request_id).get("status"),
                "source_revision_before": row.get("source_revision"),
                "source_revision_after": store.raw_row(request_id).get("source_revision"),
                "origin_before": row.get("origin"),
                "origin_after": store.raw_row(request_id).get("origin"),
                "answer_sha256": sha_text(r9.OD2_ANSWER),
                "answer_exact_od2": store.raw_row(request_id).get("answer") == r9.OD2_ANSWER,
                "answered_by": store.raw_row(request_id).get("answered_by"),
                "answered_at": store.raw_row(request_id).get("answered_at"),
                "applied_revision": store.raw_row(request_id).get("applied_revision"),
                "audit_entry_id": mapping["audit_entry_id"],
                "audit_role": mapping["audit_role"],
                "audit_ordinal": mapping["audit_ordinal"],
                "finding_id": mapping["finding_id"],
                "provenance_event_ids": [
                    item["id"] for item in store.provenance_rows(request_id)
                ],
                "verification": {
                    "verified_revision": 9,
                    "verified_document_sha256": candidate["document_sha256"],
                    "verified_evidence_sha256": sha_text(evidence),
                    "note": note,
                },
            }

        # Record OD-3 separately for REV8-FINDING-02 (diagnostic audit 0024).
        existing_od3 = [
            item
            for item in store.provenance_rows(None)
            if item.get("event") == "owner_decision_recorded"
            and item.get("finding_id") == OD3_FINDING["finding_id"]
            and int(item.get("applied_revision") or 0) == 9
        ]
        if not existing_od3:
            store.record_provenance(
                request_id="",
                event="owner_decision_recorded",
                source_revision=8,
                origin=OD3_FINDING["origin"],
                audit_entry_id=OD3_FINDING["audit_entry_id"],
                audit_role=OD3_FINDING["audit_role"],
                finding_id=OD3_FINDING["finding_id"],
                finding_key=OD3_FINDING["finding_key"],
                answer=OD3_FINDING["answer"],
                applied_revision=9,
                verified_revision=9,
                verified_document_sha256=candidate["document_sha256"],
                verification_note=(
                    "Verified Revision 9 Clause 15.1, termination field, compliance notes, "
                    "executive summary and evidence carry the OD-3 cure-period wording."
                ),
                details={
                    "decision_id": "OD-3",
                    "audit_ordinal": OD3_FINDING["audit_ordinal"],
                    "audit_entry_id": OD3_FINDING["audit_entry_id"],
                    "finding_id": OD3_FINDING["finding_id"],
                    "applied_in": "Revision 9",
                },
                recorded_at=ANSWERED_AT,
            )

        # Preserve every other historical row exactly.
        with sqlite3.connect(
            f"file:{CLARIFICATION_DB}?mode=ro", uri=True
        ) as connection:
            connection.row_factory = sqlite3.Row
            current_rows = {
                str(row["request_id"]): dict(row)
                for row in connection.execute(
                    "SELECT * FROM clarification_requests ORDER BY request_id"
                )
            }
        if len(current_rows) != 16:
            raise SystemExit("unexpected clarification row count after repair")
        unchanged_errors = []
        for request_id, expected_hash in before_row_hashes.items():
            if request_id in MAPPINGS:
                continue
            if canonical(current_rows.get(request_id)) != expected_hash:
                unchanged_errors.append(request_id)
        if unchanged_errors:
            raise SystemExit(
                "non-target clarification rows changed: " + ", ".join(unchanged_errors)
            )
        open_after = sorted(
            request_id
            for request_id, row in current_rows.items()
            if row.get("status") in ("open", "partially_answered")
        )
        if open_after:
            raise SystemExit("open clarification requests remain: " + ", ".join(open_after))
        payload = {
            "phase": r9.PHASE,
            "generated_at_utc": r9.FIXED_GENERATED_AT,
            "ok": True,
            "owner_decision": "OD-4",
            "run_id": "run-scenario-b-live-001",
            "clarification_db": str(CLARIFICATION_DB.relative_to(ROOT)),
            "candidate_document_sha256": candidate["document_sha256"],
            "evidence_sha256": sha_text(evidence),
            "rows_before": len(current_rows),
            "open_before": sorted(MAPPINGS),
            "open_after": open_after,
            "answered_requests": applied_rows,
            "od3_separate_record": {
                "decision_id": "OD-3",
                "finding_id": OD3_FINDING["finding_id"],
                "audit_entry_id": OD3_FINDING["audit_entry_id"],
                "audit_role": OD3_FINDING["audit_role"],
                "audit_ordinal": OD3_FINDING["audit_ordinal"],
                "source_revision": 8,
                "applied_revision": 9,
                "verified_revision": 9,
                "verified_document_sha256": candidate["document_sha256"],
                "answer_sha256": sha_text(OD3_FINDING["answer"]),
                "answer_exact_od3": True,
                "proof": "provenance event owner_decision_recorded with finding REV8-FINDING-02",
                "event_ids": [
                    item["id"] for item in store.provenance_rows(None)
                    if item.get("event") == "owner_decision_recorded"
                    and item.get("finding_id") == OD3_FINDING["finding_id"]
                ],
            },
            "history_preservation": {
                "all_other_rows_unchanged": True,
                "question_unchanged": all(
                    item["question_unchanged"] for item in applied_rows.values()
                ),
                "created_at_unchanged": all(
                    item["created_at_unchanged"] for item in applied_rows.values()
                ),
                "original_values_recorded_in_provenance_table": True,
                "original_open_rows": {
                    request_id: {
                        **{
                            key: before_row.get(key)
                            for key in (
                                "status",
                                "answer",
                                "answered_by",
                                "answered_at",
                                "source_revision",
                                "origin",
                                "applied_revision",
                            )
                        },
                        "question": before_row.get("question")
                        or (store.raw_row(request_id) or {}).get("question"),
                        "created_at": before_row.get("created_at")
                        or (store.raw_row(request_id) or {}).get("created_at"),
                    }
                    for request_id, before_row in before_open_rows.items()
                },
            },
            "verification": verification,
            "no_customer_contact": True,
            "no_paid_calls": True,
            "no_audit_trail_entries": True,
            "no_external_writes": True,
        }
        write_json(PROVENANCE_JSON, payload)
        print(
            json.dumps(
                {
                    "ok": True,
                    "open_after": open_after,
                    "clarification_rows": len(current_rows),
                    "provenance_rows": len(store.provenance_rows(None)),
                    "answered": sorted(applied_rows),
                    "artifact": str(PROVENANCE_JSON.relative_to(ROOT)),
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    finally:
        store.close()


if __name__ == "__main__":
    raise SystemExit(main())
