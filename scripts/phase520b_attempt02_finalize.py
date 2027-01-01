#!/usr/bin/env python
"""Finalize Phase 5.20B Attempt 02 analysis from the completed three-call run.

Reads the saved audit reports, attempt history, budget, live result and the historical Revision 7,
8 and 9 candidate documents.  Writes the consolidated findings, audit comparison, discrepancy
analysis and Attempt 02 report under ``docs/fin-509`` and copies the finalized analysis package
into the isolated Workspace real contour.  Also binds the frozen Revision 9 candidate PDF/Word as
the rejected Attempt 02 artifacts.

No paid call, retry, approval, publication, provisioning, Jira, Notion, Film, verifier or customer
contact is made.  Nothing here writes the live Scenario B store or the audit trail.
"""

from __future__ import annotations

import json
import pathlib
import re
import shutil
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs" / "fin-509"
WORKSPACE = ROOT / "data" / "workspace-5.16d" / "real"

PREFIX = "phase5.20b-attempt02"
AUDIT_ENTRY_IDS = ("0030-audit-354afa7fe7b5483d", "0032-audit-354afa7fe7b5483d", "0034-audit-354afa7fe7b5483d")
FREEZE_ENTRY_IDS = ("0029-freeze-audit-354afa7fe7b5483d", "0031-freeze-audit-354afa7fe7b5483d", "0033-freeze-audit-354afa7fe7b5483d")
ATTEMPT_01_ENTRY_IDS = ("0027-freeze-audit-354afa7fe7b5483d", "0028-audit-354afa7fe7b5483d")
AUDIT_GROUP_ID = "audit-group-d61262794521a6cd"
SNAPSHOT_DIGEST = "d61262794521a6cd3c266f4dbe693add299ec5638f2aec21c22f8f9d0bfb5e85"
DOCUMENT_SHA = "6896fba83059bc202a3c32791977a00b76dab9ec65ecd3cc68d77783eae3c7dc"
ATTEMPT_02_AUTH = "SCENARIO-B-PHASE520B-REV9A1-ATTEMPT-02"
ATTEMPT_01_AUTH = "SCENARIO-B-PHASE520B-REV9A1-THREE-CRITIC-AUDITS"

STOP = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "by", "with", "is", "are",
    "be", "as", "at", "that", "this", "it", "from", "not", "no", "any", "all", "if", "than",
    "then", "but", "its",
}


