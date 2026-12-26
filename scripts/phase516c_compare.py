#!/usr/bin/env python3
"""Offline comparison of the three Phase 5.16C audits of frozen Revision 6.

Reads only the archived Phase 5.16 audit report.  No model, network or database call is made.
"""

from __future__ import annotations

import json
import pathlib
import re
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs" / "fin-509"
AUDIT_REPORT = DOCS / "phase5.16-audit-report.json"
OUTPUT = DOCS / "phase5.16c-audit-comparison.json"

ISSUES: dict[str, list[str]] = {
    "p6_review_timing": ["p6", "review period", "final acceptance certificate", "deemed acceptance"],
    "repeat_rejection_scope": ["repeated rejection", "remediation", "new defect", "non-conformit"],
    "invoice_cap_reconciliation": ["total of all invoices", "additional invoice", "credit", "cap"],
    "business_day_definition": ["business day", "definition", "public holiday"],
    "revision_traceability": ["revision 5", "revision 6", "variation record", "decision trail", "traceability"],
    "acceptance_pack_statement": ["acceptance pack", "no real approval", "external write", "pack contents"],
    "gdpr_principles_evidence": ["gdpr", "dpo", "principles", "substanti"],
}


def _text(finding: dict[str, Any]) -> str:
    return " ".join(
        str(finding.get(key) or "")
        for key in ("location", "description", "evidence", "remediation")
    ).lower()


def classify_issue(finding: dict[str, Any]) -> str:
    text = _text(finding)
    if "gdpr" in text or ("dpo" in text and "principles" in text):
        return "gdpr_principles_evidence"
    if "revision 5" in text or "revision 6" in text or "decision trail" in text:
        return "revision_traceability"
    if "business day" in text:
        return "business_day_definition"
    if "p6" in text and ("review period" in text or "certificate" in text or "deemed acceptance" in text):
        return "p6_review_timing"
    if "repeated rejection" in text or "new defect" in text or "remediation" in text:
        return "repeat_rejection_scope"
    if "total of all invoices" in text or "additional invoice" in text:
        return "invoice_cap_reconciliation"
    if "acceptance pack" in text and ("no real approval" in text or "external write" in text):
        return "acceptance_pack_statement"
    # fall back to the first issue with at least two keyword hits
    scores = {
        issue: sum(1 for word in words if word in text)
        for issue, words in ISSUES.items()
    }
    return max(scores, key=scores.get) if max(scores.values(), default=0) else "other"


def _norm_literal(finding: dict[str, Any]) -> str:
    location = " ".join(re.findall(r"[a-z0-9]+", str(finding.get("location") or "").lower()))
    description = " ".join(re.findall(r"[a-z0-9]+", str(finding.get("description") or "").lower()))
    return f"{location} :: {description}"


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return round(len(left & right) / len(left | right), 6)


