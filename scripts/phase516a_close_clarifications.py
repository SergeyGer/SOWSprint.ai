#!/usr/bin/env python3
"""Close the two open Scenario B clarification requests from owner decisions B13 and B14.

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
CLOSURE_JSON = DOCS / "phase5.16a-clarification-closures.json"
REV6_JSON = DOCS / "phase5.16b-revision-6-candidate.json"
CHECKS_JSON = DOCS / "phase5.16b-deterministic-checks.json"
CLARIFICATION_DB = ROOT / sb.LIVE_CLARIFICATION_DB
SYNTHETIC_ACTOR = (
    "SYNTHETIC B13-B14 OWNER DECISION RECORD 5.16A-1 — NOT A REAL PERSON OR APPROVAL"
)
OPEN_REQUESTS = {
    "clar-3de6027021e7a282": {
        "decision": "B13",
        "source": (
            "docs/fin-509/phase5.16a-owner-decisions.json (B13); commercial record 5.16A-1 "
            "individual_story_acceptance object in "
            "docs/fin-509/scenario-b/commercial-terms.json"
        ),
        "applied_wording": (
            "Clause 5.1A adds individual acceptance of SOWB-10, SOWB-11 and SOWB-12 before "
            "the SOWB-13 acceptance pack: a five-Business-Day review, ten-Business-Day "
            "correction, five-Business-Day re-review and two-Business-Day escalation to an "
            "authorised Customer representative; deemed acceptance is solely for the SOWB-13 "
            "prerequisite and forming the M4 acceptance pack. Clause 5.1B states that individual "
            "story acceptance is not M4 acceptance, Final Acceptance or authorisation of P5 or "
            "P6; automatic acceptance does not create financial confirmation of story points and "
            "pro-rata on early termination counts only story points accepted by the Customer in "
            "writing. SOWB-13 is accepted with M4 and needs no preliminary acceptance; SOWB-1 "
            "to SOWB-9 are confirmed by prior milestone acceptance; decisions, rejections, "
            "deadlines and escalations are recorded with story ID and timestamp. Clause 15.4, "
            "Schedule 2, acceptance_process, assumptions, evidence and the rendered PDF carry "
            "the same position."
        ),
        "verification": (
            "sowsprint.review.scenario_b_upgrade.build_scenario_b_revision_6_candidate "
            "produced Revision 6 deterministically; Phase 5.16 mandatory-prerequisite-procedure "
            "and dependency-circularity checks reported 0 findings; "
            "revision_5_finding_resolution reported 5; Schedule 1, SOWB-13 resolved; live "
            "validation and PDF consistency passed. The five-Business-Day, "
            "ten-Business-Day, five-Business-Day and two-Business-Day periods and the written-"
            "only pro-rata basis are present."
        ),
    },
    "clar-11d9a3a2664814fe": {
        "decision": "B14",
        "source": (
            "docs/fin-509/phase5.16a-owner-decisions.json (B14); commercial record 5.16A-1 "
            "third_party_costs and pro_rata.third_party_costs in "
            "docs/fin-509/scenario-b/commercial-terms.json"
        ),
        "applied_wording": (
            "Clause 4.1, Clause 15.3, Schedule 2, the termination field, structured fields and "
            f"the evidence use exactly '{rules.B14_THIRD_PARTY_COST_STATEMENT}' No double "
            "recovery applies and third-party costs count toward the USD 480,000 maximum "
            "aggregate earned amount. The prohibited 'non-cancellable' wording is gone."
        ),
        "verification": (
            "Phase 5.16 commercial terminology consistency check reported 0 findings; the "
            "exact B14 sentence is present in Clause 4.1, Clause 15.3, Schedule 2, the "
            "structured record and the evidence; the PDF consistency check passed; "
            "advanced deterministic checks and live validation passed."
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
    if not REV6_JSON.is_file() or not CHECKS_JSON.is_file():
        raise SystemExit("Revision 6 and its deterministic checks must be built before closure")
    rev6 = json.loads(REV6_JSON.read_text(encoding="utf-8"))
    document = rev6["document"]
    checks = json.loads(CHECKS_JSON.read_text(encoding="utf-8"))
    inputs = sbl.load_live_inputs()
    commercial = inputs["commercial"]
    if rules.consistency_findings(
        document,
        commercial,
        blueprint_fixture=inputs["blueprint_fixture"],
        manifest=inputs["manifest"],
    ):
        raise SystemExit("Revision 6 failed deterministic consistency before closure")
    if not checks.get("phase516_checks", {}).get("ok"):
        raise SystemExit("Revision 6 Phase 5.16 deterministic checks are not all green")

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
                revision=6,
                origin=(
                    f"{item['decision']} owner decision; applied deterministically in Scenario B "
                    "Revision 6"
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
        "phase": "5.16A",
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — CLARIFICATION CLOSURES FROM B13-B14 — NOT A REAL "
            "CUSTOMER CONTACT OR APPROVAL"
        ),
        "run_id": sb.LIVE_RUN_ID,
        "store": sb.LIVE_CLARIFICATION_DB,
        "store_sha256_before": store_sha_before,
        "store_sha256_after": _sha(CLARIFICATION_DB),
        "owner_decision_record": "docs/fin-509/phase5.16a-owner-decisions.json",
        "commercial_record_version": commercial.get("commercial_record_version"),
        "revision": 6,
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
            "B13": "clar-3de6027021e7a282",
            "B14": "clar-11d9a3a2664814fe",
            "B15": "no open clarification; Blueprint version consistency",
            "B16": "no open clarification; schedule arithmetic",
            "B17": "no open clarification; final deemed acceptance",
            "B18": "no open clarification; retention simulation",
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
