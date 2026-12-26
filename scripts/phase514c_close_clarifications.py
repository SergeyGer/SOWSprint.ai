#!/usr/bin/env python3
"""Close the three open Scenario B clarification requests from approved B7-B9 decisions.

Only the isolated Scenario B clarification store is touched.  Each row records the matching
owner decision, its source, the applied wording and the deterministic implementation
verification.  No new commercial term is invented, no customer is contacted and no other
store or historical row is modified.  Row history is preserved in the closure artifact.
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
CLOSURE_JSON = DOCS / "phase5.14c-clarification-closures.json"
REV4_JSON = DOCS / "phase5.14b-revision-4-candidate.json"
CLARIFICATION_DB = ROOT / sb.LIVE_CLARIFICATION_DB
SYNTHETIC_ACTOR = (
    "SYNTHETIC B7-B9 OWNER DECISION RECORD 5.13A-2 / 5.14B-1 — NOT A REAL PERSON OR APPROVAL"
)

OPEN_REQUESTS = {
    "clar-82eaaedfe3a0552c": {
        "decision": "B7",
        "source": (
            "docs/fin-509/phase5.13a-owner-decisions.json (B7); commercial record 5.14B-1 "
            "liability object in docs/fin-509/scenario-b/commercial-terms.json"
        ),
        "applied_wording": (
            "Clause 9.2 (combined aggregate liability cap of USD 960,000 for data-protection "
            "breaches, intellectual-property infringement and confidentiality breaches), "
            "Clause 9.3 (non-additive total USD 960,000; general cap USD 480,000 is a "
            "sub-limit; the same damage is counted once), Clause 9.4 (gross negligence, "
            "wilful misconduct, death or personal injury and mandatory-law exceptions), "
            "Clause 14.5, Schedule 2, the executive-summary liability bullet and the "
            "compliance note."
        ),
        "verification": (
            "sowsprint.review.scenario_b_rules.consistency_findings(rev4_document, "
            "commercial 5.14B-1) reported no findings; validate_live_document passed "
            "semantic, blueprint, schedule, commercial and PDF checks; Schedule 2 carries "
            "the USD 480,000 general / USD 960,000 combined / non-additive / single-recovery "
            "fields."
        ),
    },
    "clar-72bf433070f21ce2": {
        "decision": "B8",
        "source": (
            "docs/fin-509/phase5.13a-owner-decisions.json (B8); commercial record 5.14B-1 "
            "termination_reconciliation object"
        ),
        "applied_wording": (
            "Clause 15.5: the final reconciliation tracks earned, invoiced, credited, paid and "
            "refunded separately; a positive balance produces an additional invoice; a zero "
            "balance produces no invoice; a negative balance produces a Credit Note reducing "
            "unpaid debt; an overpayment actually received above earned is returned within 30 "
            "calendar days after final reconciliation; no carry-forward. Clause 15.3 retains "
            "the P1 USD 48,000 earning conditions and the USD 480,000 maximum aggregate "
            "earned. Schedule 2 states the same structured position."
        ),
        "verification": (
            "sowsprint.review.scenario_b_rules.consistency_findings(rev4_document, "
            "commercial 5.14B-1) reported no findings; the termination-reconciliation "
            "calculator and the B8 structured record are unchanged from the approved B8 "
            "decision; Schedule 2 received the same reconciliation object."
        ),
    },
    "clar-6f79f88e3d6cff7f": {
        "decision": "B7",
        "source": (
            "docs/fin-509/phase5.13a-owner-decisions.json (B7); Phase 5.14B owner-approved "
            "exact IP liability text (docs/fin-509/phase5.14b-owner-approved-ip-text.json); "
            "commercial record 5.14B-1 field "
            "liability.intellectual_property_liability_statement"
        ),
        "applied_wording": rules.APPROVED_IP_LIABILITY_STATEMENT,
        "verification": (
            "Revision 4 intellectual_property contains the approved exact paragraph; Clause "
            "9.4 sets out the same exceptions; Clause 14.5 allocates IP infringement under "
            "Clause 9.2; Schedule 2 states the same combined USD 960,000 cap; "
            "synchronise_scenario_b_commercial_text renders all of these from the single "
            "structured record and consistency_findings reported no contradiction."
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
    if not REV4_JSON.is_file():
        raise SystemExit("Revision 4 candidate must be built before closing clarifications")
    rev4 = json.loads(REV4_JSON.read_text(encoding="utf-8"))
    document = rev4["document"]
    inputs = sbl.load_live_inputs()
    commercial = inputs["commercial"]
    findings = rules.consistency_findings(document, commercial)
    if findings:
        raise SystemExit(
            "Revision 4 failed the deterministic commercial check before clarification "
            "closure: " + "; ".join(str(item["description"]) for item in findings)
        )
    if rules.APPROVED_IP_LIABILITY_STATEMENT not in str(
        document.get("intellectual_property") or ""
    ):
        raise SystemExit("Revision 4 does not contain the approved exact IP liability text")

    store_sha_before = _sha(CLARIFICATION_DB)
    store = ClarificationStore(CLARIFICATION_DB)
    try:
        before = _rows(store)
        before_by_id = {row["request_id"]: row for row in before}
        for request_id in ("clar-82eaaedfe3a0552c", "clar-72bf433070f21ce2", "clar-6f79f88e3d6cff7f"):
            if request_id not in before_by_id:
                raise SystemExit(f"required clarification row missing: {request_id}")
            if before_by_id[request_id]["status"] != OPEN:
                raise SystemExit(
                    f"clarification {request_id} is not open; refusing to overwrite history"
                )
        if len([row for row in before if row["status"] == OPEN]) != 3:
            raise SystemExit("expected exactly three open Scenario B clarification requests")

        mapping = []
        for request_id, item in OPEN_REQUESTS.items():
            row = before_by_id[request_id]
            answer = (
                f"Resolved from the already-approved synthetic owner decision {item['decision']} "
                f"(source: {item['source']}). No new commercial term was introduced.\n\n"
                f"Applied wording: {item['applied_wording']}\n\n"
                f"Implementation verification: {item['verification']}"
            )
            updated = store.answer(
                request_id,
                answer,
                answered_by=SYNTHETIC_ACTOR,
                complete=True,
                revision=4,
                origin=(
                    f"{item['decision']} owner decision; applied deterministically in Scenario B "
                    "Revision 4"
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
                        "answer_sha256": _sha_from_text(updated.answer),
                    },
                }
            )
            if updated.status != ANSWERED:
                raise SystemExit(f"clarification {request_id} did not transition to answered")
        after = _rows(store)
        historical = [
            row
            for row in after
            if row["request_id"]
            not in {
                "clar-82eaaedfe3a0552c",
                "clar-72bf433070f21ce2",
                "clar-6f79f88e3d6cff7f",
            }
        ]
        before_historical = [
            row for row in before if row["request_id"] not in OPEN_REQUESTS
        ]
        if [(_row_sha(row)) for row in historical] != [
            _row_sha(row) for row in before_historical
        ]:
            raise SystemExit("a historical Scenario B clarification row changed")
        if store.open_requests(sb.LIVE_RUN_ID):
            raise SystemExit("clarification requests remain open after closure")
    finally:
        store.close()

    payload = {
        "phase": "5.14C",
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — CLARIFICATION CLOSURES FROM B7-B9 — NOT A REAL "
            "CUSTOMER CONTACT OR APPROVAL"
        ),
        "run_id": sb.LIVE_RUN_ID,
        "store": sb.LIVE_CLARIFICATION_DB,
        "store_sha256_before": store_sha_before,
        "store_sha256_after": _sha(CLARIFICATION_DB),
        "owner_decision_record": "docs/fin-509/phase5.13a-owner-decisions.json",
        "commercial_record_version": commercial.get("commercial_record_version"),
        "revision": 4,
        "open_before": 3,
        "open_after": 0,
        "mappings": mapping,
        "historical_rows": [
            {
                "request_id": row["request_id"],
                "status": row["status"],
                "row_sha256": _row_sha(row),
            }
            for row in historical
        ],
        "no_new_commercial_terms": True,
        "customer_contacted": False,
        "external_writes": 0,
    }
    if CLOSURE_JSON.exists():
        # A second run must not silently rewrite the evidence artifact.
        previous = json.loads(CLOSURE_JSON.read_text(encoding="utf-8"))
        if previous.get("mappings") != payload["mappings"]:
            raise SystemExit("closure artifact already exists with different content")
    else:
        CLOSURE_JSON.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return payload


def _sha_from_text(text: str) -> str:
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()


def main() -> int:
    payload = build()
    print(
        json.dumps(
            {
                "closure_artifact": str(CLOSURE_JSON.relative_to(ROOT)),
                "closed": [item["request_id"] for item in payload["mappings"]],
                "open_after": payload["open_after"],
                "historical_rows_unchanged": True,
                "new_commercial_terms": 0,
                "external_writes": 0,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
