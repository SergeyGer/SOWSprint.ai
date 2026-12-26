#!/usr/bin/env python3
"""Close the five open Scenario B clarification requests from owner decisions B19-B22.

Only the isolated Scenario B clarification store is written.  Each row records the linked
owner decision, the applied wording, the implementation verification and the preserved
history.  No historical row is overwritten and no customer is contacted.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review import scenario_b_rules as rules  # noqa: E402
from sowsprint.review.clarification_workflow import (  # noqa: E402
    ANSWERED,
    OPEN,
    ClarificationStore,
)

DOCS = ROOT / "docs" / "fin-509"
CLOSURE_JSON = DOCS / "phase5.17a-clarification-closures.json"
REV7_JSON = DOCS / "phase5.17b-revision-7-candidate.json"
CHECKS_JSON = DOCS / "phase5.17b-deterministic-checks.json"
CLARIFICATION_DB = ROOT / sb.LIVE_CLARIFICATION_DB
SYNTHETIC_ACTOR = (
    "SYNTHETIC B19-B22 OWNER DECISION RECORD 5.17A-1 — NOT A REAL PERSON OR APPROVAL"
)
OPEN_REQUESTS = {
    "clar-c0c9f3c13af1f6dc": {
        "decision": "B19",
        "source": (
            "docs/fin-509/phase5.17a-owner-decisions.json (B19); commercial record 5.17A-1 "
            "final_acceptance_invoicing object and payments[5].trigger"
        ),
        "applied_wording": rules.B19_P6_FINAL_ACCEPTANCE_STATEMENT,
        "verification": (
            "Phase 5.17 p6_final_acceptance_timing check reported 0 findings on Revision 7; "
            "the exact B19 wording is in Clause 4.2(f), 4.4, 4.5, 5.6, Schedule 2 and the "
            "payment schedule; M4 acceptance and complete Final Acceptance Pack delivery remain "
            "mandatory prerequisites; the B17 later-of rule and Hypercare/Warranty periods are "
            "unchanged."
        ),
    },
    "clar-63f6172e067c6d6c": {
        "decision": "B19",
        "source": (
            "docs/fin-509/phase5.17a-owner-decisions.json (B19); commercial record 5.17A-1 "
            "final_acceptance_invoicing object"
        ),
        "applied_wording": rules.B19_P6_FINAL_ACCEPTANCE_STATEMENT,
        "verification": (
            "Phase 5.17 p6_final_acceptance_timing check reported 0 findings; an express Final "
            "Acceptance Certificate before the deadline and deemed acceptance on expiry both "
            "make P6 eligible immediately on Final Acceptance; no residual post-review-period "
            "wording remains."
        ),
    },
    "clar-92b960e9c5231cf6": {
        "decision": "B20",
        "source": (
            "docs/fin-509/phase5.17a-owner-decisions.json (B20); commercial record 5.17A-1 "
            "invoice_cap object and Clause 15"
        ),
        "applied_wording": (
            f"{rules.B20_NET_INVOICED_FORMULA}; Maximum Net Invoiced = USD 480,000; "
            f"{rules.B20_ADDITIONAL_INVOICE_FORMULA}. {rules.B20_CREDIT_NOTE_RULE}"
        ),
        "verification": (
            "Phase 5.17 invoice_cap_credit_notes check reported 0 findings on Revision 7; "
            "the four worked examples pass (480k/0/480k -> additional 0; 480k/30k/470k -> "
            "additional 20k; 480k/30k/480k -> additional 30k; 480k/0/450k -> Credit Note 30k); "
            "an additional invoice cannot breach the Net Invoiced cap."
        ),
    },
    "clar-6a1572c91b7aaf34": {
        "decision": "B21",
        "source": (
            "docs/fin-509/phase5.17a-owner-decisions.json (B21); commercial record 5.17A-1 "
            "business_day object and Clause 1.5"
        ),
        "applied_wording": rules.B21_BUSINESS_DAY_DEFINITION
        + " "
        + rules.B21_BUSINESS_DAY_RULE,
        "verification": (
            "Phase 5.17 business_day_definition check reported 0 findings on Revision 7; "
            "weekends and Berlin statutory holidays are excluded (next Business Day after "
            "24 December 2026 is 28 December), the holiday table covers 2026/2027, "
            "Europe/Berlin deadlines and DST are handled, and the Severity 1 rule keeps the "
            "4-hour response continuous."
        ),
    },
    "clar-3d31703c9521380e": {
        "decision": "B22",
        "source": (
            "docs/fin-509/phase5.17a-owner-decisions.json (B22); commercial record 5.17A-1 "
            "revision_traceability object, SOWDocument fields and Clause 7"
        ),
        "applied_wording": (
            "The document and Critic input use revision_index 6, revision_number 7 and "
            "revision_label 'Revision 7'; Clause 7 and the evidence show B7-B9 first applied in "
            "Revision 3, B10-B12 in Revision 4, B13-B18 in Revision 6 and B19-B25 in Revision 7, "
            "each persisting in later revisions; historical decisions and audit entries are not "
            "retroactively changed."
        ),
        "verification": (
            "Phase 5.17 revision_traceability check reported 0 findings on Revision 7; the "
            "structured fields, Clause 7 history, Critic context, Word surface and approval/"
            "publication binding identifiers agree; historical revisions 1-6 were not modified."
        ),
    },
}


def _sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _row_sha(row: dict[str, Any]) -> str:
    material = json.dumps(row, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _rows(store: ClarificationStore) -> list[dict[str, Any]]:
    return [dict(request.__dict__) for request in store.list_requests(sb.LIVE_RUN_ID)]


def build() -> dict[str, Any]:
    if CLARIFICATION_DB.resolve() == (ROOT / "data" / "clarifications.db").resolve():
        raise SystemExit("refusing to modify the Scenario A clarification store")
    if not REV7_JSON.is_file() or not CHECKS_JSON.is_file():
        raise SystemExit("Revision 7 and its deterministic checks must be built before closure")
    rev7 = json.loads(REV7_JSON.read_text(encoding="utf-8"))
    document = rev7["document"]
    checks = json.loads(CHECKS_JSON.read_text(encoding="utf-8"))
    inputs = sbl.load_live_inputs()
    commercial = inputs["commercial"]
    if rules.consistency_findings(
        document,
        commercial,
        blueprint_fixture=inputs["blueprint_fixture"],
        manifest=inputs["manifest"],
    ):
        raise SystemExit("Revision 7 failed deterministic consistency before closure")
    if not checks.get("phase517_checks", {}).get("ok"):
        raise SystemExit("Revision 7 Phase 5.17 deterministic checks are not all green")

    store_sha_before = _sha(CLARIFICATION_DB)
    store = ClarificationStore(CLARIFICATION_DB)
    try:
        before = _rows(store)
        before_by_id = {row["request_id"]: row for row in before}
        for request_id in OPEN_REQUESTS:
            if request_id not in before_by_id:
                raise SystemExit(f"required clarification row missing: {request_id}")
            if before_by_id[request_id]["status"] != OPEN:
                raise SystemExit(
                    f"clarification {request_id} is not open; refusing to overwrite history"
                )
        if len([row for row in before if row["status"] == OPEN]) != 5:
            raise SystemExit("expected exactly five open Scenario B clarification requests")
        mapping = []
        for request_id, item in OPEN_REQUESTS.items():
            row = before_by_id[request_id]
            answer = (
                f"Resolved from synthetic owner decision {item['decision']} "
                f"(source: {item['source']}).\n\n"
                f"Applied wording: {item['applied_wording']}\n\n"
                f"Implementation verification: {item['verification']}"
            )
            updated = store.answer(
                request_id,
                answer,
                answered_by=SYNTHETIC_ACTOR,
                complete=True,
                revision=7,
                origin=(
                    f"{item['decision']} owner decision; applied deterministically in Scenario B "
                    "Revision 7"
                ),
            )
            mapping.append(
                {
                    "request_id": request_id,
                    "finding_key": row["finding_key"],
                    "location": row["location"],
                    "question": row["question"],
                    "matching_owner_decision": item["decision"],
                    "source": item["source"],
                    "applied_wording": item["applied_wording"],
                    "implementation_verification": item["verification"],
                    "status_before": row["status"],
                    "status_after": updated.status,
                    "answered_by": updated.answered_by,
                    "answered_at": updated.answered_at,
                    "source_revision": updated.source_revision,
                    "origin": updated.origin,
                    "answer": updated.answer,
                    "history_preserved": {
                        "question_unchanged": row["question"] == updated.question,
                        "created_at_unchanged": row["created_at"] == updated.created_at,
                        "answer_sha256": hashlib.sha256(
                            str(updated.answer).encode("utf-8")
                        ).hexdigest(),
                    },
                }
            )
            if updated.status != ANSWERED:
                raise SystemExit(f"clarification {request_id} did not transition to answered")
        after = _rows(store)
        historical = [row for row in after if row["request_id"] not in OPEN_REQUESTS]
        before_historical = [row for row in before if row["request_id"] not in OPEN_REQUESTS]
        if [_row_sha(row) for row in historical] != [
            _row_sha(row) for row in before_historical
        ]:
            raise SystemExit("a historical Scenario B clarification row changed")
        if store.open_requests(sb.LIVE_RUN_ID):
            raise SystemExit("clarification requests remain open after closure")
    finally:
        store.close()

    payload = {
        "phase": "5.17A",
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — CLARIFICATION CLOSURES FROM B19-B22 — NOT A REAL "
            "CUSTOMER CONTACT OR APPROVAL"
        ),
        "run_id": sb.LIVE_RUN_ID,
        "store": sb.LIVE_CLARIFICATION_DB,
        "store_sha256_before": store_sha_before,
        "store_sha256_after": _sha(CLARIFICATION_DB),
        "owner_decision_record": "docs/fin-509/phase5.17a-owner-decisions.json",
        "commercial_record_version": commercial.get("commercial_record_version"),
        "revision": 7,
        "open_before": 5,
        "open_after": 0,
        "closed_request_ids": list(OPEN_REQUESTS),
        "mappings": mapping,
        "historical_rows": [
            {
                "request_id": row["request_id"],
                "status": row["status"],
                "row_sha256": _row_sha(row),
            }
            for row in historical
        ],
        "owner_decision_links": {
            "B19": ["clar-c0c9f3c13af1f6dc", "clar-63f6172e067c6d6c"],
            "B20": ["clar-92b960e9c5231cf6"],
            "B21": ["clar-6a1572c91b7aaf34"],
            "B22": ["clar-3d31703c9521380e"],
            "B23": "no open clarification; repeated rejection",
            "B24": "no open clarification; acceptance-pack statement",
            "B25": "no open clarification; GDPR evidence",
        },
        "customer_contacted": False,
        "external_writes": 0,
    }
    if CLOSURE_JSON.exists():
        previous = json.loads(CLOSURE_JSON.read_text(encoding="utf-8"))
        if previous.get("mappings") != payload["mappings"]:
            raise SystemExit("closure artifact already exists with different content")
    else:
        CLOSURE_JSON.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return payload


def main() -> int:
    payload = build()
    print(
        json.dumps(
            {
                "closure_artifact": str(CLOSURE_JSON.relative_to(ROOT)),
                "closed": payload["closed_request_ids"],
                "open_after": payload["open_after"],
                "historical_rows_unchanged": True,
                "external_writes": 0,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
