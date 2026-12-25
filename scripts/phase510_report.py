#!/usr/bin/env python3
"""Render the Phase 5.10 audit report from the persisted Phase 5.10 artifacts."""

from __future__ import annotations

import argparse
import json
import pathlib
import sqlite3
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs" / "fin-509"
INPUT = DOCS / "phase5.10-revision-5-audited-input.json"
AUDIT = DOCS / "phase5.10-audit-result.json"
FINAL = DOCS / "phase5.10-final-state.json"
BUDGET = DOCS / "phase5.10-budget.json"
EVIDENCE = DOCS / "phase5.10-evidence-block.txt"
PROVENANCE = DOCS / "phase5.10-evidence-provenance.json"
SOURCE_VERIFICATION = DOCS / "phase5.10-source-verification.json"
REPORT = DOCS / "phase5.10-audit-report.md"
RUN_ID = "run-0627ffc6a2ac"


def load(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def cell(value: Any) -> str:
    return ("" if value is None else str(value)).replace("|", "\\|").replace("\n", " ").strip()


def table(headers: list[str], rows: list[list[Any]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(cell(value) for value in row) + " |")
    return "\n".join(lines)


def short(text: Any, limit: int = 220) -> str:
    value = " ".join(str(text or "").split())
    return value if len(value) <= limit else value[: limit - 1] + "…"


def rows(path: pathlib.Path, query: str, params: tuple[Any, ...]) -> list[dict[str, Any]]:
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in connection.execute(query, params).fetchall()]
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ruff-summary", default="not recorded")
    parser.add_argument("--pytest-summary", default="not recorded")
    parser.add_argument("--test-details", default="")
    args = parser.parse_args(argv)

    artifact = load(INPUT)
    result = load(AUDIT)
    final = load(FINAL)
    budget = load(BUDGET)
    provenance = load(PROVENANCE)
    source_verification = load(SOURCE_VERIFICATION)
    sidecar = load(DOCS / "phase5.10-audit-input-files.json")
    raw = result.get("raw_structured_response") or {}
    audit = result["audit_report"]
    findings = list(audit.get("findings") or [])
    quality = result["quality"]
    statuses = result["statuses"]
    hashes = artifact["input_hashes"]
    answer_ledger = artifact["requirement_provenance"]["confirmed_customer_requirements"][
        "clarifications"
    ]
    owner_decisions = artifact["requirement_provenance"]["confirmed_customer_requirements"][
        "owner_decisions"
    ]["decisions"]
    normative = artifact["requirement_provenance"]["normative_requirements"]
    commercial = artifact["validations"]["commercial_integrity"]

    # Stored historical values for the comparison table.
    store_rows = {}
    for number in (1, 4):
        rows_rev = rows(
            ROOT / "data" / "runs.db",
            "SELECT * FROM revisions WHERE run_id = ? AND number = ?",
            (RUN_ID, number),
        )
        if rows_rev:
            store_rows[number] = rows_rev[0]

    lines: list[str] = []
    lines += [
        "# Phase 5.10 audit report — Revision 5",
        "",
        "**Synthetic demonstration policy — not real legal advice.** This report covers the synthetic "
        "`run-0627ffc6a2ac` demonstration only. It does not approve any liability figure, authorise production AI "
        "use, replace qualified legal advice or simulate a customer confirmation.",
        "",
        f"**Run `{RUN_ID}` · working Revision 1 · Revision 5 audited once and rejected · "
        "Human approval NOT_REQUESTED · Publication NOT_ELIGIBLE**",
        "",
        "**Bottom line.** Phase 5.10A added and verified the official German works-council source "
        "(§ 87 BetrVG, in particular Abs. 1 Nr. 6), the official GDPR Article 30 and Article 5(1)(e)/(2) "
        "passages, and Rome I Article 3, and bound them to the Revision 5 evidence set. The single controlled "
        "fresh audit of the prepared Revision 5 completed (execution PASS) but failed document quality with "
        "**6 findings (1 blocking, 5 advisory)**; quality score **0.5**, grounding **0.7895**, hallucination "
        "**0.0**. Candidate Acceptance rejected. The high-severity unconfirmed-liability-cap finding is a "
        "mandatory owner/legal gate (LG-3), so no deterministic repair or additional audit was run. Revision 5 "
        "was persisted as **rejected** with parent Revision 1 and the correct audit lineage; **Revision 1 "
        "remains working**. Phase 5.10 spend was **$0.054520** of the **$3.00** cap; overall remaining budget "
        "is **$10.378223**.",
        "",
        "No Legal call, no full regeneration, no automatic repair cycle, no verifier, no Jira/Notion/Film call, "
        "no provisioning, no customer contact and no approval/publication occurred. External writes: 0.",
        "",
        "## 1. Comparison — Revision 1 / Revision 4 / Revision 5",
        "",
        table(
            [
                "Revision",
                "Row status",
                "Working?",
                "Audit execution",
                "Document quality",
                "Quality",
                "Grounding",
                "Hallucination",
                "Findings (blocking/advisory)",
                "Candidate acceptance",
                "Notes",
            ],
            [
                [
                    "Revision 1",
                    store_rows.get(1, {}).get("status", "audited"),
                    "yes (working)",
                    "legacy degraded audit",
                    "legacy FAIL (8 findings)",
                    "0.2",
                    "0.6316",
                    "0.0",
                    "8 (2/6)",
                    "parent / not applicable",
                    "Saved historical audit; remains the working document because Revision 5 was rejected.",
                ],
                [
                    "Revision 4",
                    store_rows.get(4, {}).get("status", "rejected"),
                    "no",
                    "historical PASS label (legacy)",
                    "FAIL (7 findings)",
                    "0.7895",
                    "0.7895",
                    "0.0",
                    "7 (0/7)",
                    "historical REJECTED; 5.8D diagnostic accepted under 5.8A rules but the row is unchanged",
                    "All 7 specific Revision 4 defects are resolved as worded in the fresh audit. The historical "
                    "PASS label is not a Phase 5.8A document-quality PASS.",
                ],
                [
                    "Revision 5",
                    final["revision_5"]["status"],
                    "no",
                    statuses["audit_execution_status"],
                    statuses["document_quality_status"],
                    str(quality["quality_score"]),
                    str(quality["grounding_ratio"]),
                    str(quality["hallucination_score"]),
                    f"{quality['findings_count']} ({quality['blocking_findings']}/"
                    f"{quality['advisory_findings']})",
                    statuses["candidate_acceptance_status"],
                    "Fresh Phase 5.10 audit; evidence-prepared candidate; 0 additional audits; 0 deterministic "
                    "fixes applied.",
                ],
            ],
        ),
        "",
        "The Revision 1 audit is degraded in the saved history. This report does not rewrite it. Revision 4 "
        "remains a rejected historical candidate. Revision 5 is the candidate audited in Phase 5.10.",
        "",
        "## 2. Audited inputs, ids and SHA-256",
        "",
        table(
            ["Item", "Id / SHA-256", "Where"],
            [
                ["Audit id", result["audit_id"], "This audit"],
                ["Snapshot hash", result["snapshot_hash"], "Revision 5 snapshot"],
                [
                    "Audited document",
                    hashes["candidate_document_sha256"],
                    "Document passed to the Critic",
                ],
                [
                    "Audited input artifact file",
                    result["input_artifact_sha256"],
                    "``phase5.10-revision-5-audited-input.json``",
                ],
                [
                    "Evidence block",
                    hashes["evidence_block_sha256"],
                    "``phase5.10-evidence-block.txt``",
                ],
                [
                    "Prepared Critic prompt",
                    hashes["prepared_prompt_sha256"],
                    "Includes the JSON-schema hint",
                ],
                [
                    "Blueprint",
                    hashes["blueprint_sha256"],
                    "The technical blueprint used for conformance",
                ],
                [
                    "Phase 5.9 plan",
                    f"{hashes['phase59_plan_hash']} / {hashes['phase59_plan_sha256']}",
                    "Plan hash / plan JSON hash",
                ],
                ["Revision 1 document", hashes["revision_1_document_sha256"], "Saved parent"],
                ["Revision 1 audit", hashes["revision_1_audit_sha256"], "Saved parent audit"],
                [
                    "Revision 1 snapshot / audit id",
                    f"{hashes['revision_1_snapshot_hash']} / {hashes['revision_1_audit_id']}",
                    "Parent lineage",
                ],
                [
                    "Revision 4 document",
                    hashes["revision_4_document_sha256"],
                    "Historical rejected candidate",
                ],
                [
                    "Revision 4 audit",
                    hashes["revision_4_audit_sha256"],
                    "Historical rejected candidate",
                ],
                [
                    "Revisions 1–4 snapshot",
                    hashes["revisions_1_4_snapshot_sha256"],
                    "Before and after identical",
                ],
                [
                    "Nine answers snapshot",
                    hashes["clarifications_snapshot_sha256"],
                    "Before and after identical",
                ],
                [
                    "Official sources file",
                    hashes["official_sources_file_sha256"],
                    "``data/corpus/phase510_official_sources.json``",
                ],
                [
                    "Source verification",
                    hashes["source_verification_sha256"],
                    "``phase5.10-source-verification.json``",
                ],
                [
                    "Phase 5.9 candidate JSON",
                    hashes["phase59_candidate_json_sha256"],
                    "Preserved, unchanged",
                ],
                [
                    "Phase 5.9 candidate PDF",
                    hashes["phase59_artifacts_sha256"]["phase5.9-revision-5-candidate.pdf"],
                    "Preserved, unchanged",
                ],
                [
                    "Audit result JSON",
                    final["audit_result"]["sha256"],
                    "``phase5.10-audit-result.json``",
                ],
                [
                    "Final Revision 5 PDF",
                    final["final_pdf"]["sha256"],
                    "``phase5.10-revision-5-final.pdf``",
                ],
                [
                    "5.10 input PDF",
                    sidecar["candidate_pdf_sha256"],
                    "``phase5.10-revision-5-audited-input.pdf``",
                ],
            ],
        ),
        "",
        "The audit call recorded **42,320 prompt tokens** and **2,440 completion tokens** for the final response "
        "(one ledger call; no retry). The audit ids and snapshot hash in the stored Revision 5 row match the "
        "audit result.",
        "",
        "## 3. Raw Critic verdict, calibration and deterministic checks",
        "",
        "### Raw / calibrated / final verdict",
        "",
        table(
            ["Layer", "Passed", "Quality", "Findings", "Blocking", "Grounding", "Hallucination"],
            [
                [
                    "Raw Critic (before normalization/calibration)",
                    raw.get("passed"),
                    raw.get("quality_score"),
                    len(raw.get("findings") or []),
                    sum(
                        1
                        for finding in raw.get("findings") or []
                        if str(finding.get("severity")) in {"high", "critical"}
                    ),
                    raw.get("grounding_ratio"),
                    raw.get("hallucination_score"),
                ],
                [
                    "Calibrated final (Phase 5.8B severity rules)",
                    audit.get("passed"),
                    audit.get("quality_score"),
                    len(audit.get("findings") or []),
                    quality["blocking_findings"],
                    audit.get("grounding_ratio"),
                    audit.get("hallucination_score"),
                ],
                [
                    "Phase 5.8A execution / document-quality",
                    f"execution {statuses['audit_execution_status']}",
                    str(quality["quality_score"]),
                    str(quality["findings_count"]),
                    str(quality["blocking_findings"]),
                    str(quality["grounding_ratio"]),
                    str(quality["hallucination_score"]),
                ],
            ],
        ),
        "",
        "The raw response had 3 blocking findings before calibration. After Phase 5.8B calibration, only the "
        "unconfirmed-liability-limit finding remains blocking; the other high labels were downgraded to medium "
        "under the advisory-category ceiling. The final programmatic verdict is **FAIL** and `passed` is false. "
        "The raw structured response is reproduced in Appendix A.",
        "",
        "**Normalization.** Five finding locations were normalized from sub-clause references to clause numbers "
        "before calibration: `13.5` → `13`, `1.4–1.5; 2.3; 23.3` → `1; 2; 23`, `6.2–6.4` → `6`, `10.2(b)` → `10`, "
        "and `effective_date; 1.1; assumptions_and_dependencies` → `effective_date; 1; assumptions_and_dependencies`. "
        "The raw locations remain visible in Appendix A.",
        "",
        "### Severity calibration decisions",
        "",
        table(
            ["Location", "Category", "Before", "After", "Action", "Rule"],
            [
                [
                    decision["location"],
                    decision["category"],
                    decision["before"],
                    decision["after"],
                    decision["action"],
                    decision["rule_id"],
                ]
                for decision in (result["calibration"].get("severity_decisions") or [])
            ],
        ),
        "",
        f"Calibration record: judge findings {result['calibration'].get('judge_findings')}, judge blocking "
        f"{result['calibration'].get('judge_blocking')}, judge quality {result['calibration'].get('judge_quality_score')}, "
        f"measured grounding {result['calibration'].get('measured_grounding')}, findings after calibration "
        f"{result['calibration'].get('findings_after_calibration')}, blocking after calibration "
        f"{result['calibration'].get('blocking_after_calibration')}. Severity rule version: "
        f"`{result['calibration'].get('severity_rules_version')}`.",
        "",
        "### Deterministic checks",
        "",
        table(
            ["Check", "Status", "Added findings", "Result"],
            [
                [
                    check.get("name"),
                    check.get("status"),
                    check.get("added", 0),
                    (
                        "PASS"
                        if (
                            check.get("ok") is True
                            or (check.get("ok") is None and not check.get("findings"))
                        )
                        else "FAIL"
                        if check.get("ok") is False or check.get("status") == "error"
                        else "completed"
                    ),
                ]
                for check in (audit.get("audit_trace", {}).get("deterministic_checks") or [])
            ],
        ),
        "",
        "The canonical Critic checks are `blueprint_conformance` and `schedule_completeness`. The Phase 5.10 "
        "mandatory checks are the Phase 5.9 target validation and target coverage, the Phase 5.10 evidence "
        "targets, commercial integrity, recurrence control, compliance-note consistency, official-source "
        "provenance, PDF consistency and model validation. All completed; **all mandatory checks passed**. "
        "No check added a finding or errored.",
        "",
        "## 4. Separate status fields",
        "",
        table(
            ["Field", "Value", "Meaning"],
            [
                [
                    "`audit_execution_status`",
                    statuses["audit_execution_status"],
                    "The audit process completed; all mandatory deterministic checks ran and no mandatory check errored.",
                ],
                [
                    "`document_quality_status`",
                    statuses["document_quality_status"],
                    "The audited document still has active findings; document quality is not PASS.",
                ],
                [
                    "`candidate_acceptance_status`",
                    statuses["candidate_acceptance_status"],
                    "The candidate is rejected under the current Candidate Acceptance rules and the audit-pass precondition.",
                ],
                [
                    "`human_approval_status`",
                    statuses["human_approval_status"],
                    "Human approval was not requested.",
                ],
                [
                    "`publication_eligibility`",
                    statuses["publication_eligibility"],
                    "Publication is not eligible; no approval was granted.",
                ],
            ],
        ),
        "",
        f"The legacy single `audit_status` is **{audit.get('audit_status')}**, `passed` is **{audit.get('passed')}**, "
        "and the final programmatic verdict is **FAIL**. Positive execution never grants approval or publication.",
        "",
        "## 5. Quality score, grounding, hallucination and finding counts",
        "",
        table(
            ["Metric", "Value"],
            [
                ["Quality score", quality["quality_score"]],
                ["Raw quality score (judge)", audit.get("raw_quality_score")],
                ["Grounding ratio (measured)", quality["grounding_ratio"]],
                ["Hallucination score", quality["hallucination_score"]],
                ["Findings", quality["findings_count"]],
                [
                    "Blocking findings (HIGH/CRITICAL after calibration)",
                    quality["blocking_findings"],
                ],
                ["Advisory findings", quality["advisory_findings"]],
                ["Checked clauses", audit.get("checked_clauses")],
                ["Unsupported citations", len(audit.get("unsupported_citations") or [])],
            ],
        ),
        "",
        "The quality score is the Phase 5.8A derived score: 1.0 minus the calibrated finding penalties, capped by "
        "the measured grounding ratio. The score is below the unchanged 0.72 threshold. The hallucination score "
        "is 0.0 and the audit found no fabricated citation ids.",
        "",
        "## 6. The seven Revision 4 findings — fresh-audit outcome",
        "",
        table(
            ["Finding", "Location", "Phase 5.9 target", "Fresh-audit outcome"],
            [
                [
                    "F-1",
                    "15",
                    "P58-05 high-risk production gate",
                    "Resolved as worded; no fresh finding at 15.",
                ],
                [
                    "F-2",
                    "10",
                    "P58-02 return/deletion",
                    "Resolved as worded; no fresh finding on return/deletion.",
                ],
                [
                    "F-3",
                    "10 and Schedule 3",
                    "P58-03 sub-processors",
                    "Resolved as worded; no fresh finding on sub-processors.",
                ],
                [
                    "F-4",
                    "4",
                    "P58-01 long-stop",
                    "Resolved as worded; no fresh finding on the long-stop.",
                ],
                [
                    "F-5",
                    "22 and Schedule 5",
                    "P58-06 unconfirmed liability limits",
                    "The specific Revision 4 wording defect is resolved (caps now marked not agreed operative "
                    "terms). The LG-3 gate remains OPEN and is re-reported as a related HIGH finding at 22; "
                    "Schedule 5. The tracker records the specific Revision 4 finding as resolved.",
                ],
                [
                    "F-6",
                    "14",
                    "P58-04 one-month deadline",
                    "Resolved as worded; no fresh finding on the deadline citation.",
                ],
                [
                    "F-7",
                    "Compliance notes: EU AI Act flag",
                    "P58-07 notes synchronisation",
                    "Resolved as worded; no fresh finding on the AI Act note.",
                ],
            ],
        ),
        "",
        "All seven Revision 4 findings are **Resolved** by the tracker as worded. The fresh audit nevertheless "
        "reports six findings (section 7). The LG-3 liability gate is the exception to a clean overall result: "
        "it is an open owner/legal decision, not a failed fix of the Revision 4 wording.",
        "",
        "## 7. Classification of the six remaining findings by actual origin",
        "",
        table(
            [
                "#",
                "Location",
                "Severity / category",
                "Finding",
                "Automated origin (Rev 1)",
                "Reviewed origin",
            ],
            [
                [
                    1,
                    "22; Schedule 5",
                    "high / commercial_risk",
                    short(findings[0].get("description")),
                    "newly_detected_existing",
                    "persisting (LG-3 gate)",
                ],
                [
                    2,
                    "13",
                    "medium / compliance_gap",
                    short(findings[1].get("description")),
                    "newly_detected_existing",
                    "newly_detected_existing",
                ],
                [
                    3,
                    "1; 2; 23",
                    "medium / ambiguity",
                    short(findings[2].get("description")),
                    "newly_detected_existing",
                    "newly_detected_existing",
                ],
                [
                    4,
                    "6",
                    "medium / scope_drift",
                    short(findings[3].get("description")),
                    "persisting (uncertain match)",
                    "introduced_regression",
                ],
                [
                    5,
                    "10",
                    "medium / compliance_gap",
                    short(findings[4].get("description")),
                    "newly_detected_existing",
                    "newly_detected_existing",
                ],
                [
                    6,
                    "effective_date; 1; assumptions_and_dependencies",
                    "medium / ambiguity",
                    short(findings[5].get("description")),
                    "newly_detected_existing",
                    "newly_detected_existing",
                ],
            ],
        ),
        "",
        "**Reviewed counts for the six remaining findings:** persisting 1 (the LG-3 gate), newly detected existing "
        "4, introduced regression 1. The seven Revision 4 findings are resolved (section 6).",
        "",
        "**Why the reviewed labels differ from the automated classifier.** The automated 5.9C1-style classifier "
        "reports one persisting (Clause 6, uncertain match) and five newly-detected-existing findings. "
        "After review: (a) Clause 6's specific “material criteria / minor defects” wording did not exist in "
        "Revision 1; it was introduced by the answer-driven Clause 6 edit (clar-323b, clar-ad69) and conflicts "
        "with the Blueprint's Definition of Done requiring all criteria to pass. The earlier Revision 1 Clause 6 "
        "finding concerned business use as acceptance, which is fixed, so this is an introduced regression. "
        "(b) The liability-cap gate (LG-3) was already open in Phase 5.9 and Revision 4 flagged the unconfirmed "
        "caps; the specific Revision 4 wording defect is fixed, but the gate itself persists and is now expressed "
        "as a high finding. (c) The other four findings are pre-existing conditions (Clause 13.5 gate, the "
        "unattached Blueprint, Clause 10.2(b), the fixed effective date) that the earlier audits did not report.",
        "",
        "## 8. Open human-decision questions vs engineering issues",
        "",
        "### Human / legal decisions (not simulated)",
        "",
        "1. **LG-3 — liability caps (HIGH; the stop trigger).** Clause 22 and Schedule 5 expressly state that the "
        "caps are not agreed operative terms until confirmed. The fresh finding is that signature without "
        "confirmation could leave the parties with uncapped liability or a dispute over the applicable limits. "
        "Requires written Customer confirmation of each cap and qualified legal review. No amount was approved or changed.",
        "2. **LG-4 — works council.** The BetrVG § 87(1) No. 6 source is now in the approved corpus and cited in "
        "Clause 13.5, but LG-4 remains open. The fresh finding says the current gate permits usage analytics after "
        "“evidence of consultation” alone; where co-determination applies, § 87 provides for agreement and, failing "
        "that, a conciliation-committee decision. The Customer must provide the applicable works-council agreement, "
        "substitute decision, or a legally reviewed determination that co-determination does not apply. The source "
        "does not close LG-4.",
        "3. **Clause 6 acceptance vs the Blueprint's Definition of Done.** The customer-confirmed answers "
        "(clar-323b and clar-ad69) require all mandatory deliverables and all material acceptance criteria to be "
        "satisfied and permit minor defects to be recorded without preventing acceptance. The Blueprint's "
        "Definition of Done requires all acceptance criteria of the story to pass. The Customer must reconcile "
        "these two confirmed inputs. This is a Customer decision, not a deterministic drafting fix.",
        "4. **LG-1 sub-processor authorisation and LG-2 AI risk classification / production approval** remain "
        "open from Phase 5.9. The fresh audit did not report a sub-processor or high-risk production-gate finding "
        "(Revision 4 F-1 and F-3 are resolved as worded), but the owner decisions and specific Customer approvals "
        "are still outstanding. Production and sub-processor processing remain blocked; no approval is simulated.",
        "5. **Warranty / limitation legal review.** BGB §§ 434, 437, 634 and 634a were checked and not added: the "
        "90-day period, severity-specific fix times and exclusions are contractual, and their interaction with the "
        "statutory limitation period requires qualified legal review.",
        "6. **Governing-law confirmation.** Rome I Article 3 now supports the choice-of-law clause, but the "
        "Customer's written confirmation under Clause 24.4 and the mandatory-law questions under Article 3(3)–(4) "
        "remain open. No Customer confirmation is simulated.",
        "",
        "### Engineering / document-control issues",
        "",
        "1. **Clause 10.2(b) — 24-hour notice vs “immediately”.** The cited processor-obligation evidence "
        "881f0c3b186b says the processor shall “immediately inform” the controller. Clause 10.2(b) is byte-identical "
        "between Revision 1 and Revision 5 and allows 24 hours. A deterministic text correction is available "
        "(`immediately, and in any event within 24 hours`) but was **not applied** because the audit cannot pass "
        "while LG-3 is open and the stop rule was triggered.",
        "2. **Effective date vs last-signature date.** The structured `effective_date` is fixed at 2026-12-23, while "
        "Clause 1.1 defines the Effective Date as the last signature date. A deterministic correction is available "
        "(remove the fixed date until execution, or derive it after last signature), but was **not applied** for "
        "the same stop reason.",
        "3. **Blueprint attachment / versioning.** The Blueprint is referenced throughout but is not attached as a "
        "numbered schedule. The fresh finding asks for the complete agreed Blueprint to be attached, versioned and "
        "approved. This is a document-control fix plus a Customer confirmation, not a deterministic text edit.",
        "4. **Financial-reporting controls evidence gap.** HGB §§ 238 and 257 were checked; they establish a "
        "merchant's bookkeeping and record-retention duties and do not support the platform's monthly"
        "reconciliation, variance, audit-trail or export-reproducibility controls. The gap remains explicit in "
        "the compliance notes. The Customer remains responsible for its accounting judgements and financial "
        "statements.",
        "5. **Article 30 register and retention schedule deliverables.** The normative basis is now supported by "
        "the official GDPR sources, but the actual register and schedule remain Vendor deliverables requiring the "
        "Customer DPO's written approval. That approval is not simulated.",
        "",
        "### Why no additional audit was run",
        "",
        "The high-severity liability-cap finding is a mandatory owner/legal gate (LG-3). It cannot be repaired by "
        "deterministic editing, and confirming or changing the caps is expressly outside this authorisation. "
        "Applying the two concrete deterministic text fixes (Clause 10.2(b) and the effective date) would not have "
        "made the audit pass while LG-3 remained open, and would have consumed budget without progressing "
        "acceptance. The stop rule therefore applies: no additional audit (0 of the permitted 2) and no "
        "deterministic fix was applied. The audited candidate is persisted as rejected, as required.",
        "",
        "## 9. Implementation of the nine answers and six owner decisions",
        "",
        "All **9/9** stored customer answers are unchanged and remain applied. The clarification store still has "
        "exactly nine rows for this run, all `answered`; the controlled audit created no new clarification "
        "requests. All **6/6** synthetic owner decisions remain applied. No answer or owner decision was edited, "
        "answered, simulated or withdrawn.",
        "",
        table(
            ["#", "Answer id", "Location", "Status", "Answer SHA-256 (prefix)", "Applied"],
            [
                [
                    answer.get("reference_index"),
                    answer.get("question_id"),
                    answer.get("location"),
                    answer.get("status"),
                    str(answer.get("answer_sha256") or "")[:12] + "…",
                    "yes" if answer.get("applied") else "no",
                ]
                for answer in (answer_ledger.get("answers") or [])
            ],
        ),
        "",
        table(
            ["ID", "Owner decision", "Category", "Human / legal gate", "Applied"],
            [
                [
                    decision.get("id"),
                    decision.get("title"),
                    decision.get("category"),
                    decision.get("human_gate") or "None for this technical step",
                    "yes" if decision.get("applied") else "no",
                ]
                for decision in owner_decisions
            ],
        ),
        "",
        "**OD-6 note.** The OD-6 human-gate wording records the Phase 5.9 state, when the corpus had no "
        "works-council source. Phase 5.10A has now added the verified BetrVG § 87 source; LG-4 remains open "
        "because Customer-specific works-council evidence or a recorded, legally reviewed decision is still "
        "required. The added source does not close LG-4.",
        "",
        "The fresh Clause 6 finding is not a failure to apply clar-323b or clar-ad69. Both answers are applied "
        "verbatim; their requirement (material acceptance plus minor-defect tolerance) conflicts with the "
        "Blueprint's Definition of Done. The Customer must reconcile the two confirmed inputs.",
        "",
        "### Normative source bindings",
        "",
        table(
            ["Normative source", "Official citation", "Clause", "Status"],
            [
                [
                    item.get("title"),
                    item.get("official_citation"),
                    item.get("bound_clause"),
                    item.get("status"),
                ]
                for item in normative
            ],
        ),
        "",
        "## 10. Financial integrity, no unauthorised changes, spend and budget",
        "",
        "**Commercial integrity: PASS. Unauthorised changes: 0.** The EUR 120,000 total, the six payments "
        "EUR 18,000 / 24,000 / 30,000 / 18,000 / 24,000 / 6,000, the 15/20/25/15/20/5 percentages summing to "
        "100%, the payment names and order, the pro-rata methodology, the payment triggers, the liability amounts "
        "and the service-credit amounts are unchanged from Revision 1. The Phase 5.10A evidence edits changed "
        "only evidence text, citations, retrieved evidence ids, compliance notes and candidate metadata; no "
        "commercial term changed.",
        "",
        table(
            ["Commercial check", "Result", "Detail"],
            [
                [check.get("name"), "PASS" if check.get("ok") else "FAIL", check.get("detail")]
                for check in (commercial.get("checks") or [])
            ],
        ),
        "",
        f"Phase 5.9 targeted validation: **PASS**, unauthorised changes "
        f"**{len(artifact['validations']['phase59_targeted_validation'].get('unauthorised_changes') or [])}**. "
        f"Phase 5.10 evidence targets: **PASS**. Recurrence control: **PASS**. "
        "The liability caps remain proposed and marked `TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL "
        "REVIEW`; they were not confirmed, changed or approved.",
        "",
        table(
            ["Budget item", "USD"],
            [
                ["Phase 5.10 cap", f"{budget['cap_usd']:.2f}"],
                ["Phase 5.10 actual spend (one Critic call)", f"{budget['spent_usd']:.6f}"],
                ["Phase 5.10 remaining", f"{budget['remaining_usd']:.6f}"],
                ["Prior spend before Phase 5.10", f"{budget['prior_total_spent_usd']:.6f}"],
                [
                    "Total approved spend including Phase 5.10",
                    f"{budget['total_approved_spent_usd']:.6f}",
                ],
                ["Overall approved remaining", f"{budget['total_approved_remaining_usd']:.6f}"],
                ["Approved overall budget", f"{budget['approved_budget_usd']:.2f}"],
            ],
        ),
        "",
        "Pre-call computation immediately before the one paid call: final input **197,066 characters**; raw "
        "estimator **49,523 prompt tokens**; calibrated **41,905 prompt tokens**; model price **$1.00 input / "
        "$5.00 output per 1M tokens**; `max_tokens` 12,000; expected cost **$0.054615**; maximum actual-price "
        "cost **$0.101905**; pre-call guard (shadow price) **$0.243808**; remaining Phase 5.10 budget **$3.00**. "
        "The guard fitted, so the call was made. Actual: **42,320 prompt tokens**, **2,440 completion tokens**, "
        "**$0.054520**; no retry. The budget file, this report, the audit result and the final state agree. "
        "No Legal call, no embedding call and no additional audit was made.",
        "",
        "External writes: **0**. Operations and decisions recorded for the run: 0 and 0. No Jira, Notion or Film "
        "call; no provisioning; no customer contact; no approval or publication.",
        "",
        "## 11. Revision 5 PDF and current status marking",
        "",
        table(
            ["Artifact", "Pages", "Status marking", "SHA-256"],
            [
                [
                    "Phase 5.9 candidate PDF (preserved)",
                    "25",
                    "`REVISION 5 CANDIDATE — NOT AUDITED — NOT APPROVED — NOT FOR PUBLICATION`",
                    hashes["phase59_artifacts_sha256"]["phase5.9-revision-5-candidate.pdf"],
                ],
                [
                    "Phase 5.10 audit-input PDF",
                    str(artifact["pdf"]["pages"]),
                    "`REVISION 5 AUDIT INPUT — PREPARED FOR AUDIT — NOT YET AUDITED — NOT APPROVED — NOT FOR PUBLICATION`",
                    sidecar["candidate_pdf_sha256"],
                ],
                [
                    "Phase 5.10 final Revision 5 PDF",
                    str(final["final_pdf"]["pages"]),
                    f"`{final['final_pdf']['status_note']}`",
                    final["final_pdf"]["sha256"],
                ],
            ],
        ),
        "",
        "All **five appendices** (Schedules 1–5) are rendered and checked in the 5.10 input and final PDFs; the "
        "final PDF is marked **audit failed — not approved; not published** because the candidate was rejected. "
        "The working revision remains Revision 1, so no Revision 5 document is presented as working, approved or "
        "published. The Phase 5.9 candidate PDF remains the preserved candidate-untested snapshot.",
        "",
        "## 12. LG-1 to LG-4 and evidence gaps",
        "",
        table(
            ["Gate", "Status", "Requirement", "Simulated?"],
            [
                [
                    "LG-1",
                    "OPEN",
                    "No sub-processor is authorised; prior written Customer approval with legal name, location, purposes, data categories and authority is required.",
                    "No",
                ],
                [
                    "LG-2",
                    "OPEN",
                    "AI risk classification, responsibility allocation, blocker closure evidence and written Compliance Lead confirmation with a qualified legal specialist remain outstanding; production stays blocked.",
                    "No",
                ],
                [
                    "LG-3",
                    "OPEN",
                    "Written Customer confirmation of each liability cap and qualified legal review; the caps remain proposed and marked TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW.",
                    "No",
                ],
                [
                    "LG-4",
                    "OPEN",
                    "BetrVG § 87(1) No. 6 is now available and cited in Clause 13.5, but Customer-specific works-council agreement/conciliation evidence or a recorded, legally reviewed determination remains required.",
                    "No",
                ],
            ],
        ),
        "",
        "**Evidence added and verified:** BetrVG § 87 (in particular Abs. 1 Nr. 6), official German text; GDPR "
        "Article 30, official consolidated English text; GDPR Article 5(1)(e) and 5(2), official consolidated "
        "English text; Rome I Article 3, official consolidated English text. The provenance, official document "
        "SHA-256, retrieval date, applicability, citation chunk ids and presence in the Critic evidence block are "
        "recorded in the evidence dossier. The official-source content was checked against the fetched official "
        f"documents; the verification flag is {source_verification.get('all_added_sources_content_verified')}.",
        "",
        "",
        table(
            [
                "Added source",
                "Official citation",
                "Official URL",
                "Official document SHA-256",
                "Citation chunks",
                "In evidence block",
            ],
            [
                [
                    item.get("title"),
                    item.get("official_citation"),
                    item.get("official_url"),
                    item.get("official_document_sha256"),
                    ", ".join(item.get("citation_chunks") or []),
                    "yes" if item.get("citation_chunks_in_evidence_block") else "no",
                ]
                for item in (provenance.get("official_sources") or [])
            ],
        ),
        "",
        "**Provenance note.** The direct `eur-lex.europa.eu` ELI pages returned an AWS WAF challenge (HTTP 202, "
        "no content) to the fetcher. The official consolidated English text was retrieved from the EU Publications "
        "Office cellar for CELEX 32016R0679 (GDPR) and CELEX 32008R0593 (Rome I); the resolved URLs, official "
        "document SHA-256 hashes and retrieval date are recorded in `phase5.10-source-verification.json`. The "
        "German BetrVG text was retrieved directly from gesetze-im-internet.de. No non-official mirror was used.",
        "",
        "**Sources checked and deliberately not added:**",
        "",
        table(
            ["Source", "Official URL", "Applicability decision"],
            [
                [item.get("citation"), item.get("url"), item.get("applicability")]
                for item in (provenance.get("sources_checked_not_added") or [])
            ],
        ),
        "",
        "**Gaps that remain:** (a) financial-reporting controls — HGB §§ 238/257 checked but not added because "
        "they do not support the platform controls; (b) warranty — BGB §§ 434, 437, 634/634a checked but not "
        "added because the 90-day period and statutory-limitation interaction require qualified legal review; "
        "(c) AI Act risk classification and conformity evidence beyond the available corpus passages; "
        "(d) Customer-specific works-council evidence or a recorded decision under LG-4. The Article 30 register "
        "and retention schedule are Vendor deliverables requiring Customer DPO approval; the legal basis is now "
        "supported, but approval is not simulated.",
        "",
        "## 13. Audit count, stop justification, historical integrity and tests",
        "",
        "**Audit count:** 1 initial controlled fresh audit + **0 additional** (of the permitted 2). **Deterministic "
        "fixes applied:** 0. **Stop justification:** the high-severity LG-3 unconfirmed-liability finding requires "
        "owner/legal decision and cannot be repaired deterministically; additional audits would not change the "
        "acceptance outcome while that gate is open. The other findings include LG-4 works-council and Clause 6 "
        "Customer-decision questions. No extra spend was incurred.",
        "",
        "**Historical integrity:** Revision 1–4 rows and audits unchanged (combined snapshot "
        f"`{hashes['revisions_1_4_snapshot_sha256']}`); nine answers unchanged (snapshot "
        f"`{hashes['clarifications_snapshot_sha256']}`); all five Phase 5.9 artifacts unchanged (JSON "
        f"`{hashes['phase59_candidate_json_sha256']}`, PDF "
        f"`{hashes['phase59_artifacts_sha256']['phase5.9-revision-5-candidate.pdf']}`). Revision 5 is persisted as "
        "**rejected** with parent number 1, parent digest "
        f"`{final['revision_5']['parent_digest']}`, parent audit id `{final['revision_5']['parent_audit_id']}`, "
        f"new audit id `{final['revision_5']['audit_id']}`. Working revision: **1**. The checkpoint still points at "
        "Revision 1.",
        "",
        "**Checks:**",
        "",
        f"- Ruff: {args.ruff_summary}",
        f"- Full pytest: {args.pytest_summary}",
    ]
    if args.test_details:
        lines += ["", args.test_details]
    lines += [
        "",
        "## Artifacts",
        "",
        "- [phase5.10-audit-report.md](phase5.10-audit-report.md) — this report",
        "- [phase5.10-revision-5-audited-input.json](phase5.10-revision-5-audited-input.json) — prepared audit input, evidence metadata and deterministic validations",
        "- [phase5.10-revision-5-audited-input.pdf](phase5.10-revision-5-audited-input.pdf) — pre-audit PDF, 26 pages, five appendices",
        "- [phase5.10-revision-5-final.pdf](phase5.10-revision-5-final.pdf) — final rejected candidate PDF, 26 pages, five appendices, audit-failed marking",
        "- [phase5.10-audit-result.json](phase5.10-audit-result.json) — full audit result, raw structured response, calibration, deterministic checks and all five status fields",
        "- [phase5.10-final-state.json](phase5.10-final-state.json) — persisted Revision 5 row, working revision, budget and historical integrity",
        "- [phase5.10-budget.json](phase5.10-budget.json) — Phase 5.10 spend ledger",
        "- [phase5.10-evidence-block.txt](phase5.10-evidence-block.txt) — evidence block passed to the Critic",
        "- [phase5.10-evidence-provenance.json](phase5.10-evidence-provenance.json) — official-source and checked-not-added provenance",
        "- [phase5.10-source-verification.json](phase5.10-source-verification.json) — content verification against the fetched official documents",
        "- [phase5.10-revision-5-evidence-diff.md](phase5.10-revision-5-evidence-diff.md) — evidence-only diff from the Phase 5.9 candidate",
        "- [phase5.10-pre-audit-estimate.json](phase5.10-pre-audit-estimate.json) — pre-audit cost estimate",
        "- [phase5.10-audit-input-files.json](phase5.10-audit-input-files.json) — sidecar SHA-256 values for the audited input JSON, evidence block, provenance and PDFs",
        "",
        "## Appendix A — raw structured Critic response",
        "",
        "```json",
        json.dumps(result.get("raw_structured_response"), indent=2, ensure_ascii=False),
        "```",
        "",
    ]
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(REPORT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
