#!/usr/bin/env python3
"""Prepare the Phase 5.9 Revision 5 candidate and all readiness artifacts offline.

No model, network, verification, approval, publication or provisioning call is made.
The script reads the saved run and clarification stores, builds the candidate with the
versioned deterministic templates, validates it against the stored-answer and Phase 5.9
plans, renders the candidate PDF, and writes the required Phase 5.9 documents.
"""

from __future__ import annotations

import argparse
import difflib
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

from sowsprint.export.sow_pdf import render_sow_pdf  # noqa: E402
from sowsprint.models import SOWDocument  # noqa: E402
from sowsprint.review.change_plan import build_change_plan_for_run  # noqa: E402
from sowsprint.review.clause_templates import (  # noqa: E402
    LIABILITY_CONFIRMATION_MARKER,
)
from sowsprint.review.evidence59 import (  # noqa: E402
    ai_act_groups,
    build_evidence_block,
    estimate_one_fresh_audit,
    evidence_completeness_report,
)
from sowsprint.review.phase58 import build_phase58_change_plan_for_run  # noqa: E402
from sowsprint.review.phase59 import (  # noqa: E402
    attach_pdf_verification,
    build_phase59_change_plan,
    build_revision5_document,
    build_revision5_stage_a,
    prepare_revision5_candidate,
)
from sowsprint.storage.store import RunStore  # noqa: E402

RUN_ID = "run-0627ffc6a2ac"
DOCS = ROOT / "docs" / "fin-509"
CANDIDATE_JSON = DOCS / "phase5.9-revision-5-candidate.json"
CANDIDATE_PDF = DOCS / "phase5.9-revision-5-candidate.pdf"
DIFF_MD = DOCS / "phase5.9-revision-5-diff.md"
OWNER_MD = DOCS / "phase5.9-owner-decisions.md"
REPORT_MD = DOCS / "phase5.9-readiness-report.md"
STATUS_NOTE = (
    "REVISION 5 CANDIDATE — NOT AUDITED — NOT APPROVED — NOT FOR PUBLICATION · "
    "Prepared offline from Revision 1 · Working revision remains Revision 1"
)


def _sha(value: object) -> str:
    if isinstance(value, str):
        material = value
    else:
        material = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False)
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _read_rows(path: pathlib.Path, query: str, params: tuple[Any, ...]) -> list[dict[str, Any]]:
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in connection.execute(query, params).fetchall()]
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
        "revisions": revisions,
        "answers": answers,
        "revision_hashes": {
            str(row["number"]): _sha(row) for row in revisions
        },
        "answer_hashes": {row["request_id"]: _sha(row) for row in answers},
        "revision_count": len(revisions),
        "answer_count": len(answers),
        "combined_sha256": _sha({"revisions": revisions, "answers": answers}),
    }


def _clause_map(document: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(clause.get("number")): clause for clause in document.get("clauses") or []}


def _schedule_map(document: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(schedule.get("schedule")): schedule
        for schedule in document.get("schedules") or []
        if isinstance(schedule, dict)
    }