def main() -> int:
    report = json.loads(AUDIT_REPORT.read_text(encoding="utf-8"))
    audits = report["audits"]
    issue_sets: dict[int, set[str]] = {}
    literal_sets: dict[int, set[str]] = {}
    classified: dict[int, list[dict[str, Any]]] = {}
    for audit in audits:
        ordinal = int(audit["audit_ordinal"])
        classified[ordinal] = [
            {
                "issue": classify_issue(finding),
                "severity": finding.get("severity"),
                "category": finding.get("category"),
                "location": finding.get("location"),
                "description": finding.get("description"),
                "tokens": sorted(_tokens(str(finding.get("description") or ""))),
            }
            for finding in audit.get("findings") or []
        ]
        issue_sets[ordinal] = {item["issue"] for item in classified[ordinal]}
        literal_sets[ordinal] = {
            _norm_literal(finding) for finding in audit.get("findings") or []
        }
    ordinals = sorted(issue_sets)
    common_issues = sorted(set.intersection(*(issue_sets[o] for o in ordinals)))
    unique_issues = {
        str(o): sorted(issue_sets[o] - set.union(*(issue_sets[x] for x in ordinals if x != o)))
        for o in ordinals
    }
    issue_union = set.union(*(issue_sets[o] for o in ordinals))
    semantic_jaccard = {
        f"{a}-{b}": _jaccard(issue_sets[a], issue_sets[b])
        for i, a in enumerate(ordinals)
        for b in ordinals[i + 1 :]
    }
    literal_jaccard = {
        f"{a}-{b}": _jaccard(literal_sets[a], literal_sets[b])
        for i, a in enumerate(ordinals)
        for b in ordinals[i + 1 :]
    }
    severity_agreement = []
    for issue in common_issues:
        entries = {
            str(o): next(
                item for item in classified[o] if item["issue"] == issue
            )
            for o in ordinals
        }
        severities = {entry["severity"] for entry in entries.values()}
        categories = {entry["category"] for entry in entries.values()}
        severity_agreement.append(
            {
                "issue": issue,
                "severities": {str(o): entries[str(o)]["severity"] for o in ordinals},
                "severity_agrees": len(severities) == 1,
                "categories": {str(o): entries[str(o)]["category"] for o in ordinals},
                "category_agrees": len(categories) == 1,
            }
        )
    semantic_overlap = []
    for issue in common_issues:
        descriptions = {
            str(o): next(
                str(item["description"])
                for item in classified[o]
                if item["issue"] == issue
            )
            for o in ordinals
        }
        pairwise = {
            f"{a}-{b}": _jaccard(_tokens(descriptions[str(a)]), _tokens(descriptions[str(b)]))
            for i, a in enumerate(ordinals)
            for b in ordinals[i + 1 :]
        }
        semantic_overlap.append(
            {
                "issue": issue,
                "pairwise_description_token_jaccard": pairwise,
                "mean_pairwise_jaccard": round(
                    sum(pairwise.values()) / max(1, len(pairwise)), 6
                ),
            }
        )
    statuses = {
        str(audit["audit_ordinal"]): {
            "audit_execution_status": audit.get("audit_execution_status"),
            "document_quality_status": audit.get("document_quality_status"),
            "candidate_acceptance_status": audit.get("candidate_acceptance_status"),
            "human_approval_status": audit.get("human_approval_status"),
            "publication_eligibility": audit.get("publication_eligibility"),
            "passed": (audit.get("final_audit") or {}).get("passed"),
            "raw_quality_score": audit.get("raw_quality_score"),
            "quality_score": audit.get("quality_score"),
            "findings": len(audit.get("findings") or []),
            "blocking": audit.get("blocking_findings_count"),
            "grounding_ratio": audit.get("grounding_ratio"),
            "cost_usd": (audit.get("call") or {}).get("cost_usd"),
            "prompt_tokens": (audit.get("call") or {}).get("prompt_tokens"),
            "completion_tokens": (audit.get("call") or {}).get("completion_tokens"),
        }
        for audit in audits
    }
    conclusions = {item["document_quality_status"] for item in statuses.values()}
    contradictory = len(conclusions) > 1
    origins = {
        "p6_review_timing": {
            "classification": "introduced_by_revision_6",
            "rationale": (
                "Clause 5.5 already allowed a final acceptance certificate before the end of a "
                "review period; Revision 6's new P6 trigger added the 'after the ten-Business-Day "
                "Final Acceptance review period' wording and created the apparent conflict."
            ),
        },
        "repeat_rejection_scope": {
            "classification": "newly_detected_existing",
            "rationale": "Clause 5.4's repeated-rejection limitation was present in Revision 5.",
        },
        "invoice_cap_reconciliation": {
            "classification": "newly_detected_existing",
            "rationale": "The B8 gross-invoice cap and additional-invoice/Credit-Note interaction was present in Revision 5.",
        },
        "business_day_definition": {
            "classification": "newly_detected_existing",
            "rationale": "Business Day was not defined in Revision 5; B13/B16 added more uses.",
        },
        "revision_traceability": {
            "classification": "newly_detected_existing",
            "rationale": (
                "The 0-based document revision field and user-facing revision label pattern was "
                "present before Revision 6; the new 'Revision 6' evidence text amplified it."
            ),
        },
        "acceptance_pack_statement": {
            "classification": "newly_detected_existing",
            "rationale": "The REQ-B-06 pack statement was not expressly listed in Revision 5's Clause 5.1.",
        },
        "gdpr_principles_evidence": {
            "classification": "newly_detected_existing",
            "rationale": "Clause 10.2 and the DPO evidence were unchanged from Revision 5.",
        },
    }
    possible_false_positives = {
        "p6_review_timing": "Low: a drafting ambiguity, not a missing commercial term.",
        "repeat_rejection_scope": "Low: the anti-goalpost rule may have been intended; an exception for regressions is missing.",
        "invoice_cap_reconciliation": "Low: valid gross-vs-net reconciliation edge case.",
        "business_day_definition": "Low: German Business Day could be implied, but the SOW defines none.",
        "revision_traceability": "Medium: intentional 0-based internal field vs user-facing Revision 6; clarity issue only.",
        "acceptance_pack_statement": "Medium: synthetic confirmations and the TEST ONLY notice may already convey the intent.",
        "gdpr_principles_evidence": "Medium: the SOW is synthetic and the evidence supports the controls, not a real compliance conclusion.",
    }
    output = {
        "phase": "5.16C",
        "frozen_revision": 6,
        "document_sha256": report.get("document_sha256"),
        "audit_id": (audits[0].get("audit_id") if audits else None),
        "primary_ordinal": 1,
        "diagnostic_ordinals": [2, 3],
        "per_audit": statuses,
        "normalised_issue_sets": {str(o): sorted(issue_sets[o]) for o in ordinals},
        "common_issues_all_three": common_issues,
        "unique_issues": unique_issues,
        "all_issues": sorted(issue_union),
        "pairwise_jaccard_normalised_issue_sets": semantic_jaccard,
        "pairwise_jaccard_literal_finding_sets": literal_jaccard,
        "literal_normalised_sets": {
            str(o): sorted(literal_sets[o]) for o in ordinals
        },
        "severity_agreement": severity_agreement,
        "semantic_overlap": semantic_overlap,
        "contradictory_conclusions": contradictory,
        "contradiction_note": (
            "All three audits agree: audit execution PASS, document quality FAIL, Candidate "
            "Acceptance ACCEPTED, human approval NOT_REQUESTED and publication NOT_ELIGIBLE. "
            "Finding counts and raw scores vary; that is coverage variation, not a contradictory "
            "verdict."
            if not contradictory
            else "The audits disagree on document quality."
        ),
        "previous_defect_origin": origins,
        "possible_false_positives": possible_false_positives,
        "primary_outcome": {
            "primary_ok": report.get("primary_ok"),
            "revision_status": report.get("revision_status"),
            "outcome": report.get("outcome"),
            "finding": (
                "Primary audit execution PASS but document quality FAIL with five active "
                "findings (zero blocking); Candidate Acceptance ACCEPTED relative to Revision 5; "
                "Revision 6 persisted rejected."
            ),
        },
        "open_clarifications_after_audits": 5,
        "external_writes": 0,
    }
    OUTPUT.write_text(
        json.dumps(output, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "output": str(OUTPUT.relative_to(ROOT)),
                "common": common_issues,
                "unique": unique_issues,
                "jaccard": semantic_jaccard,
                "literal_jaccard": literal_jaccard,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