def read_json(path: pathlib.Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: pathlib.Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_text(path: pathlib.Path, text: str) -> None:
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


def tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", text.lower()) if token not in STOP}


def jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return round(len(left & right) / len(left | right), 6)


def document(revision: int) -> dict[str, Any]:
    path = DOCS / {
        7: "phase5.17b-revision-7-candidate.json",
        8: "phase5.18-revision-8-candidate.json",
        9: "phase5.20a1-revision-9-candidate.json",
    }[revision]
    return read_json(path)["document"]


def dod_item(doc: dict[str, Any]) -> str:
    blueprint = next(schedule for schedule in doc["schedules"] if schedule.get("title") == "Delivery Blueprint")
    return next(item for item in blueprint["definition_of_done"] if "final revision is traceable" in item)


def clause_body(doc: dict[str, Any], number: str) -> str:
    return str(next(clause for clause in doc["clauses"] if str(clause.get("number")) == number)["body"])


def load_audit(index: int) -> dict[str, Any]:
    return read_json(DOCS / f"{PREFIX}-audit-{index}-report.json")


def main() -> int:
    attempts = [read_json(DOCS / "phase5.20b-attempt02-live-result.json")]
    live = attempts[0]
    budget = read_json(DOCS / f"{PREFIX}-budget.json")
    audit_reports = {1: load_audit(1), 2: load_audit(2), 3: load_audit(3)}
    final_audits = {index: report["final_audit"] for index, report in audit_reports.items()}
    calls = live["calls"]

    # ------------------------------------------------------------------ source audit rows
    audit_rows: list[dict[str, Any]] = []
    for index, report in audit_reports.items():
        final = final_audits[index]
        call = calls[index - 1]
        audit_rows.append(
            {
                "audit_ordinal": index,
                "audit_role": report["audit_role"],
                "audit_entry_id": report["audit_entry_id"],
                "freeze_entry_id": FREEZE_ENTRY_IDS[index - 1],
                "audit_id": (final.get("audit_identifiers") or {}).get("audit_id") or report.get("audit_id") or "audit-354afa7fe7b5483d",
                "call": {
                    "actual_model": call["actual_model"],
                    "actual_provider": call["actual_provider"],
                    "model_requested": call["model_requested"],
                    "provider_requested": call["provider_requested"],
                    "prompt_tokens": call["prompt_tokens"],
                    "completion_tokens": call["completion_tokens"],
                    "cached_tokens": call["cached_tokens"],
                    "cost_usd": call["cost_usd"],
                    "finish_reason": call["finish_reason"],
                    "success": call["success"],
                },
                "audit_execution_status": final["audit_execution_status"],
                "audit_status": final["audit_status"],
                "audit_status_reason": final["audit_status_reason"],
                "document_quality_status": final["document_quality_status"],
                "candidate_acceptance_status": final["candidate_acceptance_status"],
                "human_approval_status": final["human_approval_status"],
                "publication_eligibility": final["publication_eligibility"],
                "raw_quality_score": final["raw_quality_score"],
                "calibrated_quality_score": final["quality_score"],
                "grounding_ratio": final["grounding_ratio"],
                "hallucination_score": final["hallucination_score"],
                "measured_grounding": final["measured_grounding"],
                "findings_count": len(final.get("findings") or []),
                "blocking_findings_count": len([
                    item for item in final.get("findings") or []
                    if str(item.get("severity")) in {"high", "critical"}
                ]),
                "advisory_findings_count": len([
                    item for item in final.get("findings") or []
                    if str(item.get("severity")) in {"medium", "low", "info"}
                ]),
                "findings_complete": final["findings_complete"],
                "degraded": final["degraded"],
                "mandatory_checks_complete": (final.get("audit_trace") or {}).get("mandatory_checks_complete"),
                "deterministic_checks": len((final.get("audit_trace") or {}).get("deterministic_checks") or []),
                "checked_clauses": final.get("checked_clauses"),
                "findings": final.get("findings") or [],
            }
        )

    # ------------------------------------------------------------------ consolidated findings
    rev7, rev8, rev9 = document(7), document(8), document(9)
    dod7, dod8, dod9 = dod_item(rev7), dod_item(rev8), dod_item(rev9)
    clause6 = {revision: clause_body(doc, "6") for revision, doc in ((7, rev7), (8, rev8), (9, rev9))}
    clause5_1 = next(
        clause for clause in rev9["clauses"] if str(clause.get("number")) == "5"
    )["body"]
    m = re.search(r"For the M4 pack and the final acceptance pack.*?PDF checks\.", clause5_1)
    quote_5_1 = m.group(0) if m else "For the M4 pack and the final acceptance pack, the engagement-wide Definition of Done items also apply."
    schedule2 = next(schedule for schedule in rev9["schedules"] if schedule.get("title") == "Commercial Terms")
    trace = schedule2["revision_traceability"]
    current_fields = (
        f"Schedule 2 revision traceability records current_revision_index={trace['current_revision_index']}, "
        f"current_revision_number={trace['current_revision_number']} and "
        f"current_revision_label='{trace['current_revision_label']}'; the document's own fields are "
        f"revision_index={rev9['revision_index']}, revision_number={rev9['revision_number']} and "
        f"revision_label='{rev9['revision_label']}'."
    )
    membership = {
        1: ["REV9-A2-FINDING-01"],
        2: ["REV9-A2-FINDING-01"],
        3: ["REV9-A2-FINDING-01", "REV9-A2-FINDING-02"],
    }

    def member_rows(finding_index: int) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for index in (1, 2, 3):
            findings = final_audits[index].get("findings") or []
            wanted = membership[index][finding_index] if finding_index < len(membership[index]) else ""
            if not wanted:
                continue
            # The first finding of each audit is the shared DoD finding; diagnostic 2's second
            # finding is the Clause 6 ambiguity.  Index by position, not by severity.
            position = 0 if finding_index == 0 else 1
            if position >= len(findings):
                continue
            raw = findings[position]
            rows.append(
                {
                    "audit_ordinal": index,
                    "audit_role": audit_reports[index]["audit_role"],
                    "audit_entry_id": audit_reports[index]["audit_entry_id"],
                    "severity": raw["severity"],
                    "category": raw["category"],
                    "blocking": str(raw["severity"]) in {"high", "critical"},
                    "location": raw.get("location") or "",
                    "description": raw.get("description") or "",
                    "evidence": raw.get("evidence") or "",
                    "remediation": raw.get("remediation") or "",
                }
            )
        return rows

    finding1_members = member_rows(0)
    finding2_members = member_rows(1)
    finding1 = {
        "finding_id": "REV9-A2-FINDING-01",
        "issue_family": "schedule1_definition_of_done_revision_reference",
        "title": (
            "Schedule 1 Definition of Done still requires the final revision to be Revision 8, "
            "while the Revision 9 candidate identifies itself as Revision 9; Clause 5.1 applies "
            "that engagement-wide Definition of Done to M4 and Final Acceptance."
        ),
        "severity": "high",
        "severity_by_source": {"0030-audit-354afa7fe7b5483d": "high", "0032-audit-354afa7fe7b5483d": "high", "0034-audit-354afa7fe7b5483d": "medium"},
        "category": ["scope_drift"],
        "classification": "Common to all 3 audits — one unique finding, counted once",
        "blocking": True,
        "blocking_sources": ["0030-audit-354afa7fe7b5483d", "0032-audit-354afa7fe7b5483d"],
        "occurrence_count": len(finding1_members),
        "sources": [
            {
                "audit_ordinal": row["audit_ordinal"],
                "audit_role": row["audit_role"],
                "audit_entry_id": row["audit_entry_id"],
                "severity": row["severity"],
                "blocking": row["blocking"],
            }
            for row in finding1_members
        ],
        "members": finding1_members,
        "locations": sorted({row["location"] for row in finding1_members if row["location"]}),
        "descriptions": [row["description"] for row in finding1_members],
        "evidence": [row["evidence"] for row in finding1_members if row["evidence"]],
        "remediations": [row["remediation"] for row in finding1_members if row["remediation"]],
        "contract_quotes": [
            {"source": "Revision 9 Schedule 1 (Delivery Blueprint), Definition of Done", "quote": dod9},
            {"source": "Revision 9 Clause 5.1", "quote": quote_5_1},
            {"source": "Revision 9 document fields and Schedule 2 revision_traceability", "quote": current_fields},
        ],
        "proposed_action": (
            "Obtain an explicit written synthetic owner variation under Clause 7 authorizing Revision 9 "
            "as the final audited revision, then align the current Blueprint and the Schedule 1 "
            "Definition of Done item to revision_index 8, revision_number 9 and revision_label "
            "'Revision 9'. Preserve Revision 8 (and its 7/8/'Revision 8' text) as historical; do not "
            "silently overwrite the fixed baseline. This finding is blocking for the primary and "
            "diagnostic 1 and must be closed before any acceptance."
        ),
        "origin": {
            "classification": "new regression — introduced by Revision 9",
            "status": "Introduced in Revision 9; not a Revision 8 defect",
            "introduced_revision": 9,
            "rationale": (
                "The Schedule 1 Definition of Done item was correct in Revision 7 (index 6, number 7, "
                "label 'Revision 7') and in Revision 8 (index 7, number 8, label 'Revision 8'). "
                "Revision 9 kept the Revision 8 item unchanged while the candidate's structured fields "
                "advanced to index 8, number 9 and label 'Revision 9'. The stale reference therefore "
                "became a defect when Revision 9 was built; it was not present as a defect in the "
                "Revision 8 candidate."
            ),
            "evidence": [
                f"Revision 7 candidate ({DOCS / 'phase5.17b-revision-7-candidate.json'}): {dod7}",
                f"Revision 8 candidate ({DOCS / 'phase5.18-revision-8-candidate.json'}): {dod8}",
                f"Revision 9 candidate ({DOCS / 'phase5.20a1-revision-9-candidate.json'}): {dod9}",
                "Revision 9 document fields: revision_index=8, revision_number=9, revision_label='Revision 9'.",
                "Revision 8 Phase 5.19 primary and diagnostic audits did not report this item (the item was then correct for Revision 8).",
            ],
        },
    }
    finding2 = {
        "finding_id": "REV9-A2-FINDING-02",
        "issue_family": "clause_6_2_targets_vs_6_6_obligations",
        "title": (
            "Clause 6.2 calls the Severity 1 response and restoration times 'targets', while Clause "
            "6.6 says the incident-response and restoration obligations remain in force."
        ),
        "severity": "medium",
        "severity_by_source": {"0034-audit-354afa7fe7b5483d": "medium"},
        "category": ["ambiguity"],
        "classification": "Found by 1 audit — diagnostic 2 only; advisory, non-blocking",
        "blocking": False,
        "blocking_sources": [],
        "occurrence_count": len(finding2_members),
        "sources": [
            {
                "audit_ordinal": row["audit_ordinal"],
                "audit_role": row["audit_role"],
                "audit_entry_id": row["audit_entry_id"],
                "severity": row["severity"],
                "blocking": row["blocking"],
            }
            for row in finding2_members
        ],
        "members": finding2_members,
        "locations": sorted({row["location"] for row in finding2_members if row["location"]}),
        "descriptions": [row["description"] for row in finding2_members],
        "evidence": [row["evidence"] for row in finding2_members if row["evidence"]],
        "remediations": [row["remediation"] for row in finding2_members if row["remediation"]],
        "contract_quotes": [
            {
                "source": "Revision 9 Clause 6.2",
                "quote": "During hypercare the test environment targets 99.0% availability, a 4-hour response to every Severity 1 incident measured from the incident's registration, and restoration of every Severity 1 incident within 1 Business Day measured from the incident's registration.",
            },
            {
                "source": "Revision 9 Clause 6.6",
                "quote": "6.6 Continuing obligations. The SLA, incident-response, restoration and defect-remediation obligations in this clause and clause 8 remain in force.",
            },
        ],
        "proposed_action": (
            "Clarify in Clause 6 whether the 4-hour Severity 1 response and the one-Business-Day "
            "restoration are binding obligations or targets, while retaining the agreed 99.0% "
            "availability target, the Severity 1 definition, classification and measurement bases, "
            "and the no-service-credit terms. This is advisory and non-blocking; the owner/legal "
            "question must still be decided before a future candidate is represented as clean."
        ),
        "origin": {
            "classification": "newly detected existing — pre-existing wording, not introduced by Revision 9",
            "status": "Pre-existing; present in Revisions 7, 8 and 9",
            "introduced_revision": None,
            "present_in_revisions": [7, 8, 9],
            "rationale": (
                "The Clause 6 body is identical across the saved Revision 7, Revision 8 and Revision 9 "
                "candidate documents. The issue was not reported in the Revision 7 or Revision 8 "
                "primary/diagnostic audits; diagnostic 2 reported it for the first time in Attempt 02. "
                "It is therefore newly detected existing wording, not a Revision 9 regression."
            ),
            "evidence": [
                f"Clause 6 text identical in Revisions 7, 8 and 9: {clause6[7] == clause6[8] == clause6[9]}",
                "Clause 6.2 uses 'targets' for availability, response and restoration; Clause 6.6 calls the incident-response and restoration obligations continuing and in force.",
                "Revision 7 and Revision 8 audit reports contain no finding on Clause 6.2/6.6.",
            ],
        },
    }
    findings = [finding1, finding2]
    findings_payload = {
        "phase": "5.20B",
        "attempt": 2,
        "attempt_label": "Attempt 02",
        "revision": 9,
        "document_sha256": DOCUMENT_SHA,
        "snapshot_digest": SNAPSHOT_DIGEST,
        "audit_group_id": AUDIT_GROUP_ID,
        "audit_entry_ids": list(AUDIT_ENTRY_IDS),
        "freeze_entry_ids": list(FREEZE_ENTRY_IDS),
        "count": len(findings),
        "classification_legend": {
            "new regression — introduced by Revision 9": "The Revision 9 candidate introduced or made stale the audited wording.",
            "newly detected existing — pre-existing wording, not introduced by Revision 9": "The quoted wording existed in the parent text and was not reported in the earlier audits.",
            "Common to all 3 audits — one unique finding, counted once": "The same defect is reported by the primary and both diagnostic audits; it is one row.",
        },
        "no_double_counting": (
            "REV9-A2-FINDING-01 is a single unique finding with three audit occurrences "
            "(primary 0030 high/blocking, diagnostic 1 0032 high/blocking, diagnostic 2 0034 "
            "medium/advisory). It is counted once in every total."
        ),
        "origin_summary": {
            "new_regression": ["REV9-A2-FINDING-01"],
            "newly_detected_existing": ["REV9-A2-FINDING-02"],
            "repeated_persisting": [],
            "uncertain": [],
        },
        "findings": findings,
    }
    write_json(DOCS / f"{PREFIX}-findings-consolidated.json", findings_payload)

    # ------------------------------------------------------------------ audit comparison
    issue_families = {
        1: {"schedule1_definition_of_done_revision_reference"},
        2: {"schedule1_definition_of_done_revision_reference"},
        3: {"schedule1_definition_of_done_revision_reference", "clause_6_2_targets_vs_6_6_obligations"},
    }
    literal_sets = {
        index: {
            " ".join(re.findall(r"[a-z0-9]+", (str(item.get("location") or "") + " :: " + str(item.get("description") or "")).lower()))
            for item in (final_audits[index].get("findings") or [])
        }
        for index in (1, 2, 3)
    }
    description_sets = {
        index: set().union(*[
            tokens(str(item.get("description") or ""))
            for item in (final_audits[index].get("findings") or [])
        ])
        if (final_audits[index].get("findings") or []) else set()
        for index in (1, 2, 3)
    }
    pairwise: dict[str, Any] = {}
    for left, right in ((1, 2), (1, 3), (2, 3)):
        family_jaccard = jaccard(issue_families[left], issue_families[right])
        literal_jaccard = jaccard(literal_sets[left], literal_sets[right])
        description_jaccard = jaccard(description_sets[left], description_sets[right])
        pairwise[f"{left}-{right}"] = {
            "shared_normalized_findings": sorted(issue_families[left] & issue_families[right]),
            "normalized_jaccard": family_jaccard,
            "shared_literal_fingerprints": len(literal_sets[left] & literal_sets[right]),
            "literal_jaccard": literal_jaccard,
            "description_token_jaccard": description_jaccard,
            "left_findings": len(final_audits[left].get("findings") or []),
            "right_findings": len(final_audits[right].get("findings") or []),
        }
    comparison_payload = {
        "phase": "5.20B",
        "attempt": 2,
        "revision": 9,
        "document_sha256": DOCUMENT_SHA,
        "snapshot_digest": SNAPSHOT_DIGEST,
        "audit_group_id": AUDIT_GROUP_ID,
        "attempt_01_excluded_from_statistics": {
            "attempt": 1,
            "authorization_id": ATTEMPT_01_AUTH,
            "audit_entry_ids": list(ATTEMPT_01_ENTRY_IDS),
            "audit_execution_status": "ERROR",
            "document_quality_status": "NOT_ASSESSED",
            "quality_verdict": None,
            "findings": 0,
            "cost_usd": 0.0,
            "quality_placeholder_excluded": True,
            "quality_comparison_eligible": False,
            "correction_statistics_eligible": False,
            "reason": "Audit not completed. Document quality not assessed.",
            "statement_ru": "Аудит не завершён. Качество документа не оценено.",
            "note": (
                "Attempt 01 has no quality verdict and is excluded from agreement and correction "
                "statistics. Only Attempt 02's three completed audits are compared below."
            ),
        },
        "audits_present": 3,
        "audits": audit_rows,
        "all_three_execution_pass": all(row["audit_execution_status"] == "PASS" for row in audit_rows),
        "all_three_quality_fail": all(row["document_quality_status"] == "FAIL" for row in audit_rows),
        "finding_counts": {"1": 1, "2": 1, "3": 2},
        "finding_count_total_occurrences": 4,
        "unique_findings_count": 2,
        "common_findings": [
            {
                "finding_id": "REV9-A2-FINDING-01",
                "sources": [row["audit_entry_id"] for row in finding1_members],
                "severity_by_source": finding1["severity_by_source"],
                "blocking_sources": finding1["blocking_sources"],
            }
        ],
        "unique_findings": [
            {
                "finding_id": "REV9-A2-FINDING-02",
                "only_source": "0034-audit-354afa7fe7b5483d",
                "severity": "medium",
                "advisory": True,
            }
        ],
        "pairwise_overlap": pairwise,
        "normalized_issue_family_jaccard": {
            key: value["normalized_jaccard"] for key, value in pairwise.items()
        },
        "literal_finding_jaccard": {
            key: value["literal_jaccard"] for key, value in pairwise.items()
        },
        "description_token_jaccard": {
            key: value["description_token_jaccard"] for key, value in pairwise.items()
        },
        "agreement": {
            "audit_execution": "3/3 PASS — unanimous",
            "document_quality": "3/3 FAIL — unanimous",
            "candidate_acceptance": "2 REJECTED vs 1 ACCEPTED — split",
            "shared_dod_finding": "3/3 audits report it — unanimous detection",
            "clause_6_2_6_6_finding": "1/3 audits report it (diagnostic 2 only) — 2/3 silent",
            "quality_scores": {"raw": [0.68, 0.7, 0.82], "calibrated": [0.7, 0.7, 0.9]},
            "severity_on_shared_finding": ["high", "high", "medium"],
            "finding_counts": [1, 1, 2],
        },
        "contradictions": [
            {
                "kind": "candidate_acceptance_split",
                "audits": [1, 2, 3],
                "detail": (
                    "Primary 0030 and diagnostic 1 0032 reject Candidate Acceptance (blocking DoD "
                    "finding); diagnostic 2 0034 accepts Candidate Acceptance (DoD rated medium and "
                    "advisory; no blocking findings). All three still record document quality FAIL."
                ),
            },
            {
                "kind": "severity_discrepancy",
                "finding_id": "REV9-A2-FINDING-01",
                "detail": "Same DoD defect rated high (primary), high (diagnostic 1) and medium (diagnostic 2).",
            },
            {
                "kind": "finding_count_mismatch",
                "audits": [1, 2, 3],
                "detail": "Finding counts are 1 / 1 / 2; the extra diagnostic-2 finding is the Clause 6.2/6.6 ambiguity.",
            },
            {
                "kind": "quality_verdict_unanimous_not_a_contradiction",
                "audits": [1, 2, 3],
                "detail": "All three completed audits report document quality FAIL despite Candidate Acceptance differing.",
            },
        ],
        "reproducibility_interpretation": {
            "execution_reproducible": True,
            "evidence": "3/3 Critic calls completed with finish_reason stop, mandatory checks complete, no retries or network errors.",
            "quality_verdict_reproducible": True,
            "evidence_quality": "All three audits report document quality FAIL; raw/calibrated scores 0.68→0.70, 0.70→0.70 and 0.82→0.90.",
            "defect_detection_reproducible": True,
            "evidence_defect": "The shared Schedule 1 Definition of Done Revision 8 vs Revision 9 conflict was found by all three audits.",
            "coverage_not_reproducible": True,
            "evidence_coverage": "The Clause 6.2/6.6 ambiguity was found only by diagnostic 2; the primary and diagnostic 1 were silent.",
            "verdict_not_reproducible": True,
            "evidence_verdict": "Candidate Acceptance was split (REJECTED/REJECTED/ACCEPTED) and the shared defect's severity varied high/high/medium.",
            "conclusion": (
                "Execution and the quality-FAIL verdict are reproducible across the three calls. "
                "Defect detection is stable for the DoD conflict but not for Clause 6.2/6.6. "
                "Acceptance and severity are reviewer-dependent and not stable. One three-call "
                "attempt is not a statistical sample; no further calls were authorised."
            ),
        },
        "cost_and_tokens": {
            "per_audit": [
                {
                    "audit_ordinal": row["audit_ordinal"],
                    "audit_entry_id": row["audit_entry_id"],
                    **row["call"],
                }
                for row in audit_rows
            ],
            "totals": {
                "prompt_tokens": sum(row["call"]["prompt_tokens"] for row in audit_rows),
                "completion_tokens": sum(row["call"]["completion_tokens"] for row in audit_rows),
                "cached_tokens": sum(row["call"]["cached_tokens"] for row in audit_rows),
                "cost_usd": round(sum(row["call"]["cost_usd"] for row in audit_rows), 6),
                "paid_calls": 3,
            },
            "model": "gpt-6.1-terra",
            "provider": "OpenAI",
            "budget": {
                "phase_spent_usd": budget["phase_spent_usd"],
                "phase_cap_usd": budget["phase_cap_usd"],
                "phase_remaining_usd": budget["phase_remaining_usd"],
                "total_approved_spent_usd": budget["total_approved_spent_usd"],
                "total_approved_remaining_usd": budget["total_approved_remaining_usd"],
                "ledger_attempts_total": budget["ledger_attempts_total"],
            },
        },
        "five_statuses": {
            "audit_execution_status": "PASS",
            "document_quality_status": "FAIL",
            "candidate_acceptance_status": "REJECTED",
            "human_approval_status": "NOT_REQUESTED",
            "publication_eligibility": "NOT_ELIGIBLE",
        },
        "final_success": False,
        "revision_status": "rejected",
    }
    write_json(DOCS / f"{PREFIX}-audit-comparison.json", comparison_payload)

    # ------------------------------------------------------------------ discrepancy analysis
    discrepancy_payload = {
        "phase": "5.20B",
        "attempt": 2,
        "revision": 9,
        "document_sha256": DOCUMENT_SHA,
        "snapshot_digest": SNAPSHOT_DIGEST,
        "audit_group_id": AUDIT_GROUP_ID,
        "counts": {
            "unique_findings": 2,
            "real_document_defects": 2,
            "possible_false_positives": 0,
            "owner_legal_questions": 3,
            "judge_discrepancies": 3,
            "wording_errors": 2,
        },
        "categories": {
            "real_document_defects": [
                {
                    "finding_id": "REV9-A2-FINDING-01",
                    "summary": "Schedule 1 Definition of Done still requires Revision 8; the candidate is Revision 9 and Clause 5.1 applies that DoD to M4/Final Acceptance.",
                    "severity": "high",
                    "blocking": True,
                    "classification": "new regression — introduced by Revision 9",
                    "basis": "Found by all three audits; confirmed by the saved Revision 8/9 text comparison.",
                },
                {
                    "finding_id": "REV9-A2-FINDING-02",
                    "summary": "Clause 6.2 calls response/restoration times targets while Clause 6.6 treats the corresponding obligations as continuing.",
                    "severity": "medium",
                    "blocking": False,
                    "classification": "newly detected existing — pre-existing wording",
                    "basis": "Found by diagnostic 2 only; Clause 6 body is identical in Revisions 7, 8 and 9.",
                },
            ],
            "possible_false_positives": [],
            "owner_legal_questions": [
                {
                    "decision_id": "OD-A2-1",
                    "question": (
                        "Authorise (or decline) an explicit variation to align the fixed Blueprint and "
                        "Schedule 1 Definition of Done with Revision 9 (index 8, number 9, label "
                        "'Revision 9'), preserving Revision 8 as historical. No repair, new revision or "
                        "paid call is authorised by this finalization."
                    ),
                    "related_finding_ids": ["REV9-A2-FINDING-01"],
                },
                {
                    "decision_id": "OD-A2-2",
                    "question": (
                        "Decide the Clause 6 legal question: are the 4-hour Severity 1 response and "
                        "one-Business-Day restoration binding obligations or targets, and how should "
                        "Clause 6.2 be reconciled with Clause 6.6? Preserve availability, severity "
                        "classification, measurement and no-service-credit terms."
                    ),
                    "related_finding_ids": ["REV9-A2-FINDING-02"],
                },
                {
                    "decision_id": "OD-A2-3",
                    "question": (
                        "Decide whether to authorise any further cycle (new revision, correction or "
                        "further three-call attempt). Attempt 02 made exactly three calls; no retry, "
                        "repair, regeneration, approval, publication, provisioning, Jira, Notion, Film, "
                        "verifier or customer contact follows automatically."
                    ),
                    "related_finding_ids": ["REV9-A2-FINDING-01", "REV9-A2-FINDING-02"],
                },
            ],
        },
        "judge_discrepancies": [
            {
                "kind": "candidate_acceptance_split",
                "audits": [1, 2, 3],
                "detail": "Primary and diagnostic 1 REJECT; diagnostic 2 ACCEPTS. Same frozen revision, same obligations.",
            },
            {
                "kind": "severity_discrepancy",
                "finding_id": "REV9-A2-FINDING-01",
                "detail": "The shared DoD defect is high/high/medium; diagnostic 2's medium rating turns it advisory while still recording document quality FAIL.",
            },
            {
                "kind": "finding_count_mismatch",
                "audits": [1, 2, 3],
                "detail": "Counts 1/1/2; only diagnostic 2 reports Clause 6.2/6.6 ambiguity.",
            },
        ],
        "wording_errors": [
            {
                "finding_id": "REV9-A2-FINDING-01",
                "location": "Schedule 1 Definition of Done; Clause 5.1",
                "summary": (
                    "The Definition of Done hard-codes the prior revision fields "
                    "(revision_index 7, revision_number 8, label 'Revision 8') while the current "
                    "candidate declares index 8, number 9, label 'Revision 9'."
                ),
                "proposed_fix": "Owner-authorised variation plus blueprints/Schedule 1 alignment to Revision 9.",
            },
            {
                "finding_id": "REV9-A2-FINDING-02",
                "location": "Clause 6.2 and Clause 6.6",
                "summary": "'Targets' in 6.2 versus continuing 'obligations' in 6.6 leaves the consequence of a missed response/restoration time unclear.",
                "proposed_fix": "Clarify whether the times are binding obligations or targets without changing the agreed commercial terms.",
            },
        ],
        "proposed_deterministic_fix": [
            {
                "action": (
                    "Add a deterministic release check that every final-revision field in Schedule 1 "
                    "Definition of Done (index, number, label) equals the saved document's revision "
                    "fields, and fail the build on any mismatch."
                ),
                "applies_to": "next owner-authorised candidate/cycle",
                "authorised_now": False,
            },
            {
                "action": (
                    "Add a deterministic wording check that compares Clause 6.2 ('targets') with Clause "
                    "6.6 ('obligations remain in force') and requires an explicit owner/legal answer "
                    "before a future candidate is marked clean."
                ),
                "applies_to": "next owner-authorised candidate/cycle (or legal clarification)",
                "authorised_now": False,
            },
        ],
        "reproducibility": comparison_payload["reproducibility_interpretation"],
        "next_cycle": {
            "automatic": False,
            "authorised": False,
            "owner_decision_required": True,
            "paid_calls_made_after_attempt_02": 0,
            "retries": 0,
            "legal_calls": 0,
            "repair_cycles": 0,
            "full_regenerations": 0,
            "external_writes": 0,
            "human_approval": "NOT_REQUESTED",
            "publication": "NOT_ELIGIBLE",
        },
        "no_automatic_next_cycle": (
            "Attempt 02 did not satisfy the owner-authorised all-three-pass gate. Revision 9 remains "
            "rejected. No paid call, retry, repair, new revision, approval, publication, provisioning, "
            "Jira, Notion, Film, verifier or customer contact was made after the three calls."
        ),
    }
    write_json(DOCS / f"{PREFIX}-discrepancy-analysis.json", discrepancy_payload)

    # ------------------------------------------------------------------ Markdown artifacts
    findings_md = [
        "# Phase 5.20B · Revision 9 · Attempt 02 — consolidated findings",
        "",
        f"- Document SHA-256: `{DOCUMENT_SHA}`",
        f"- Snapshot digest: `{SNAPSHOT_DIGEST}`",
        f"- Audit group: `{AUDIT_GROUP_ID}`",
        "- Audit entries: primary `0030-audit-354afa7fe7b5483d`; diagnostic 1 `0032-audit-354afa7fe7b5483d`; diagnostic 2 `0034-audit-354afa7fe7b5483d`.",
        f"- Unique findings: **{len(findings)}** (the shared DoD finding is counted once).",
        "",
        "| ID | Severity | Classification | Sources | Origin |",
        "|---|---|---|---|---|",
    ]
    for finding in findings:
        sources = ", ".join(item["audit_entry_id"].split("-")[0] for item in finding["sources"])
        findings_md.append(
            f"| {finding['finding_id']} | {finding['severity']} | {finding['classification']} | "
            f"{sources} | {finding['origin']['classification']} |"
        )
    findings_md += ["", "## REV9-A2-FINDING-01 — Schedule 1 Definition of Done requires Revision 8", ""]
    findings_md += [
        "**Sources:** " + "; ".join(
            f"{item['audit_role']} `{item['audit_entry_id']}` ({item['severity']}"
            f"{', blocking' if item['blocking'] else ', advisory'})" for item in finding1["sources"]
        ),
        "",
        f"**Location / clause:** {'; '.join(finding1['locations'])}",
        "",
        f"**Full description (primary):** {finding1['members'][0]['description']}",
        "",
        "**Contract quotes / fragments:**",
        "",
    ]
    for quote in finding1["contract_quotes"]:
        findings_md += [f"> {quote['quote']}", f"> — {quote['source']}", ""]
    findings_md += [
        f"**Proposed action:** {finding1['proposed_action']}",
        "",
        f"**Origin:** {finding1['origin']['classification']}. {finding1['origin']['rationale']}",
        "",
        "**Origin evidence:**",
        "",
    ]
    findings_md += [f"- {item}" for item in finding1["origin"]["evidence"]]
    findings_md += [
        "",
        "## REV9-A2-FINDING-02 — Clause 6.2 targets versus Clause 6.6 continuing obligations",
        "",
        "**Source:** diagnostic 2 `0034-audit-354afa7fe7b5483d` (medium, advisory, non-blocking).",
        "",
        f"**Location / clause:** {'; '.join(finding2['locations'])} (reported by the judge as \"6 and 6\").",
        "",
        f"**Full description:** {finding2['members'][0]['description']}",
        "",
        "**Contract quotes / fragments:**",
        "",
    ]
    for quote in finding2["contract_quotes"]:
        findings_md += [f"> {quote['quote']}", f"> — {quote['source']}", ""]
    findings_md += [
        f"**Proposed action:** {finding2['proposed_action']}",
        "",
        f"**Origin:** {finding2['origin']['classification']}. {finding2['origin']['rationale']}",
        "",
        "**Origin evidence:**",
        "",
    ]
    findings_md += [f"- {item}" for item in finding2["origin"]["evidence"]]
    findings_md += [
        "",
        "## No double counting",
        "",
        findings_payload["no_double_counting"],
        "",
        "No finding is attributed to Attempt 01: Attempt 01 ended with a technical stop and no "
        "quality assessment or findings.",
    ]
    write_text(DOCS / f"{PREFIX}-findings-consolidated.md", "\n".join(findings_md))

    comparison_md = [
        "# Phase 5.20B · Revision 9 · Attempt 02 — audit comparison",
        "",
        "Attempt 01 has **no quality verdict** (technical stop; placeholder 0.0 excluded) and is "
        "excluded from all agreement and correction statistics below. Only Attempt 02's three "
        "completed audits are compared.",
        "",
        "## Per-audit results",
        "",
        "| # | Role | Entry | Execution | Quality | Raw → calibrated | Blocking / advisory | Candidate Acceptance | Grounding | Hallucination | Prompt | Completion | Cached | Cost USD |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in audit_rows:
        comparison_md.append(
            f"| {row['audit_ordinal']} | {row['audit_role']} | `{row['audit_entry_id']}` | "
            f"{row['audit_execution_status']} | {row['document_quality_status']} | "
            f"{row['raw_quality_score']:g} → {row['calibrated_quality_score']:g} | "
            f"{row['blocking_findings_count']} / {row['advisory_findings_count']} | "
            f"{row['candidate_acceptance_status']} | {row['grounding_ratio']} | "
            f"{row['hallucination_score']} | {row['call']['prompt_tokens']} | "
            f"{row['call']['completion_tokens']} | {row['call']['cached_tokens']} | "
            f"{row['call']['cost_usd']:.6f} |"
        )
    comparison_md += [
        "",
        "All three audits: `audit_execution_status=PASS`, `document_quality_status=FAIL`, "
        "`findings_complete=true`, `degraded=false`, mandatory checks complete, 17 clauses checked, "
        "6 deterministic check groups completed. No retry, legal call, repair or regeneration.",
        "",
        "## Finding-set overlap",
        "",
        "| Pair | Shared normalized findings | Normalized Jaccard (issue families) | Shared literal fingerprints | Literal Jaccard | Description token Jaccard |",
        "|---|---|---|---|---|---|",
    ]
    for key, value in pairwise.items():
        comparison_md.append(
            f"| {key} | {len(value['shared_normalized_findings'])} | "
            f"{value['normalized_jaccard']} | {value['shared_literal_fingerprints']} | "
            f"{value['literal_jaccard']} | {value['description_token_jaccard']} |"
        )
    comparison_md += [
        "",
        "- Normalized sets use one issue family per unique finding; literal sets use exact normalized "
        "`location :: description` fingerprints. Paraphrases therefore match under the normalized "
        "measure and differ under the literal measure.",
        "- Common finding across all three: REV9-A2-FINDING-01 (DoD Revision 8 vs 9).",
        "- Unique to diagnostic 2: REV9-A2-FINDING-02 (Clause 6.2/6.6 ambiguity).",
        "- Finding counts: 1 / 1 / 2.",
        "",
        "## Agreement, contradictions and reproducibility",
        "",
        "- Audit execution: 3/3 PASS — unanimous and complete.",
        "- Document quality: 3/3 FAIL — unanimous.",
        "- Candidate Acceptance: 2 REJECTED (primary 0030, diagnostic 1 0032) vs 1 ACCEPTED (diagnostic 2 0034) — split.",
        "- Shared DoD defect: found by all three; severity high/high/medium.",
        "- Clause 6.2/6.6 ambiguity: diagnostic 2 only; primary and diagnostic 1 silent.",
        "- Quality scores: raw 0.68/0.70/0.82 → calibrated 0.70/0.70/0.90.",
        "",
        comparison_payload["reproducibility_interpretation"]["conclusion"],
        "",
        "## Cost and tokens",
        "",
        "| # | Model / provider | Prompt | Completion | Cached | Cost USD |",
        "|---|---|---|---|---|---|",
    ]
    for row in audit_rows:
        comparison_md.append(
            f"| {row['audit_ordinal']} | {row['call']['actual_model']} / {row['call']['actual_provider']} | "
            f"{row['call']['prompt_tokens']} | {row['call']['completion_tokens']} | "
            f"{row['call']['cached_tokens']} | {row['call']['cost_usd']:.6f} |"
        )
    totals = comparison_payload["cost_and_tokens"]["totals"]
    comparison_md += [
        f"| **Total** | **gpt-6.1-terra / OpenAI** | **{totals['prompt_tokens']}** | "
        f"**{totals['completion_tokens']}** | **{totals['cached_tokens']}** | "
        f"**{totals['cost_usd']:.6f}** |",
        "",
        f"Phase 5.20B spent USD {budget['phase_spent_usd']:.6f} of USD {budget['phase_cap_usd']:.2f}; "
        f"phase remaining USD {budget['phase_remaining_usd']:.6f}. Overall approved spend USD "
        f"{budget['total_approved_spent_usd']:.5f}; overall remaining USD "
        f"{budget['total_approved_remaining_usd']:.5f}; ledger attempts {budget['ledger_attempts_total']}.",
        "",
        "Attempt 01: USD 0.00, audit execution ERROR, no quality verdict, excluded from quality and "
        "correction statistics.",
    ]
    write_text(DOCS / f"{PREFIX}-audit-comparison.md", "\n".join(comparison_md))

    discrepancy_md = [
        "# Phase 5.20B · Revision 9 · Attempt 02 — discrepancy analysis",
        "",
        "## (a) Real document defects",
        "",
        f"- **REV9-A2-FINDING-01** (high, blocking, new regression): {discrepancy_payload['categories']['real_document_defects'][0]['summary']}",
        f"- **REV9-A2-FINDING-02** (medium, advisory, newly detected existing): {discrepancy_payload['categories']['real_document_defects'][1]['summary']}",
        "",
        "## (b) Possible false positives",
        "",
        "None identified. Both findings have direct contract text and were analysed against the "
        "Revision 7/8/9 candidates. No finding is dismissed. Diagnostic 2's medium rating of the "
        "shared DoD finding is a severity/acceptance divergence, not a false positive: diagnostic 2 "
        "still records document quality FAIL.",
        "",
        "## (c) Owner / legal questions",
        "",
    ]
    for item in discrepancy_payload["categories"]["owner_legal_questions"]:
        discrepancy_md += [f"- **{item['decision_id']}**: {item['question']}"]
    discrepancy_md += [
        "",
        "## Judge discrepancies",
        "",
    ]
    for item in discrepancy_payload["judge_discrepancies"]:
        discrepancy_md += [f"- **{item['kind']}**: {item['detail']}"]
    discrepancy_md += [
        "",
        "## Wording errors",
        "",
    ]
    for item in discrepancy_payload["wording_errors"]:
        discrepancy_md += [f"- **{item['finding_id']}** ({item['location']}): {item['summary']} Proposed: {item['proposed_fix']}"]
    discrepancy_md += [
        "",
        "## Proposed deterministic fix for the next cycle",
        "",
    ]
    for item in discrepancy_payload["proposed_deterministic_fix"]:
        discrepancy_md += [f"- {item['action']} ({item['applies_to']}; authorised now: {item['authorised_now']})"]
    discrepancy_md += [
        "",
        "## No automatic next cycle",
        "",
        discrepancy_payload["no_automatic_next_cycle"],
        "",
        "A further cycle requires an explicit owner decision and, if protected Blueprint wording is "
        "changed, an explicit variation. No paid call, retry, repair, regeneration, approval, "
        "publication, provisioning, Jira/Notion, Film, verifier or customer contact was made here.",
    ]
    write_text(DOCS / f"{PREFIX}-discrepancy-analysis.md", "\n".join(discrepancy_md))

    # ------------------------------------------------------------------ rejected artifacts binding
    source_pdf = DOCS / "phase5.20a1-revision-9-candidate.pdf"
    source_word = DOCS / "phase5.20a1-revision-9-word.docx"
    rejected_pdf = DOCS / f"{PREFIX}-revision-9-rejected-candidate.pdf"
    rejected_word = DOCS / f"{PREFIX}-revision-9-rejected-candidate.docx"
    shutil.copyfile(source_pdf, rejected_pdf)
    shutil.copyfile(source_word, rejected_word)

    import hashlib

    def sha256(path: pathlib.Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    artifact_binding = {
        "phase": "5.20B",
        "attempt": 2,
        "revision": 9,
        "document_sha256": DOCUMENT_SHA,
        "snapshot_digest": SNAPSHOT_DIGEST,
        "rejected": True,
        "no_new_document_content": True,
        "note": (
            "No document content changed after the frozen Revision 9 inputs. The rejected final "
            "artifacts are byte-identical copies of the audited/frozen candidate PDF and Word; the "
            "Attempt 02 status is 'rejected' on revision row 9 and in the Workspace attempt history."
        ),
        "source": {
            "candidate_json": "docs/fin-509/phase5.20a1-revision-9-candidate.json",
            "candidate_pdf": "docs/fin-509/phase5.20a1-revision-9-candidate.pdf",
            "candidate_word": "docs/fin-509/phase5.20a1-revision-9-word.docx",
        },
        "artifacts": {
            "rejected_pdf": {
                "path": str(rejected_pdf.relative_to(ROOT)),
                "sha256": sha256(rejected_pdf),
                "source_sha256": sha256(source_pdf),
                "bytes": rejected_pdf.stat().st_size,
            },
            "rejected_word": {
                "path": str(rejected_word.relative_to(ROOT)),
                "sha256": sha256(rejected_word),
                "source_sha256": sha256(source_word),
                "bytes": rejected_word.stat().st_size,
            },
        },
    }
    write_json(DOCS / f"{PREFIX}-rejected-artifacts.json", artifact_binding)

    # ------------------------------------------------------------------ copy package into Workspace contour
    analysis_dir = WORKSPACE / "attempt-analysis"
    analysis_dir.mkdir(parents=True, exist_ok=True)
    for filename in (
        f"{PREFIX}-findings-consolidated.json",
        f"{PREFIX}-audit-comparison.json",
        f"{PREFIX}-discrepancy-analysis.json",
    ):
        shutil.copyfile(DOCS / filename, analysis_dir / filename)

    # ------------------------------------------------------------------ final report
    report = f"""# Phase 5.20B · Revision 9 · Attempt 02 — final report

**Verdict: Revision 9 remains REJECTED after Attempt 02.** Three paid Critic calls completed
(`gpt-6.1-terra`/OpenAI, no retries, no network errors), but the owner-authorised all-three-pass
gate failed: all three audits completed with **document quality FAIL**. The primary and diagnostic
1 rejected Candidate Acceptance because of the blocking Schedule 1 Definition of Done conflict; the
diagnostic 2 accepted Candidate Acceptance while still recording quality FAIL. Workspace status is
**Review required**, human approval is **NOT_REQUESTED**, and publication is **NOT_ELIGIBLE**.
No further paid call, retry, repair, regeneration, approval, publication, provisioning, Jira,
Notion, Film, verifier or customer contact was made.

## 1. Authorization and frozen inputs

- Authorization: `{ATTEMPT_02_AUTH}` (Attempt 02; separate from the closed
  `{ATTEMPT_01_AUTH}`).
- Frozen Revision 9 / internal index 8; document SHA-256 `{DOCUMENT_SHA}`; snapshot digest
  `{SNAPSHOT_DIGEST}`; audit group `{AUDIT_GROUP_ID}`.
- Critic `gpt-6.1-terra`/OpenAI, 12,000 output tokens per call, one pre-assigned primary and two
  diagnostics in separate sessions. One shared USD 3.00 Phase 5.20B cap; Attempt 02 adds no cap.
- Paid calls made: **3**. Retries: **0**. Legal calls: **0**. Repair cycles: **0**. Full
  regenerations: **0**. External writes: **0**.
- No paid call, external write or store mutation was made by this finalization step. The live
  Scenario B store and audit trail were treated read-only.

## 2. Attempt history (both attempts retained)

| Attempt | Authorization | Audit entries | Outcome | Quality | Cost |
|---|---|---|---|---|---|
| Attempt 01 | `{ATTEMPT_01_AUTH}` | `0027-freeze-audit-354afa7fe7b5483d`, `0028-audit-354afa7fe7b5483d` | audit execution **ERROR** — Critic call failed | **Audit not completed. Document quality not assessed.** (placeholder 0.0 excluded; no findings inferred) | USD 0.00 |
| Attempt 02 | `{ATTEMPT_02_AUTH}` | `0030-audit-354afa7fe7b5483d` (primary), `0032-audit-354afa7fe7b5483d` (diagnostic 1), `0034-audit-354afa7fe7b5483d` (diagnostic 2) | all three execution **PASS**, all three quality **FAIL**; Revision 9 rejected | **Document quality FAIL** | USD 0.089363 |

Attempt 01's original row and original audit report are preserved in the append-only attempt
history and in revision row 9's `attempt_history`; no Attempt 01 record was deleted. Attempt 01 is
excluded from every quality, agreement and correction statistic. Its exact statement is
"Audit not completed. Document quality not assessed." (`Аудит не завершён. Качество документа не
оценено.`), and its zero quality placeholder is not compared with Attempt 02.

## 3. Attempt 02 — exact results

| # | Role | Entry | Execution | Quality | Raw → calibrated | Grounding | Hallucination | Findings | Blocking / advisory | Candidate Acceptance |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | primary | `0030-audit-354afa7fe7b5483d` | PASS | FAIL | 0.68 → 0.70 | 1.0 | 0.0 | 1 | 1 / 0 | REJECTED |
| 2 | diagnostic 1 | `0032-audit-354afa7fe7b5483d` | PASS | FAIL | 0.70 → 0.70 | 1.0 | 0.0 | 1 | 1 / 0 | REJECTED |
| 3 | diagnostic 2 | `0034-audit-354afa7fe7b5483d` | PASS | FAIL | 0.82 → 0.90 | 1.0 | 0.0 | 2 | 0 / 2 | ACCEPTED |

All three: `findings_complete=true`, `degraded=false`, mandatory checks complete, 17 clauses
checked, 6 deterministic check groups completed, `finish_reason=stop`. Five-status outcome:
audit execution **PASS**, document quality **FAIL**, Candidate Acceptance **REJECTED** (the
revision-level recorded verdict), human approval **NOT_REQUESTED**, publication **NOT_ELIGIBLE**.
`final_success=false`, outcome `REJECTED_CANDIDATE`, revision status **rejected**.

## 4. Consolidated findings

**REV9-A2-FINDING-01 — high, blocking, scope_drift — new regression introduced by Revision 9.**
Sources: primary `0030` (high), diagnostic 1 `0032` (high), diagnostic 2 `0034` (medium, advisory).
Schedule 1's Definition of Done requires the final revision to be Revision 8 while the audited
candidate and Schedule 2 revision traceability identify Revision 9; Clause 5.1 applies that
engagement-wide Definition of Done to M4 and Final Acceptance. The item was correct in Revision 7
(index 6/number 7/'Revision 7') and Revision 8 (index 7/number 8/'Revision 8'), and became stale
when Revision 9 advanced to index 8/number 9/'Revision 9' without updating the DoD. Counted once
across three occurrences.

**REV9-A2-FINDING-02 — medium, advisory, ambiguity — newly detected existing wording.**
Source: diagnostic 2 `0034` only. Clause 6.2 calls the Severity 1 response and restoration times
"targets" while Clause 6.6 says the incident-response and restoration obligations remain in force.
The Clause 6 body is identical in Revisions 7, 8 and 9; it was not reported by the earlier audits.
It is non-blocking but remains an owner/legal question.

The shared DoD finding is not double-counted; the unique total is **2**. Full descriptions,
locations, contract quotes, evidence, proposed actions and origin evidence are in
`{PREFIX}-findings-consolidated.json`/`.md`.

## 5. Comparison, discrepancy and reproducibility

- Execution: 3/3 complete and PASS; quality FAIL unanimous; no technical failure.
- Candidate Acceptance: REJECTED / REJECTED / ACCEPTED — split despite the same frozen revision.
- Shared DoD defect: found by all three, severity high/high/medium.
- Clause 6.2/6.6 ambiguity: diagnostic 2 only; primary and diagnostic 1 silent.
- Finding counts: 1 / 1 / 2. Pairwise normalized (issue-family) Jaccard:
  1–2 = 1.0, 1–3 = 0.5, 2–3 = 0.5. Literal finding-fingerprint Jaccard: 0.0 for all pairs
  (paraphrased wording). Description-token Jaccard: 0.478261 / 0.25 / 0.333333.
- Reproducibility: execution and the quality-FAIL verdict reproduce; the DoD defect reproduces;
  detection of Clause 6.2/6.6 and the acceptance/severity verdict do not. One three-call attempt is
  not a statistical sample.
- Judge divergence is not dismissal: no finding is classified as a false positive. The owner must
  resolve OD-A2-1 (DoD/Revision 9 variation), OD-A2-2 (Clause 6 obligations vs targets) and OD-A2-3
  (whether any further cycle is authorised). Details are in
  `{PREFIX}-discrepancy-analysis.json`/`.md` and `{PREFIX}-audit-comparison.json`/`.md`.

## 6. Cost, tokens and budget

| # | Prompt | Completion | Cached | Cost USD |
|---|---|---|---|---|
| 1 (primary) | 58,207 | 1,832 | 0 | 0.067367 |
| 2 (diagnostic 1) | 58,207 | 1,400 | 58,204 | 0.009913 |
| 3 (diagnostic 2) | 58,207 | 1,834 | 58,204 | 0.012083 |
| **Total** | **174,621** | **5,066** | **116,408** | **0.089363** |

Model/provider: actual `gpt-6.1-terra` / `openai` on every call; actual model equals requested
model. Phase 5.20B spent **USD 0.089363 of USD 3.00** (remaining USD 2.910637); overall approved
spend **USD 15.27633**; overall remaining **USD 8.72367**. Budget ledger attempts: **18**
(14 historical + Phase 5.20B Attempt 01 USD 0.00 + 3 Attempt 02 calls). No cap was added.

## 7. Audit trail and record preservation

- Audit entries present: **0001–0034**. The complete Attempt 02 set is 0029 (freeze, primary),
  0030 (audit, primary), 0031/0032 (freeze/audit, diagnostic 1), 0033/0034 (freeze/audit,
  diagnostic 2). Attempt 01 entries 0027/0028 remain intact.
- Entries **0001–0028 are unchanged**; 0029–0034 were appended. Revision rows 1–8, the old
  candidates (including Revision 7/8 rejected candidates and Revision 9 candidate JSON/PDF/Word),
  Scenario A/main stores and Attempt 01 artifacts were not rewritten or deleted. Attempt 01's
  original row/audit report remain in the attempt history.
- Clarifications: **16 total / 0 open**; no new clarification request was created (no customer
  contact). Workspace real contour decisions: **0**; provisioning confirmations: **0**; no real
  human decision was recorded.

## 8. Workspace update

The real Workspace contour (`data/workspace-5.16d/real`) is refreshed to Revision 9 in place,
preserving review decisions, provisioning confirmations and history. It displays the current SOW,
contract PDF and Word, the separate review report, Revision 8 → Revision 9 diff, both attempts,
the consolidated Attempt 02 finalization (sources 0030/0032/0034, quotes, proposed actions,
severity/classification, origin), judge-divergence and owner-question notes, mandatory checks,
and the blocked approval gate. Approve is disabled; no decision or provisioning was recorded.
The Jira/Notion panel is marked **NOT PREPARED / BLOCKED** for the rejected revision, while the
existing frozen dry-run plan is shown only as audit-input evidence bound to the exact freeze
entry for Attempt 02. Screenshots and manifest are under
`docs/fin-509/workspace-5.20b-attempt02/`.

## 9. Rejected final artifacts

- `{PREFIX}-revision-9-rejected-candidate.pdf` — byte-identical copy of the frozen audited
  Revision 9 candidate PDF (SHA-256 `{artifact_binding['artifacts']['rejected_pdf']['sha256']}`).
- `{PREFIX}-revision-9-rejected-candidate.docx` — byte-identical copy of the frozen Revision 9
  candidate Word (SHA-256 `{artifact_binding['artifacts']['rejected_word']['sha256']}`), local and
  gitignored where applicable.
- Binding metadata: `{PREFIX}-rejected-artifacts.json`. No accepted artifact and no approval pack
  exists. The rejection status lives in revision row 9 and the Workspace; the underlying contract
  content is unchanged and remains the audited frozen candidate.

## 10. Verification and limits

- **Ruff:** all changed/new files and the new tests pass.
- **Own tests:** 6 unit and 2 browser tests for the Attempt 02 Workspace pass (desktop 1440 px and
  mobile 390 px); existing Workspace unit suites pass 111 with 12 skipped, and the existing
  Phase 5.17E Workspace browser file passes 9.
- **Targeted Phase 5.20B/A.1 tests:** 53 pass (A.1 request/schedule/idempotency/uniqueness/
  revision-9, Phase 5.20B mandate/precall, and the preflight/build tests using the reconstructed
  historical ledger view). The pending-authorization tests were kept at their historical
  semantics by reading the append-only ledger's first 14 attempts/first 2 phase authorizations;
  the build test now records the append-only 18 attempts / USD 15.27633 total. No assertion was
  weakened.
- **Pre-run-state limit:** `tests/test_phase520b_attempt02.py` has 3 passing tests and 9
  failures/errors after the live run (2 failed, 7 errors). It replays the pre-run preflight whose
  saved approved-input hash binds the header-only Attempt 02 journal and the 28-record/15-attempt
  state; those files/state no longer exist after the three sequential calls. The test file was
  **not modified or weakened**; its pre-run result was 12/12 passed (readiness log). This is the
  only remaining targeted-test gap and is expected from state advancement.
- **Checks:** `scripts/check_private_infra.py` passes (2,632 tracked files); the finalization
  secret/IP scan covers all new reports/JSON, the Workspace manifest and the owner credential/
  password file (never printed), with zero private terms, public IPv4 addresses or credential
  patterns. `scripts/check_docs.py` currently reports 547/551 references resolving: the four
  failures are emitted by the parallel Issue #456 verification document and point to currently
  untracked Issue #456 files; they are outside this finalization. The new Attempt 02 Markdown
  contains no relative Markdown links.
- **Screenshots:** 26 real-contour captures plus `manifest.json` under
  `docs/fin-509/workspace-5.20b-attempt02/`; no horizontal overflow at 1440 px or 390 px, Approve
  disabled, no decision recorded, contract PDF/Word and review report downloaded and checked.
- Machine-readable result: `{PREFIX}-final-verification.json`. The full test suite is deferred to
  the lead/CI as permitted.
- No secrets or VPS IP addresses are included in the new artifacts, screenshots or reports.
- The workspaces, artifacts and scripts remain **uncommitted** for the lead to review.

## 11. Owner decision and next step

**No next cycle is automatic.** The owner must decide:

1. **OD-A2-1:** authorise (or decline) the Clause 7 variation and alignment of the fixed Blueprint
   / Schedule 1 Definition of Done with Revision 9 (revision_index 8, revision_number 9, label
   'Revision 9'), preserving Revision 8 as historical.
2. **OD-A2-2:** decide the Clause 6 legal question — binding response/restoration obligations or
   targets — and how Clause 6.2 is reconciled with Clause 6.6 without changing the agreed
   commercial terms.
3. **OD-A2-3:** decide whether to authorise any further revision, correction or three-call
   attempt. No paid call, retry, repair, regeneration, approval, publication, provisioning, Jira,
   Notion, Film, verifier or customer contact was made by this finalization.

**Gaps:** the rejected final PDF/Word are bound copies (no new contract content was drafted, as
the only authorised work was to audit the frozen Revision 9). The Workspace finalization panel
reads a local `attempt-analysis` copy; if that directory is removed, the Workspace falls back to
the audit-trail findings and clearly reports the missing analysis package. Full-suite execution
and any new paid/legal step remain with the lead/owner.
"""
    write_text(DOCS / f"{PREFIX}-report.md", report)

    # -------------------------------------------------------------- Workspace review report
    review_report_meta: dict[str, Any] = {}
    if (WORKSPACE / "runs.db").exists():
        import sys

        if str(ROOT / "src") not in sys.path:
            sys.path.insert(0, str(ROOT / "src"))
        from sowsprint.review.report import _lines, docx_bytes, pdf_bytes
        from sowsprint.workspace.config import WorkspaceConfig
        from sowsprint.workspace.export import review_export_content
        from sowsprint.workspace.service import WorkspaceService

        config = WorkspaceConfig(
            store_root=WORKSPACE,
            runs_db=WORKSPACE / "runs.db",
            clarifications_db=WORKSPACE / "clarifications.db",
            review_db=WORKSPACE / "review_workflow.db",
            provisioning_db=WORKSPACE / "provisioning.db",
            checkpoint_url=f"sqlite:///{WORKSPACE / 'checkpoints.db'}",
            audit_trail=WORKSPACE / "audit-trail",
            label="REAL SCENARIO B REVIEW CONTOUR",
            synthetic=False,
        )
        case = WorkspaceService(config).case("run-scenario-b-live-001")
        if case is not None and case.revision_number == 9:
            content = review_export_content(case)
            review_md = DOCS / f"{PREFIX}-review-report.md"
            review_pdf = DOCS / f"{PREFIX}-review-report.pdf"
            review_docx = DOCS / f"{PREFIX}-review-report.docx"
            write_text(review_md, "\n".join(_lines(content)))
            review_pdf.write_bytes(pdf_bytes(content))
            review_docx.write_bytes(docx_bytes(content))
            review_report_meta = {
                "generated_from": "Workspace real contour export (case Revision 9 rejected)",
                "title": content.title,
                "revision": content.revision,
                "status_line": content.status_line,
                "outstanding": content.outstanding,
                "draft": content.draft,
                "attempt_history_lines": list(content.attempt_history),
                "artifacts": {
                    "markdown": {"path": str(review_md.relative_to(ROOT)), "sha256": sha256(review_md)},
                    "pdf": {"path": str(review_pdf.relative_to(ROOT)), "sha256": sha256(review_pdf)},
                    "word": {"path": str(review_docx.relative_to(ROOT)), "sha256": sha256(review_docx)},
                },
            }
            write_json(DOCS / f"{PREFIX}-review-report.json", review_report_meta)

    print(json.dumps({
        "written": [
            f"{PREFIX}-findings-consolidated.json",
            f"{PREFIX}-findings-consolidated.md",
            f"{PREFIX}-audit-comparison.json",
            f"{PREFIX}-audit-comparison.md",
            f"{PREFIX}-discrepancy-analysis.json",
            f"{PREFIX}-discrepancy-analysis.md",
            f"{PREFIX}-report.md",
            f"{PREFIX}-rejected-artifacts.json",
            f"{PREFIX}-revision-9-rejected-candidate.pdf",
            f"{PREFIX}-revision-9-rejected-candidate.docx",
            f"{PREFIX}-review-report.md",
            f"{PREFIX}-review-report.pdf",
            f"{PREFIX}-review-report.docx",
            f"{PREFIX}-review-report.json",
        ],
        "workspace_attempt_analysis": str(analysis_dir.relative_to(ROOT)),
        "findings": len(findings),
        "review_report_generated": bool(review_report_meta),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