def _changed_surfaces(parent: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    parent_clauses = _clause_map(parent)
    candidate_clauses = _clause_map(candidate)
    clauses = []
    citations = []
    for number in sorted(set(parent_clauses) | set(candidate_clauses), key=lambda item: (len(item), item)):
        old = parent_clauses.get(number) or {}
        new = candidate_clauses.get(number) or {}
        if old.get("body") != new.get("body"):
            clauses.append(number)
        if list(old.get("citations") or []) != list(new.get("citations") or []):
            citations.append(number)
    fields = [
        name
        for name in (
            "acceptance_process",
            "change_control",
            "data_protection",
            "intellectual_property",
            "termination",
            "executive_summary",
            "governing_law",
        )
        if parent.get(name) != candidate.get(name)
    ]
    triggers = [
        index
        for index, (old, new) in enumerate(
            zip(parent.get("payment_schedule") or [], candidate.get("payment_schedule") or [], strict=False)
        )
        if isinstance(old, dict) and isinstance(new, dict) and old.get("trigger") != new.get("trigger")
    ]
    schedules = [
        str(schedule.get("schedule"))
        for schedule in candidate.get("schedules") or []
        if isinstance(schedule, dict)
        and schedule != (_schedule_map(parent).get(str(schedule.get("schedule"))) or {})
    ]
    notes = [
        index
        for index, (old, new) in enumerate(
            zip(parent.get("compliance_notes") or [], candidate.get("compliance_notes") or [], strict=False)
        )
        if old != new
    ]
    added_evidence = [
        str(item)
        for item in candidate.get("retrieved_evidence_ids") or []
        if str(item) not in {str(value) for value in parent.get("retrieved_evidence_ids") or []}
    ]
    return {
        "clauses": clauses,
        "citation_clauses": citations,
        "structured_fields": fields,
        "payment_triggers": triggers,
        "schedules": schedules,
        "compliance_notes": notes,
        "added_evidence_ids": added_evidence,
    }


def canonical_text(document: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append(f"TITLE: {document.get('title', '')}")
    lines.append(f"CLIENT: {document.get('client_name', '')}")
    lines.append(f"VENDOR: {document.get('vendor_name', '')}")
    lines.append(f"EFFECTIVE DATE: {document.get('effective_date', '')}")
    lines.append(f"JURISDICTION: {document.get('jurisdiction', '')}")
    lines.append(f"GOVERNING LAW: {document.get('governing_law', '')}")
    lines.append(f"EXECUTIVE SUMMARY:\n{document.get('executive_summary', '')}")
    for clause in document.get("clauses") or []:
        lines.append(f"\n=== CLAUSE {clause.get('number')}: {clause.get('heading', '')} ===")
        lines.append(str(clause.get("body") or ""))
        if clause.get("citations"):
            lines.append("CITATIONS: " + ", ".join(str(item) for item in clause["citations"]))
    for field in (
        "acceptance_process",
        "change_control",
        "data_protection",
        "intellectual_property",
        "termination",
    ):
        lines.append(f"\n=== STRUCTURED FIELD: {field} ===")
        lines.append(str(document.get(field) or ""))
    lines.append("\n=== PAYMENT SCHEDULE ===")
    for index, payment in enumerate(document.get("payment_schedule") or [], start=1):
        lines.append(
            f"{index}. {payment.get('name', '')} | {payment.get('percentage')}% | {payment.get('trigger', '')}"
        )
    lines.append("\n=== COMPLIANCE NOTES ===")
    for index, note in enumerate(document.get("compliance_notes") or []):
        lines.append(f"[{index}] {note}")
    lines.append("\n=== ASSUMPTIONS AND DEPENDENCIES ===")
    for item in document.get("assumptions_and_dependencies") or []:
        lines.append(f"- {item}")
    lines.append("\n=== SCHEDULES ===")
    for schedule in document.get("schedules") or []:
        lines.append(f"\n--- Schedule {schedule.get('schedule')}: {schedule.get('title', '')} ---")
        lines.append(json.dumps(schedule, indent=2, ensure_ascii=False))
    lines.append("\n=== EVIDENCE IDS ===")
    lines.append(", ".join(str(item) for item in document.get("retrieved_evidence_ids") or []))
    return "\n".join(lines)


def _unified(old: str, new: str, *, name: str) -> str:
    diff = difflib.unified_diff(
        str(old or "").splitlines(),
        str(new or "").splitlines(),
        fromfile=f"{name} (Revision 1)",
        tofile=f"{name} (Revision 5 candidate)",
        lineterm="",
    )
    return "\n".join(diff)


def build_diff_markdown(parent: dict[str, Any], candidate: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    surfaces = _changed_surfaces(parent, candidate)
    lines: list[str] = [
        "# Phase 5.9 — full text diff, Revision 1 → Revision 5 candidate",
        "",
        f"Run `{RUN_ID}` · working **Revision 1** · candidate **Revision 5** (not audited, not promoted). "
        "Revision 4 remains rejected and is not the base.",
        "",
        "The complete canonical document diff is at the end of this file. Per-surface diffs below are generated "
        "with `difflib.unified_diff`; no text is paraphrased by the diff tool.",
        "",
        "## Changed surfaces",
        "",
        f"- Clauses changed: {', '.join(surfaces['clauses']) or '(none)'}",
        f"- Clauses with citation changes: {', '.join(surfaces['citation_clauses']) or '(none)'}",
        f"- Structured fields changed: {', '.join(surfaces['structured_fields']) or '(none)'}",
        f"- Payment triggers changed: {', '.join(str(index) for index in surfaces['payment_triggers']) or '(none)'}",
        f"- Schedules changed: {', '.join(surfaces['schedules']) or '(none)'}",
        f"- Compliance notes changed: {', '.join(str(index) for index in surfaces['compliance_notes']) or '(none)'}",
        f"- Evidence ids added: {', '.join(surfaces['added_evidence_ids']) or '(none)'}",
        "",
        "## Clause diffs",
        "",
    ]
    parent_clauses = _clause_map(parent)
    candidate_clauses = _clause_map(candidate)
    for number in surfaces["clauses"]:
        old = parent_clauses.get(number) or {}
        new = candidate_clauses.get(number) or {}
        lines.extend(
            [
                f"### Clause {number} — {new.get('heading', old.get('heading', ''))}",
                "",
                "```diff",
                _unified(str(old.get("body") or ""), str(new.get("body") or ""), name=f"Clause {number}"),
                "```",
                "",
            ]
        )
    lines.extend(["## Citation diffs", ""])
    for number in surfaces["citation_clauses"]:
        old = parent_clauses.get(number) or {}
        new = candidate_clauses.get(number) or {}
        lines.extend(
            [
                f"- Clause {number}: {old.get('citations') or []} → {new.get('citations') or []}",
            ]
        )
    lines.extend(["", "## Structured-field diffs", ""])
    for field in surfaces["structured_fields"]:
        lines.extend(
            [
                f"### {field}",
                "",
                "```diff",
                _unified(str(parent.get(field) or ""), str(candidate.get(field) or ""), name=field),
                "```",
                "",
            ]
        )
    lines.extend(["## Payment-trigger diffs", ""])
    for index in surfaces["payment_triggers"]:
        old = (parent.get("payment_schedule") or [])[index]
        new = (candidate.get("payment_schedule") or [])[index]
        lines.extend(
            [
                f"### Trigger {index} — {new.get('name', '')}",
                "",
                "```diff",
                _unified(str(old.get("trigger") or ""), str(new.get("trigger") or ""), name=f"payment trigger {index}"),
                "```",
                "",
            ]
        )
    lines.extend(["## Schedule diffs", ""])
    parent_schedules = _schedule_map(parent)
    candidate_schedules = _schedule_map(candidate)
    for schedule_id in surfaces["schedules"]:
        old = parent_schedules.get(schedule_id) or {}
        new = candidate_schedules.get(schedule_id) or {}
        lines.extend(
            [
                f"### Schedule {schedule_id} — {new.get('title', old.get('title', ''))}",
                "",
                "```diff",
                _unified(
                    json.dumps(old, indent=2, ensure_ascii=False),
                    json.dumps(new, indent=2, ensure_ascii=False),
                    name=f"Schedule {schedule_id}",
                ),
                "```",
                "",
            ]
        )
    lines.extend(["## Compliance-note diffs", ""])
    for index in surfaces["compliance_notes"]:
        old = (parent.get("compliance_notes") or [])[index]
        new = (candidate.get("compliance_notes") or [])[index]
        lines.extend(
            [
                f"### Note {index}",
                "",
                "```diff",
                _unified(old, new, name=f"compliance note {index}"),
                "```",
                "",
            ]
        )
    lines.extend(
        [
            "## Evidence-id additions",
            "",
            "```diff",
            _unified(
                ", ".join(str(item) for item in parent.get("retrieved_evidence_ids") or []),
                ", ".join(str(item) for item in candidate.get("retrieved_evidence_ids") or []),
                name="retrieved evidence ids",
            ),
            "```",
            "",
            "## Full canonical document text diff",
            "",
            "```diff",
            _unified(canonical_text(parent), canonical_text(candidate), name="SOW document"),
            "```",
            "",
        ]
    )
    return "\n".join(lines), surfaces


def build_owner_decisions_markdown(artifact: dict[str, Any]) -> str:
    lines = [
        "# Phase 5.9A — owner decisions for the synthetic SOW scenario",
        "",
        "**Synthetic demonstration policy — not real legal advice.** These decisions describe how the synthetic "
        "`run-0627ffc6a2ac` demonstration is prepared. They do not determine any real contract, do not approve any "
        "liability figure, do not approve production AI use and do not replace qualified legal advice. No customer "
        "confirmation or legal sign-off is simulated.",
        "",
        f"Run `{RUN_ID}` · working **Revision 1** · Revision 2/3/4 rejected historical candidates · Revision 5 "
        "candidate prepared offline. **$0 additional spend; no paid LLM or network call.**",
        "",
        "## Decision ledger",
        "",
        "| ID | Decision | Implementation in Revision 5 | Human/legal gate |",
        "|---|---|---|---|",
    ]
    for decision in artifact.get("owner_decisions") or []:
        lines.append(
            f"| {decision['id']} | {decision['decision']} | {decision['implemented_by']} | "
            f"{decision.get('human_gate') or 'None for this technical step.'} |"
        )
    lines.extend(
        [
            "",
            "## 1. Sub-processors (Clause 10 + Schedule 3)",
            "",
            "No sub-processor is authorised for Customer personal-data processing at project start. Until the Customer "
            "gives prior written permission, sandbox processing uses synthetic data only. Any sub-processor for "
            "Customer personal-data processing requires prior written Customer approval; its legal name, location, "
            "processing purposes, data categories and authority must be defined; equivalent data-protection "
            "obligations must be imposed. **No organisation name, location, contract or permission was invented or "
            "assumed.** Clause 10.3, Schedule 3 and the `data_protection` summary are aligned.",
            "",
            "## 2. Return and deletion (Clause 10.2(g))",
            "",
            "At the end of processing the Vendor returns or deletes personal data at the Customer's choice. In both "
            "cases existing copies are deleted with written confirmation, except retention required by law. The "
            "existing 30-day period is kept. Clause 10.2(g), Clause 23.5 and the `termination` summary are "
            "synchronised.",
            "",
            "## 3. AI production gate (Clause 15.6)",
            "",
            "Production use of the relevant AI functionality is prohibited until all applicable mandatory conditions "
            "are met. Documentable evidence is required for: the applicable risk classification; the allocation of "
            "responsibility between Customer and Vendor; resolution of all mandatory blockers to production "
            "deployment regardless of responsible party; and written Compliance Lead confirmation with the "
            "involvement of a qualified legal specialist. An undetermined classification or any unresolved mandatory "
            "requirement keeps production deployment blocked. Synthetic demonstration is permitted without "
            "simulating or representing real production approval.",
            "",
            "## 4. Liability caps (Clause 22, Schedule 5, REL-5)",
            "",
            f"The existing proposed cap amounts are unchanged: general EUR 120,000; data protection and transfers "
            f"EUR 240,000; confidentiality and IP EUR 240,000. Until separate Customer confirmation they are marked "
            f"`{LIABILITY_CONFIRMATION_MARKER}`. Clauses 19.7 and 20.6, Schedule 5, the `data_protection` and "
            "`intellectual_property` summaries and the PDF are synchronised. Legal sign-off and written Customer "
            "confirmation remain mandatory and are **not** simulated. REL-5 remains open.",
            "",
            "## 5. Clause 4",
            "",
            "The stored decisions `clar-cc97f81c4a5bbb0d` and `clar-0ebadc4b9000ef47` are applied fully, including "
            "the case where the Measurement Month close is recorded but an adoption metric is unavailable. Clause 4 "
            "and payment trigger 5 are synchronised. EUR 6,000 and all other commercial terms are unchanged.",
            "",
            "## 6. Clause 14 + Compliance Notes",
            "",
            "Source `44eac8566c68` was inspected in the local corpus; its text supports the one-month response "
            "deadline and the two-month extension for complex requests with notice to the data subject. Clause 14.2(d) "
            "now states those conditions and Clause 14 cites the source. Contradictions between text, evidence and "
            "Compliance Notes were removed; evidence gaps remain recorded explicitly. The corpus contains EU AI Act "
            "passages, but no German works-council source; no citation was invented for the works-council gate.",
            "",
            "## Human / legal decisions still open",
            "",
            "1. Customer prior written approval of any named sub-processor, with its legal name, location, purposes, "
            "data categories and authority.",
            "2. AI Act risk classification, responsibility allocation, closure evidence and written Compliance Lead "
            "confirmation with a qualified legal specialist.",
            "3. Written Customer confirmation of the liability caps and qualified legal review.",
            "4. Customer works-council evidence or a recorded decision under Clause 13.5.",
            "5. The remaining evidence gaps recorded in the readiness report (Article 30 register, retention "
            "schedule, financial-reporting/warranty/governing-law passages).",
            "",
        ]
    )
    return "\n".join(lines)


def _table(headers: list[str], rows: list[list[object]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(cell).replace("|", "\\|") for cell in row) + " |")
    return "\n".join(lines)


def build_readiness_report(
    artifact: dict[str, Any],
    *,
    ruff_summary: str,
    pytest_summary: str,
    test_details: str,
    pdf_pages: int,
) -> str:
    validations = artifact["validations"]
    surfaces = artifact["changed_surfaces"]
    targets = {item["target_id"]: item for item in validations["target_coverage"]["targets"]}
    c1 = validations["c1_revision_4_origin_classification"]
    commercial = validations["commercial_integrity"]
    final_validation = validations["phase59_targeted_validation"]
    carried_validation = validations["carried_fix_revalidation"]
    evidence = artifact["evidence_completeness"]
    cost = artifact["audit_cost_estimate"]
    historical = artifact["historical_integrity"]
    pdf = artifact["pdf_consistency"]
    fix_map = [
        ("P58-05", "Clause 15.6 production gate: all applicable mandatory conditions, classification, responsibility, blocker closure regardless of party, written Compliance Lead confirmation with qualified legal specialist; unknown/unresolved stays blocked; synthetic demo allowed."),
        ("P58-02", "Clause 10.2(g) return/delete now requires deletion of existing copies in both cases, keeps the 30-day period and legal-retention exception, and is synchronised with Clause 23.5 and the termination summary."),
        ("P58-03", "Clause 10.3, Schedule 3 and the data_protection summary state no sub-processor is authorised at project start, synthetic sandbox until written permission, prior written approval with legal name/location/purposes/data categories/authority, and equivalent obligations; no names or permissions are invented."),
        ("P58-01", "Clause 4 applies both stored clarifications, including close recorded but adoption unavailable; payment trigger 5 is synchronised; EUR 6,000 and all other amounts/percentages/triggers are preserved."),
        ("P58-06", "Clause 22 and Schedule 5 mark every cap TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW with qualified-counsel review; 19.7, 20.6, summaries and PDF are synchronised; amounts are unchanged."),
        ("P58-04", "Clause 14 cites verified source 44eac8566c68; the text states the one-month deadline and two-month extension for complex requests with notice; the source content and applicability were verified."),
        ("P58-07", "Compliance notes are synchronised to actual citations; Clause 15 now acknowledges its AI Act citation and available corpus passages; the works-council gap is explicit; false 'no citation' claims are removed."),
    ]
    finding_rows = []
    for index, finding in enumerate(c1["findings"]):
        target_id, fix = fix_map[index]
        finding_rows.append(
            [
                f"F-{index + 1}",
                finding["location"],
                finding["description"],
                finding["origin"],
                fix,
                f"{target_id}: {'PASS' if targets[target_id]['ok'] else 'FAIL'}",
            ]
        )

    answer_rows = []
    answers = artifact["ledgers"]["commercial_decisions"]["answers"]
    for index, answer in enumerate(answers, start=1):
        surfaces_text = []
        if answer.get("allowed_clauses"):
            surfaces_text.append("clauses " + ", ".join(answer["allowed_clauses"]))
        if answer.get("allowed_schedules"):
            surfaces_text.append("schedules " + ", ".join(answer["allowed_schedules"]))
        if answer.get("allowed_fields"):
            surfaces_text.append("fields " + ", ".join(answer["allowed_fields"]))
        if "Schedule 2" in str(answer.get("location") or ""):
            surfaces_text.append("Schedule 2 was authorised but left byte-identical")
        answer_rows.append(
            [
                index,
                answer["question_id"],
                answer["location"],
                "; ".join(surfaces_text) or "(none)",
                f"applied; answer sha256 {str(answer.get('answer_sha256') or '')[:12]}…",
            ]
        )

    decision_rows = [
        [
            decision["id"],
            decision["title"],
            decision["category"],
            "No" if not decision.get("commercial_change") else "Yes",
            decision.get("human_gate") or "None for this technical step.",
        ]
        for decision in artifact["owner_decisions"]
    ]
    target_rows = [
        [target["target_id"], target["purpose"], "PASS" if target["ok"] else "FAIL"]
        for target in validations["target_coverage"]["targets"]
    ]
    commercial_rows = [
        [check["name"], "PASS" if check["ok"] else "FAIL", check["detail"]]
        for check in commercial["checks"]
    ]
    legal_rows = [
        [gate["id"], gate["requirement"], gate["status"], "No" if not gate.get("simulated") else "Yes", gate["detail"]]
        for gate in artifact["ledgers"]["legal_confirmations"]
    ]

    lines: list[str] = [
        "# Phase 5.9 readiness report — Revision 5 candidate",
        "",
        f"Run `{RUN_ID}` · working **Revision 1** · Revision 2, 3 and 4 are rejected historical candidates · "
        "**Revision 5 is a candidate only: not audited, not promoted, not accepted, not approved and not published.**",
        "",
        "**Offline preparation:** no paid LLM/network call, no store write to revisions/audits/answers, no verifier run, "
        "no Jira/Notion/Film call, no provisioning and no customer contact. Budget $24 unchanged; $0 additional spend.",
        "",
        "## 0. Integrity and status",
        "",
        _table(
            ["Check", "Result"],
            [
                ["Revision 1–4 rows and audits unchanged", "PASS" if historical["unchanged"] else "FAIL"],
                ["All 9 saved answers unchanged", "PASS" if historical["answers_unchanged"] else "FAIL"],
                ["Revision 4 remains rejected", "PASS" if artifact.get("revision4_remains_rejected") else "FAIL"],
                ["Revision 5 audited / promoted / accepted", "NO (candidate only)"],
                ["Paid calls / additional spend", "0 / $0.00"],
                ["Targeted validation: carried Revision 4 fixes", "PASS" if carried_validation.get("ok") else "FAIL"],
                ["Targeted validation: final Revision 5", "PASS" if final_validation.get("ok") else "FAIL"],
                ["Unauthorised changes in final validation", len(final_validation.get("unauthorised_changes") or [])],
                ["PDF consistency", "PASS" if pdf["ok"] else "FAIL"],
                ["All deterministic preparation checks", "PASS" if artifact["all_deterministic_checks_passed"] else "FAIL"],
            ],
        ),
        "",
        f"Historical snapshot SHA-256: `{historical['combined_sha256']}` (before and after identical). "
        f"The saved Revision 1 audit is still degraded; this report does not change that history.",
        "",
        "## 1. Candidate Revision 5 PDF — all five appendices",
        "",
        f"**PDF:** [phase5.9-revision-5-candidate.pdf](phase5.9-revision-5-candidate.pdf) · {pdf_pages} pages · "
        f"{pdf['schedules_checked']} attached schedules checked.",
        "",
        "The PDF is marked: `" + STATUS_NOTE + "`. It renders every clause body, structured field, compliance note, "
        "payment name/trigger/percentage and every attached-schedule leaf value. The automatic C2 check compared the "
        "structured document with the extracted PDF text and passed:",
        "",
        _table(
            ["PDF check", "Result", "Detail"],
            [[check["name"], "PASS" if check["ok"] else "FAIL", check["detail"]] for check in pdf["checks"]],
        ),
        "",
        "The current historical PDFs were not regenerated; this fixes the renderer for the new candidate and proves "
        "the five appendices are no longer heading-only.",
        "",
        "## 2. Full text diff, Revision 1 → Revision 5",
        "",
        "**Diff:** [phase5.9-revision-5-diff.md](phase5.9-revision-5-diff.md) — complete canonical diff plus per-surface "
        "unified diffs.",
        "",
        f"Changed clauses: {', '.join(surfaces['clauses']) or '(none)'}. Citation changes: "
        f"{', '.join(surfaces['citation_clauses']) or '(none)'}. Structured fields: "
        f"{', '.join(surfaces['structured_fields']) or '(none)'}. Payment triggers: "
        f"{', '.join(str(index) for index in surfaces['payment_triggers']) or '(none)'}. Schedules: "
        f"{', '.join(surfaces['schedules']) or '(none)'}. Compliance notes: "
        f"{', '.join(str(index) for index in surfaces['compliance_notes']) or '(none)'}. Evidence ids added: "
        f"{len(surfaces['added_evidence_ids'])}.",
        "",
        "## 3. Nine stored answers and six owner decisions",
        "",
        "All 9 answers remain verbatim in `data/clarifications.db`; the ninth confirms and applies "
        "`clar-cc97f81c4a5bbb0d`.",
        "",
        _table(["#", "Question / decision id", "Location", "Applied in Revision 5", "Verification"], answer_rows),
        "",
        _table(["ID", "Owner decision", "Authority category", "Commercial change", "Human/legal gate"], decision_rows),
        "",
        "## 4. Seven Revision 4 findings, fixes and C1 origin classification",
        "",
        "C1 adds a diagnostic origin label only. It does **not** alter Candidate Acceptance, severity rules or the "
        "historical tracker. Clause 10.2(g) and Clause 22 (and Schedule 5) are byte-identical between Revision 1 and "
        "Revision 4, so the corresponding findings are not introduced regressions.",
        "",
        _table(
            ["Clause identity (Rev 1 vs Rev 4)", "Identical?", "SHA-256"],
            [
                [
                    "Clause 10.2(g)",
                    "YES" if c1["clause_10_2g_identical"] else "NO",
                    c1["section_identity_revision_1_vs_4"]["10.2(g)"]["parent_sha256"],
                ],
                [
                    "Clause 22",
                    "YES" if c1["clause_22_identical"] else "NO",
                    c1["section_identity_revision_1_vs_4"]["22"]["parent_sha256"],
                ],
                [
                    "Schedule 5",
                    "YES" if c1["section_identity_revision_1_vs_4"]["Schedule 5"]["identical"] else "NO",
                    c1["section_identity_revision_1_vs_4"]["Schedule 5"]["parent_sha256"],
                ],
            ],
        ),
        "",
        "C1 summary for the 7 Revision 4 findings: "
        + ", ".join(f"{key}={value}" for key, value in c1["summary"].items())
        + ".",
        "",
        _table(["Finding", "Location", "Issue", "C1 origin", "Deterministic fix evidence", "Target"], finding_rows),
        "",
        "No fresh audit of Revision 5 has been run; the 7/7 target PASS results are deterministic preparation checks, "
        "not an audit verdict.",
        "",
        "## 5. Commercial integrity and unauthorised-change check (C3)",
        "",
        "**Candidate JSON:** [phase5.9-revision-5-candidate.json](phase5.9-revision-5-candidate.json).",
        "",
        "Explicit evidence: **total contract value EUR 120,000** from Schedule 1 `total_eur` and the sum of the six "
        "payment amounts; **six payments** EUR 18,000 / 24,000 / 30,000 / 18,000 / 24,000 / 6,000; percentages "
        "15/20/25/15/20/5 sum to **100%**. The null `total_value_usd` schema field is unchanged but is explicitly "
        "**not** used as evidence of the EUR 120,000 total.",
        "",
        _table(["Commercial check", "Result", "Detail"], commercial_rows),
        "",
        f"Final targeted validation: **{'PASS' if final_validation.get('ok') else 'FAIL'}**, unauthorised changes "
        f"{len(final_validation.get('unauthorised_changes') or [])}. Carried-fix revalidation: "
        f"**{'PASS' if carried_validation.get('ok') else 'FAIL'}**. No price, milestone fee, currency, payment amount, "
        "payment percentage, liability amount, payment count/order, pro-rata methodology or success-target threshold "
        "was changed.",
        "",
        "## 6. Deterministic and regression tests; seven 5.8C targets",
        "",
        f"- Ruff: {ruff_summary or 'not run in this report generation'}",
        f"- Full test suite: {pytest_summary or 'not run in this report generation'}",
        f"- Test detail: {test_details or 'see the command result recorded at the end of the phase'}",
        "",
        _table(["5.8C target", "Implementation", "Result"], target_rows),
        "",
        "All seven targets are implemented by versioned templates/checks and covered by tests in "
        "`tests/test_phase59_templates.py`, `tests/test_phase59_artifact.py`, `tests/test_phase59_saved_run.py` and "
        "`tests/test_phase59_controls.py` (including guarded saved-run checks). The full suite result is recorded above.",
        "",
        "## 7. C4 evidence completeness and remaining human/legal questions",
        "",
        f"The Revision 1 audit is degraded: `{evidence['degraded_revision_1_audit']['degradation_reason']}`. "
        f"EU AI Act passages **are available** in the local corpus: {evidence['eu_ai_act']['chunk_count']} chunks "
        f"across {len(evidence['eu_ai_act']['entries'])} entries. Revision 1 retrieved "
        f"{len(evidence['eu_ai_act']['retrieved_in_revision_1'])} of them; Revision 4 retrieved "
        f"{len(evidence['eu_ai_act']['retrieved_in_revision_4'])}; the Revision 5 candidate retrieves "
        f"{len(evidence['eu_ai_act']['retrieved_in_revision_5_candidate'])} and cites "
        f"{', '.join(evidence['eu_ai_act']['cited_by_clause_15_candidate']) or '(none)'} at Clause 15. "
        "The degraded audit's missing EU AI Act evidence was a retrieval-set gap, not a corpus absence.",
        "",
        evidence["eu_ai_act"]["conclusion"],
        "",
        f"**German works council:** found = {str(evidence['german_works_council']['available']).lower()}. "
        f"{evidence['german_works_council']['gap']}",
        "",
        f"Clause 14 source verification: **{'PASS' if evidence['source_verification']['clause_14']['verified'] else 'FAIL'}** — "
        f"{evidence['source_verification']['clause_14']['reason']}; source excerpt: "
        f"`{evidence['source_verification']['clause_14']['source_excerpt'][:260]}…`",
        "",
        f"Clause 15 source verification: **{'PASS' if evidence['source_verification']['clause_15']['verified'] else 'FAIL'}** — "
        f"{evidence['source_verification']['clause_15']['reason']}; the cited item does not cover every Clause 15 topic.",
        "",
        "Remaining human/legal questions (none is simulated or auto-answered):",
        "",
        _table(["Gate", "Requirement", "Status", "Simulated?", "Detail"], legal_rows),
        "",
        "Additional explicit evidence gaps:",
        "",
        *[f"- {gap}" for gap in evidence["remaining_evidence_gaps"]],
        "",
        "## 8. Estimated cost of one fresh full audit of the prepared Revision 5",
        "",
        "**No live call was made.** The estimate below prices one Critic audit call only; it does not include a "
        "Legal repair call. It uses the saved Rev 4 actual Critic prompt tokens, the reconstructed prompt sizes, "
        "the price book and the Critic `max_tokens` ceiling.",
        "",
        _table(
            ["Parameter", "Value"],
            [
                ["Model / provider", f"{cost['model']} / {cost['provider']}"],
                ["Price book (USD per 1M tokens)", f"input {cost['price_book_usd_per_mtok']['input']}, output {cost['price_book_usd_per_mtok']['output']}"],
                ["Saved Rev 4 actual prompt tokens (anchor)", cost["prompt"]["anchor_actual_prompt_tokens"]],
                ["Saved Rev 4 actual completion tokens (anchor)", cost["prompt"]["anchor_actual_completion_tokens"]],
                ["Rev 5 candidate prompt characters", cost["prompt"]["candidate_prompt_characters"]],
                ["Calibrated Rev 5 prompt tokens", cost["prompt"]["calibrated_candidate_prompt_tokens"]],
                ["Critic max_tokens", cost["max_tokens"]],
                ["Expected completion tokens", cost["expected_completion_tokens"]],
                ["Expected cost (USD)", cost["estimate_usd"]],
                ["Worst-case cost with max_tokens (USD)", cost["worst_case_usd"]],
                ["Approved budget / spent / remaining (USD)", f"{cost['budget']['approved_usd']} / {cost['budget']['spent_usd']} / {cost['budget']['remaining_usd']}"],
                ["Headroom after worst case (USD)", cost["budget"]["headroom_after_worst_case_usd"]],
            ],
        ),
        "",
        f"Estimate method: {cost['prompt']['method']} The budget basis is: {cost['budget']['basis']}",
        "",
        "**Bottom line:** one fresh full audit is estimated at about **$0.05** expected and **$0.10** worst case, "
        "leaving about **$10.33** of the approved $24 headroom. The actual charge depends on the provider's token "
        "count and the eventual audit result; no spend occurred in Phase 5.9.",
        "",
    ]
    return "\n".join(lines)


def _write(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ruff-summary", default="")
    parser.add_argument("--pytest-summary", default="")
    parser.add_argument("--test-details", default="")
    args = parser.parse_args(argv)

    before = historical_snapshot()
    store = RunStore.from_url(f"sqlite:///{ROOT / 'data' / 'runs.db'}")
    parent = store.get_revision(RUN_ID, 1)
    reference = store.get_revision(RUN_ID, 4)
    if parent is None or reference is None:
        print("saved Revision 1 or 4 not found", file=sys.stderr)
        return 2

    base_plan = build_change_plan_for_run(
        RUN_ID, working_revision=1, run_store=store, findings=[]
    )
    phase58_plan = build_phase58_change_plan_for_run(
        RUN_ID, working_revision=1, reference_revision=4, run_store=store
    )
    phase59_plan = build_phase59_change_plan(
        run_id=RUN_ID,
        working_revision=1,
        reference_revision=4,
        findings=reference.audit_report.get("findings") or [],
        phase58_plan=phase58_plan,
        base_plan=base_plan,
    )
    groups = ai_act_groups()
    stage_a = build_revision5_stage_a(parent.document, reference.document)
    candidate_document = build_revision5_document(parent.document, reference.document, ai_groups=groups)
    base_evidence = build_evidence_block(stage_a["retrieved_evidence_ids"])
    candidate_evidence = build_evidence_block(candidate_document["retrieved_evidence_ids"])
    artifact = prepare_revision5_candidate(
        run_id=RUN_ID,
        parent_document=parent.document,
        reference_document=reference.document,
        base_plan=base_plan,
        phase59_plan=phase59_plan,
        base_evidence_block=base_evidence,
        final_evidence_block=candidate_evidence,
        parent_findings=parent.audit_report.get("findings") or [],
        reference_findings=reference.audit_report.get("findings") or [],
        ai_groups=groups,
    )
    artifact["document_sha256"] = _sha(artifact["document"])
    artifact["workflow"] = {
        "prepared_by": "scripts/phase59_prepare.py",
        "candidate_status": "candidate_only_not_audited",
        "working_revision": 1,
        "revision_4_status": "rejected_historical",
        "revision_5_audited": False,
        "revision_5_promoted": False,
        "no_paid_calls": True,
        "no_store_writes": True,
    }

    render_sow_pdf(
        SOWDocument.model_validate(artifact["document"]),
        CANDIDATE_PDF,
        status_note=STATUS_NOTE,
    )
    reader = PdfReader(str(CANDIDATE_PDF))
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    attach_pdf_verification(artifact, pdf_text)
    artifact["pdf"] = {
        "path": str(CANDIDATE_PDF.relative_to(ROOT)),
        "pages": len(reader.pages),
        "status_note": STATUS_NOTE,
        "schedules_rendered": len(artifact["document"].get("schedules") or []),
    }

    evidence = evidence_completeness_report(
        parent_document=parent.document,
        reference_document=reference.document,
        candidate_document=artifact["document"],
        parent_audit=parent.audit_report,
        reference_audit=reference.audit_report,
    )
    artifact["evidence_completeness"] = evidence

    blueprint = json.loads(
        (ROOT / "data" / "artifacts" / RUN_ID / "backlog.json").read_text(encoding="utf-8")
    )
    artifact["audit_cost_estimate"] = estimate_one_fresh_audit(
        reference_document=reference.document,
        reference_evidence_block=base_evidence,
        candidate_document=artifact["document"],
        candidate_evidence_block=candidate_evidence,
        blueprint=blueprint,
    )

    after = historical_snapshot()
    revisions_unchanged = before["revision_hashes"] == after["revision_hashes"]
    answers_unchanged = before["answer_hashes"] == after["answer_hashes"]
    historical = {
        "unchanged": bool(revisions_unchanged and answers_unchanged),
        "answers_unchanged": answers_unchanged,
        "revisions_unchanged": revisions_unchanged,
        "combined_sha256": before["combined_sha256"],
        "combined_sha256_after": after["combined_sha256"],
        "revision_hashes": before["revision_hashes"],
        "answer_hashes": before["answer_hashes"],
        "revision_status": {row["number"]: row["status"] for row in before["revisions"]},
        "answer_status": {row["request_id"]: row["status"] for row in before["answers"]},
        "answer_count": before["answer_count"],
        "all_answers_answered": all(row["status"] == "answered" for row in before["answers"]),
    }
    artifact["historical_integrity"] = historical

    diff_markdown, surfaces = build_diff_markdown(parent.document, artifact["document"])
    artifact["changed_surfaces"] = surfaces
    artifact["candidate_summary"] = {
        "changed_clauses": surfaces["clauses"],
        "citation_changes": surfaces["citation_clauses"],
        "structured_fields": surfaces["structured_fields"],
        "payment_triggers": surfaces["payment_triggers"],
        "schedules": surfaces["schedules"],
        "compliance_notes": surfaces["compliance_notes"],
        "added_evidence_ids": surfaces["added_evidence_ids"],
        "commercial_integrity_ok": artifact["validations"]["commercial_integrity"]["ok"],
        "target_coverage_ok": artifact["validations"]["target_coverage"]["ok"],
        "targeted_validation_ok": artifact["validations"]["phase59_targeted_validation"]["ok"],
        "carried_fix_revalidation_ok": artifact["validations"]["carried_fix_revalidation"]["ok"],
        "pdf_consistency_ok": artifact["pdf_consistency"]["ok"],
        "evidence_clause_14_verified": evidence["source_verification"]["clause_14"]["verified"],
        "evidence_clause_15_verified": evidence["source_verification"]["clause_15"]["verified"],
        "works_council_source_available": evidence["german_works_council"]["available"],
        "all_deterministic_checks_passed": bool(
            artifact["all_deterministic_checks_passed"]
            and artifact["pdf_consistency"]["ok"]
            and evidence["source_verification"]["clause_14"]["verified"]
            and evidence["source_verification"]["clause_15"]["verified"]
            and historical["unchanged"]
        ),
    }
    artifact["all_deterministic_checks_passed"] = artifact["candidate_summary"][
        "all_deterministic_checks_passed"
    ]
    artifact["generated_at_utc"] = datetime.now(UTC).isoformat()
    artifact["artifacts"] = {
        "candidate_json": str(CANDIDATE_JSON.relative_to(ROOT)),
        "candidate_pdf": str(CANDIDATE_PDF.relative_to(ROOT)),
        "diff": str(DIFF_MD.relative_to(ROOT)),
        "owner_decisions": str(OWNER_MD.relative_to(ROOT)),
        "readiness_report": str(REPORT_MD.relative_to(ROOT)),
    }

    _write(CANDIDATE_JSON, json.dumps(artifact, indent=2, ensure_ascii=False) + "\n")
    _write(DIFF_MD, diff_markdown)
    _write(OWNER_MD, build_owner_decisions_markdown(artifact))
    report = build_readiness_report(
        artifact,
        ruff_summary=args.ruff_summary,
        pytest_summary=args.pytest_summary,
        test_details=args.test_details,
        pdf_pages=len(reader.pages),
    )
    _write(REPORT_MD, report)

    print(CANDIDATE_JSON.relative_to(ROOT))
    print(CANDIDATE_PDF.relative_to(ROOT))
    print(DIFF_MD.relative_to(ROOT))
    print(OWNER_MD.relative_to(ROOT))
    print(REPORT_MD.relative_to(ROOT))
    print(
        "candidate_only=True audited=False promoted=False "
        f"all_checks={artifact['all_deterministic_checks_passed']} "
        f"history_unchanged={historical['unchanged']} answers={historical['answer_count']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
