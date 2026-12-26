#!/usr/bin/env python3
"""Close the two open Scenario B clarification requests from owner decisions B10 and B11.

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
CLOSURE_JSON = DOCS / "phase5.15a-clarification-closures.json"
REV5_JSON = DOCS / "phase5.15b-revision-5-candidate.json"
CHECKS_JSON = DOCS / "phase5.15b-deterministic-checks.json"
CLARIFICATION_DB = ROOT / sb.LIVE_CLARIFICATION_DB
SYNTHETIC_ACTOR = (
    "SYNTHETIC B10-B11 OWNER DECISION RECORD 5.15A-1 — NOT A REAL PERSON OR APPROVAL"
)
OPEN_REQUESTS = {
    "clar-27044a5c96ee520f": {
        "decision": "B10",
        "source": (
            "docs/fin-509/phase5.15a-owner-decisions.json (B10); commercial record 5.15A-1 "
            "payments[0].trigger and termination_reconciliation.p1 in "
            "docs/fin-509/scenario-b/commercial-terms.json"
        ),
        "applied_wording": (
            "Clause 4.2(a) and payment_schedule.P1 carry the exact B10 text: "
            f"'{rules.B10_P1_TRIGGER_STATEMENT}' Clause 4.4 now separates the standalone P1 "
            "trigger, the P2-P5 milestone triggers and the Final-Acceptance P6 trigger. Clause "
            "15.3 records that no separate offline demonstration is required; schedule_basis and "
            "assumptions_and_dependencies make the project calendar start and both P1 earning "
            "conditions unambiguous. Schedule 2, the synthetic sources and the rendered PDF "
            "carry the same structured position."
        ),
        "verification": (
            "sowsprint.review.scenario_b_upgrade.build_scenario_b_revision_5_candidate "
            "produced Revision 5 deterministically; "
            "sowsprint.review.scenario_b_rules.revision_4_finding_resolution reported "
            "4; payment_schedule.P1 resolved; advanced deterministic checks reported 0 findings; "
            "live validation and PDF consistency passed. No separate offline-demonstration "
            "condition remains in the P1 trigger, and Clause 4.4 no longer limits every trigger "
            "to M1-M4."
        ),
    },
    "clar-973239f3b694b20c": {
        "decision": "B11",
        "source": (
            "docs/fin-509/phase5.15a-owner-decisions.json (B11); commercial record 5.15A-1 "
            "termination_reconciliation.reconciliation in "
            "docs/fin-509/scenario-b/commercial-terms.json"
        ),
        "applied_wording": (
            "Clause 15.5 carries the exact B11 text: "
            f"'{rules.B11_FINAL_RECONCILIATION_STATEMENT}' It adds that a late delivery does "
            "not extend the refund period. Schedule 2 carries the ten-Business-Day deadline, "
            "the earlier-of refund basis and the precise final-reconciliation statement. The B8 "
            "Credit Note, pro-rata, P1, P6, no-double-counting, USD 480,000 maximum and "
            "positive/zero/negative balance rules are retained."
        ),
        "verification": (
            "sowsprint.review.scenario_b_rules.revision_4_finding_resolution reported 15 "
            "resolved; the ten-Business-Day deadline, earlier-of refund trigger and non-extension "
            "sentence are present in Clause 15.5 and Schedule 2; advanced deterministic checks "
            "reported 0 findings; live validation and PDF consistency passed."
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
    if not REV5_JSON.is_file() or not CHECKS_JSON.is_file():
        raise SystemExit("Revision 5 and its deterministic checks must be built before closure")
    rev5 = json.loads(REV5_JSON.read_text(encoding="utf-8"))
    document = rev5["document"]
    checks = json.loads(CHECKS_JSON.read_text(encoding="utf-8"))
    inputs = sbl.load_live_inputs()
    commercial = inputs["commercial"]
    if rules.consistency_findings(
        document,
        commercial,
        blueprint_fixture=inputs["blueprint_fixture"],
        manifest=inputs["manifest"],
    ):
        raise SystemExit("Revision 5 failed deterministic consistency before closure")
    if not checks.get("five_deterministic_checks", {}).get("ok"):
        raise SystemExit("Revision 5 deterministic checks are not all green")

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
        if len([row for row in before if row["status"] == OPEN]) != 2:
            raise SystemExit("expected exactly two open Scenario B clarification requests")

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
                revision=5,
                origin=(
                    f"{item['decision']} owner decision; applied deterministically in Scenario B "
                    "Revision 5"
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
        historical = [
            row for row in after if row["request_id"] not in OPEN_REQUESTS
        ]
        before_historical = [
            row for row in before if row["request_id"] not in OPEN_REQUESTS
        ]
        if [_row_sha(row) for row in historical] != [
            _row_sha(row) for row in before_historical
        ]:
            raise SystemExit("a historical Scenario B clarification row changed")
        if store.open_requests(sb.LIVE_RUN_ID):
            raise SystemExit("clarification requests remain open after closure")
    finally:
        store.close()

    payload = {
        "phase": "5.15A",
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — CLARIFICATION CLOSURES FROM B10-B11 — NOT A REAL "
            "CUSTOMER CONTACT OR APPROVAL"
        ),
        "run_id": sb.LIVE_RUN_ID,
        "store": sb.LIVE_CLARIFICATION_DB,
        "store_sha256_before": store_sha_before,
        "store_sha256_after": _sha(CLARIFICATION_DB),
        "owner_decision_record": "docs/fin-509/phase5.15a-owner-decisions.json",
        "commercial_record_version": commercial.get("commercial_record_version"),
        "revision": 5,
        "open_before": 2,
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
            "B10": "clar-27044a5c96ee520f",
            "B11": "clar-973239f3b694b20c",
            "B12": "no open clarification; Blueprint and SOWB-13 acceptance mechanism only",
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
