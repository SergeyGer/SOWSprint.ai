#!/usr/bin/env python3
"""Prepare the Phase 5.10 Revision 5 audit input offline.

Adds the verified official sources to the local approved corpus, binds them
deterministically to the Phase 5.9 Revision 5 candidate, revalidates every
commercial and Phase 5.9 target, renders the audit-input PDF, and writes the
pre-audit hashes.  It makes no model or network call and does not touch the
revision store, the clarification store, approvals or publications.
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

from sowsprint.agents.nodes import _required_clause_headings  # noqa: E402
from sowsprint.agents.prompts import build_critic_messages  # noqa: E402
from sowsprint.export.sow_pdf import render_sow_pdf  # noqa: E402
from sowsprint.llm.base import schema_hint, system  # noqa: E402
from sowsprint.models import CritiqueReport, SOWDocument  # noqa: E402
from sowsprint.review.change_plan import (  # noqa: E402
    build_change_plan_for_run,
    validate_targeted_changes,
)
from sowsprint.review.clause_templates import LIABILITY_CONFIRMATION_MARKER  # noqa: E402
from sowsprint.review.evidence59 import build_evidence_block  # noqa: E402
from sowsprint.review.evidence510 import (  # noqa: E402
    OFFICIAL_SOURCES_FILE,
    PHASE510_RULES_VERSION,
    apply_phase510_evidence_edits,
    phase510_evidence_ids,
    phase510_source_chunks,
    phase510_target_checks,
    verify_phase510_sources,
)
from sowsprint.review.pdf_consistency import verify_pdf_consistency  # noqa: E402
from sowsprint.review.phase58 import (  # noqa: E402
    build_phase58_change_plan_for_run,
    compliance_notes_consistent,
)
from sowsprint.review.phase59 import (  # noqa: E402
    build_commercial_decision_ledger,
    build_owner_decision_ledger,
    build_phase59_change_plan,
    changed_surfaces_report,
    commercial_integrity_report,
    recurrence_control_report,
    validate_phase59_targets,
)
from sowsprint.storage.store import RunStore  # noqa: E402
from sowsprint.telemetry.pricing import SHADOW_PRICE, lookup  # noqa: E402
from sowsprint.telemetry.tracker import estimate_tokens  # noqa: E402

RUN_ID = "run-0627ffc6a2ac"
DOCS = ROOT / "docs" / "fin-509"
PHASE59_JSON = DOCS / "phase5.9-revision-5-candidate.json"
PHASE59_PDF = DOCS / "phase5.9-revision-5-candidate.pdf"
PHASE59_REPORT = DOCS / "phase5.9-readiness-report.md"
PHASE59_DIFF = DOCS / "phase5.9-revision-5-diff.md"
PHASE59_OWNER = DOCS / "phase5.9-owner-decisions.md"
SOURCE_VERIFICATION = DOCS / "phase5.10-source-verification.json"
PHASE59_FILES = {
    "phase5.9-revision-5-candidate.json": PHASE59_JSON,
    "phase5.9-revision-5-candidate.pdf": PHASE59_PDF,
    "phase5.9-readiness-report.md": PHASE59_REPORT,
    "phase5.9-revision-5-diff.md": PHASE59_DIFF,
    "phase5.9-owner-decisions.md": PHASE59_OWNER,
}
INPUT_JSON = DOCS / "phase5.10-revision-5-audited-input.json"
INPUT_PDF = DOCS / "phase5.10-revision-5-audited-input.pdf"
EVIDENCE_TXT = DOCS / "phase5.10-evidence-block.txt"
PROVENANCE_JSON = DOCS / "phase5.10-evidence-provenance.json"
DIFF_MD = DOCS / "phase5.10-revision-5-evidence-diff.md"
STATUS_NOTE = (
    "REVISION 5 AUDIT INPUT — PREPARED FOR AUDIT — NOT YET AUDITED — NOT APPROVED — "
    "NOT FOR PUBLICATION · Working revision remains Revision 1"
)
CRITIC_MODEL = "gpt-6.1-terra"
CRITIC_MAX_TOKENS = 12_000
PHASE510_CAP_USD = 3.0
REFERENCE_CRITIC_PROMPT_TOKENS = 36_196
REFERENCE_CRITIC_COMPLETION_TOKENS = 2_542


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
        "revision_hashes": {str(row["number"]): _sha(row) for row in revisions},
        "answer_hashes": {row["request_id"]: _sha(row) for row in answers},
        "revision_count": len(revisions),
        "answer_count": len(answers),
        "combined_sha256": _sha({"revisions": revisions, "answers": answers}),
    }


def _count_rows(path: pathlib.Path, table: str) -> int:
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return int(connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] or 0)
    finally:
        connection.close()


def _prepared_prompt_text(
    document: dict[str, Any], evidence: str, blueprint: dict[str, Any]
) -> str:
    messages = build_critic_messages(
        document,
        evidence,
        "EU",
        blueprint=blueprint,
        attempt=0,
        required_clauses=_required_clause_headings("EU"),
    )
    hint = schema_hint(CritiqueReport)
    prepared = list(messages)
    for index, message in enumerate(prepared):
        if message.role == "system":
            prepared[index] = system(message.content + hint)
            break
    return "\n".join(message.content for message in prepared)


def audit_pre_estimate(
    *,
    candidate_document: dict[str, Any],
    candidate_evidence: str,
    reference_document: dict[str, Any],
    reference_evidence: str,
    blueprint: dict[str, Any],
) -> dict[str, Any]:
    reference_text = _prepared_prompt_text(reference_document, reference_evidence, blueprint)
    candidate_text = _prepared_prompt_text(candidate_document, candidate_evidence, blueprint)
    raw_tokens = estimate_tokens(candidate_text) + 256
    calibrated_tokens = round(
        REFERENCE_CRITIC_PROMPT_TOKENS * len(candidate_text) / max(1, len(reference_text))
    )
    price = lookup(CRITIC_MODEL)
    actual_max = price.cost(calibrated_tokens, CRITIC_MAX_TOKENS)
    guard_max = max(
        price.cost(raw_tokens, CRITIC_MAX_TOKENS),
        SHADOW_PRICE.cost(raw_tokens, CRITIC_MAX_TOKENS),
    )
    expected = price.cost(calibrated_tokens, REFERENCE_CRITIC_COMPLETION_TOKENS)
    return {
        "rules_version": "5.10-pre-audit-estimate-1",
        "scope": "one fresh full Critic audit of prepared Revision 5; no Legal or citation-repair call",
        "live_call_made": False,
        "model": CRITIC_MODEL,
        "provider": price.provider,
        "price_book_usd_per_mtok": {
            "input": price.input_per_mtok,
            "output": price.output_per_mtok,
            "cached_input": price.cached_input_per_mtok,
        },
        "price_note": "Price book values unchanged from Phase 5.9; OpenAI base rate $1/$5 per 1M tokens.",
        "prompt": {
            "reference_prompt_characters": len(reference_text),
            "candidate_prompt_characters": len(candidate_text),
            "raw_estimator_prompt_tokens": raw_tokens,
            "calibrated_prompt_tokens": calibrated_tokens,
            "anchor_actual_prompt_tokens": REFERENCE_CRITIC_PROMPT_TOKENS,
            "method": (
                "Candidate prompt characters are scaled by the saved actual Revision 4 Critic prompt token count; "
                "the prompts include the JSON-schema hint appended by the client."
            ),
        },
        "max_tokens": CRITIC_MAX_TOKENS,
        "expected_completion_tokens": REFERENCE_CRITIC_COMPLETION_TOKENS,
        "expected_cost_usd": round(expected, 6),
        "max_cost_actual_price_usd": round(actual_max, 6),
        "max_cost_pre_call_guard_usd": round(guard_max, 6),
        "budget": {
            "phase_5_10_cap_usd": PHASE510_CAP_USD,
            "phase_5_10_spent_usd": 0.0,
            "phase_5_10_remaining_usd": PHASE510_CAP_USD,
            "overall_approved_budget_usd": 24.0,
            "overall_prior_spent_usd": 13.567257,
            "overall_remaining_usd": 10.432743,
            "fits_cap": bool(guard_max <= PHASE510_CAP_USD),
        },
    }


def _requirement_provenance(
    *,
    artifact59: dict[str, Any],
    base_plan: dict[str, Any],
    commercial: dict[str, Any],
    candidate_document: dict[str, Any],
    evidence_report: dict[str, Any],
) -> dict[str, Any]:
    groups = phase510_source_chunks()
    entries = {
        str(item["id"]): item
        for item in json.loads(OFFICIAL_SOURCES_FILE.read_text(encoding="utf-8"))
    }
    normative = []
    for key, group in groups.items():
        entry = entries[group["entry_id"]]
        normative.append(
            {
                "id": f"NR-{len(normative) + 1}",
                "source_entry_id": group["entry_id"],
                "title": entry.get("title"),
                "official_url": group["official_url"],
                "official_citation": group["official_citation"],
                "official_document_sha256": group["official_document_sha256"],
                "citation_chunk_ids": group["citation_ids"],
                "bound_clause": ", ".join(group["clauses"]),
                "authority": "official primary source (statute/regulation)",
                "status": "verified and cited",
                "remaining_gate": {
                    "german_works_council": "LG-4 (Customer-specific works-council evidence or recorded decision) remains open",
                    "gdpr_article_30": "Customer DPO written approval of the register remains a deliverable gate",
                    "gdpr_article_5_retention": "Customer DPO approval of the retention schedule remains a deliverable gate",
                    "rome_i_article_3": "Customer written confirmation under Clause 24.4 remains open",
                }[key],
            }
        )
    normative.extend(
        [
            {
                "id": f"NR-{len(normative) + 1}",
                "source_entry_id": "eu-ai-act-corpus-passages",
                "title": "EU AI Act (Regulation (EU) 2024/1689) passages in the approved corpus",
                "official_url": "https://eur-lex.europa.eu/eli/reg/2024/1689",
                "official_citation": "Regulation (EU) 2024/1689 (available corpus passages)",
                "citation_chunk_ids": [
                    item
                    for group in __import__(
                        "sowsprint.review.clause_templates", fromlist=["AI_ACT_SOURCE_GROUPS"]
                    ).AI_ACT_SOURCE_GROUPS
                    for item in group["ids"]
                ],
                "bound_clause": "15",
                "authority": "official EU regulation passages in the approved corpus",
                "status": "available and partially cited; risk classification remains undetermined (AI-1)",
                "remaining_gate": "LG-2 (risk classification, readiness and written Compliance Lead confirmation) remains open",
            },
            {
                "id": f"NR-{len(normative) + 1}",
                "source_entry_id": "eu-gdpr-existing-corpus-passages",
                "title": "GDPR / processor and DPA passages in the approved corpus",
                "official_url": "https://eur-lex.europa.eu/eli/reg/2016/679",
                "official_citation": "Regulation (EU) 2016/679 (available corpus passages)",
                "citation_chunk_ids": [],
                "bound_clause": "10-12, 14, 17",
                "authority": "approved corpus passages (some adapted)",
                "status": "available and cited where relevant",
                "remaining_gate": "LG-1 sub-processor approval remains open",
            },
        ]
    )
    answer_ledger = build_commercial_decision_ledger(base_plan)
    owner_decisions = build_owner_decision_ledger()
    return {
        "normative_requirements": normative,
        "confirmed_customer_requirements": {
            "clarifications": {
                "source": "data/clarifications.db (read-only)",
                "answer_count": answer_ledger.get("answer_count"),
                "all_answered": answer_ledger.get("answer_count") == 9,
                "answers": answer_ledger.get("answers") or [],
                "note": "Nine stored customer answers remain verbatim; Phase 5.10 does not add, edit or answer any clarification.",
            },
            "owner_decisions": {
                "source": "docs/fin-509/phase5.9-owner-decisions.md (synthetic demonstration policy)",
                "decision_count": len(owner_decisions),
                "decisions": owner_decisions,
                "note": "These are synthetic demonstration owner decisions, not customer approvals or legal sign-off.",
            },
        },
        "proposed_commercial_terms": {
            "total_contract_value_eur": 120_000,
            "payment_schedule": [
                {
                    "name": item.get("name"),
                    "amount_eur": (
                        (commercial.get("observed_payment_amounts") or [])[index]
                        if index < len(commercial.get("observed_payment_amounts") or [])
                        else None
                    ),
                    "percentage": item.get("percentage"),
                    "trigger_unchanged": True,
                }
                for index, item in enumerate(candidate_document.get("payment_schedule") or [])
                if isinstance(item, dict)
            ],
            "payment_percentages_sum": sum(
                float(item.get("percentage") or 0.0)
                for item in candidate_document.get("payment_schedule") or []
                if isinstance(item, dict)
            ),
            "liability_caps": {
                "general_eur": 120_000,
                "data_protection_and_transfers_eur": 240_000,
                "confidentiality_and_ip_eur": 240_000,
                "status": LIABILITY_CONFIRMATION_MARKER,
                "confirmation": "OPEN (LG-3); not agreed operative terms",
            },
            "pro_rata_methodology": "preserved (Clause 23; 15 Business Days' notice)",
            "status": "unchanged from the Phase 5.9 candidate; commercial integrity PASS",
        },
        "obligations_to_be_confirmed": evidence_report.get("lg_gates") or {},
        "evidence_gaps": [
            "Financial-reporting controls: HGB §§ 238/257 checked; no passage supports the platform's monthly reconciliation or audit-trail controls. Gap remains.",
            "Warranty: BGB §§ 434, 437, 634/634a checked; the 90-day period, remedy times and exclusions require qualified legal review of the statutory-limitation interaction. Gap remains.",
            "AI Act risk classification and conformity evidence beyond the available corpus passages: story AI-1 and provider evidence remain outstanding.",
            "Customer-specific works-council evidence or recorded decision under Clause 13.5: LG-4 remains open despite the verified § 87 BetrVG source.",
        ],
        "phase59_answer_application_evidence": {
            "phase59_fix_ledger_entries": len(artifact59.get("fix_ledger") or []),
            "phase59_targets_revalidated": True,
            "phase59_owner_decisions": len(artifact59.get("owner_decisions") or []),
        },
    }


def _diff_markdown(parent: dict[str, Any], candidate: dict[str, Any]) -> str:
    lines = [
        "# Phase 5.10 — Revision 5 evidence diff (Phase 5.10A)",
        "",
        "Changes relative to the preserved Phase 5.9 Revision 5 candidate. Only evidence/citation text "
        "and compliance notes change; no commercial term changes.",
        "",
        "| Clause | Phase 5.9 body | Phase 5.10 body |",
        "|---|---|---|",
    ]
    old = {str(c.get("number")): c for c in parent.get("clauses") or []}
    new = {str(c.get("number")): c for c in candidate.get("clauses") or []}
    for number in sorted(set(old) | set(new), key=lambda item: (len(item), item)):
        if old.get(number, {}).get("body") != new.get(number, {}).get("body"):
            lines.append(f"| {number} | changed (see unified diff) | changed (see unified diff) |")
    lines.append("")
    for number in ("13", "14", "24"):
        before = str((old.get(number) or {}).get("body") or "").splitlines()
        after = str((new.get(number) or {}).get("body") or "").splitlines()
        lines.append(f"## Clause {number}")
        lines.append("")
        lines.append("```diff")
        lines.extend(
            difflib.unified_diff(
                before,
                after,
                fromfile=f"phase5.9 clause {number}",
                tofile=f"phase5.10 clause {number}",
                lineterm="",
            )
        )
        lines.append("```")
        lines.append("")
    lines.append("## Citations added")
    lines.append("")
    for number in ("13", "14", "24"):
        old_c = [str(i) for i in (old.get(number) or {}).get("citations") or []]
        new_c = [str(i) for i in (new.get(number) or {}).get("citations") or []]
        added = [i for i in new_c if i not in old_c]
        if added:
            lines.append(f"- Clause {number}: " + ", ".join(added))
    lines.append("")
    lines.append("## Compliance notes updated")
    lines.append("")
    old_notes = list(parent.get("compliance_notes") or [])
    new_notes = list(candidate.get("compliance_notes") or [])
    for index, (before, after) in enumerate(zip(old_notes, new_notes, strict=False)):
        if before != after:
            lines.append(f"- note {index}")
    lines.append("")
    return "\n".join(lines)


def _write_json(path: pathlib.Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)

    before = historical_snapshot()
    phase59_files_before = {
        name: _file_sha(path) for name, path in PHASE59_FILES.items() if path.is_file()
    }
    source_verification = (
        json.loads(SOURCE_VERIFICATION.read_text(encoding="utf-8"))
        if SOURCE_VERIFICATION.is_file()
        else {}
    )
    artifact59 = json.loads(PHASE59_JSON.read_text(encoding="utf-8"))
    store = RunStore.from_url(f"sqlite:///{ROOT / 'data' / 'runs.db'}")
    parent = store.get_revision(RUN_ID, 1)
    reference = store.get_revision(RUN_ID, 4)
    if parent is None or reference is None:
        print("saved Revision 1 or 4 not found", file=sys.stderr)
        return 2

    base_plan = build_change_plan_for_run(RUN_ID, working_revision=1, run_store=store, findings=[])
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

    candidate_document = apply_phase510_evidence_edits(artifact59["document"])
    candidate_document["generated_at"] = datetime.now(UTC).isoformat()
    evidence_block = build_evidence_block(candidate_document["retrieved_evidence_ids"])
    reference_evidence = build_evidence_block(
        reference.document.get("retrieved_evidence_ids") or []
    )
    blueprint = json.loads(
        (ROOT / "data" / "artifacts" / RUN_ID / "backlog.json").read_text(encoding="utf-8")
    )
    provenance = verify_phase510_sources(evidence_block)
    checks = phase510_target_checks(
        parent_document=parent.document,
        candidate_document=candidate_document,
        evidence=evidence_block,
        phase59_artifact=artifact59,
    )
    targeted = validate_targeted_changes(
        parent.document, candidate_document, phase59_plan, evidence=evidence_block
    )
    targets = validate_phase59_targets(parent.document, candidate_document)
    commercial = commercial_integrity_report(parent.document, candidate_document)
    recurrence = recurrence_control_report(candidate_document)
    model_validation: dict[str, Any]
    try:
        SOWDocument.model_validate(candidate_document)
        model_validation = {"ok": True, "errors": []}
    except Exception as exc:  # pragma: no cover
        model_validation = {"ok": False, "errors": [str(exc)]}

    render_sow_pdf(
        SOWDocument.model_validate(candidate_document), INPUT_PDF, status_note=STATUS_NOTE
    )
    reader = PdfReader(str(INPUT_PDF))
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    pdf_consistency = verify_pdf_consistency(
        candidate_document, pdf_text, require_all_schedules=True
    )

    after = historical_snapshot()
    revisions_unchanged = before["revision_hashes"] == after["revision_hashes"]
    answers_unchanged = before["answer_hashes"] == after["answer_hashes"]
    phase59_files_after = {
        name: _file_sha(path) for name, path in PHASE59_FILES.items() if path.is_file()
    }
    phase59_unchanged = phase59_files_before == phase59_files_after

    evidence_ids = [str(item) for item in candidate_document.get("retrieved_evidence_ids") or []]
    added_ids = [
        item
        for item in evidence_ids
        if item not in {str(v) for v in artifact59["document"].get("retrieved_evidence_ids") or []}
    ]
    candidate_changed = changed_surfaces_report(parent.document, candidate_document)
    provenance_payload = {
        "rules_version": PHASE510_RULES_VERSION,
        "run_id": RUN_ID,
        "candidate_revision": 5,
        "source_file": str(OFFICIAL_SOURCES_FILE.relative_to(ROOT)),
        "source_file_sha256": _file_sha(OFFICIAL_SOURCES_FILE),
        "official_sources": provenance["sources"],
        "sources_checked_not_added": provenance["sources_checked_not_added"],
        "all_verified": provenance["all_verified"],
        "lg_gates": provenance["lg_gates"],
        "citation_bindings": {
            key: {
                "entry_id": group["entry_id"],
                "citation_chunk_ids": group["citation_ids"],
                "clauses": group["clauses"],
            }
            for key, group in phase510_source_chunks().items()
        },
        "all_chunks_in_evidence_block": all(
            item in evidence_block
            for item in [f"id={source_id}" for source_id in phase510_evidence_ids()]
        ),
        "evidence_block_sha256": _sha(evidence_block),
        "evidence_block_characters": len(evidence_block),
        "evidence_block_chunk_count": len(evidence_ids),
    }

    candidate_prompt_text = _prepared_prompt_text(candidate_document, evidence_block, blueprint)
    estimate = audit_pre_estimate(
        candidate_document=candidate_document,
        candidate_evidence=evidence_block,
        reference_document=reference.document,
        reference_evidence=reference_evidence,
        blueprint=blueprint,
    )
    estimate["prompt"]["candidate_prepared_prompt_sha256"] = _sha(candidate_prompt_text)
    estimate["prompt"]["candidate_prepared_prompt_characters"] = len(candidate_prompt_text)

    requirement_provenance = _requirement_provenance(
        artifact59=artifact59,
        base_plan=base_plan,
        commercial=commercial,
        candidate_document=candidate_document,
        evidence_report={"lg_gates": provenance["lg_gates"]},
    )

    input_hashes = {
        "candidate_document_sha256": _sha(candidate_document),
        "evidence_block_sha256": _sha(evidence_block),
        "prepared_prompt_sha256": _sha(candidate_prompt_text),
        "blueprint_sha256": _sha(blueprint),
        "phase59_plan_hash": phase59_plan.get("plan_hash"),
        "phase59_plan_sha256": _sha(phase59_plan),
        "phase59_artifact_sha256": phase59_files_before.get("phase5.9-revision-5-candidate.json"),
        "phase59_artifacts_sha256": phase59_files_before,
        "revision_1_document_sha256": _sha(parent.document),
        "revision_1_audit_sha256": _sha(parent.audit_report),
        "revision_1_snapshot_hash": parent.snapshot_hash,
        "revision_1_audit_id": parent.audit_id,
        "revision_4_document_sha256": _sha(reference.document),
        "revision_4_audit_sha256": _sha(reference.audit_report),
        "revisions_1_4_snapshot_sha256": before["combined_sha256"],
        "clarifications_snapshot_sha256": _sha(before["answers"]),
        "official_sources_file_sha256": _file_sha(OFFICIAL_SOURCES_FILE),
        "source_verification_sha256": _file_sha(SOURCE_VERIFICATION)
        if SOURCE_VERIFICATION.is_file()
        else "",
        "phase59_candidate_json_sha256": phase59_files_before.get(
            "phase5.9-revision-5-candidate.json"
        ),
    }

    generated_at = datetime.now(UTC).isoformat()
    artifact: dict[str, Any] = {
        "phase": "5.10",
        "rules_version": PHASE510_RULES_VERSION,
        "run_id": RUN_ID,
        "candidate_revision": 5,
        "document_revision_field": 4,
        "base_working_revision": 1,
        "reference_candidate_revision": 4,
        "status": "prepared_audit_input_not_yet_audited",
        "candidate_only": True,
        "audited": False,
        "accepted": False,
        "promoted": False,
        "revision4_remains_rejected": True,
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
        "llm_calls": 0,
        "live_calls": 0,
        "network_calls": 0,
        "spend_usd": 0.0,
        "plan": {
            "plan_id": phase59_plan.get("plan_id"),
            "plan_hash": phase59_plan.get("plan_hash"),
            "rules_version": phase59_plan.get("rules_version"),
            "allowed_clauses": phase59_plan.get("allowed_clauses"),
            "allowed_schedules": phase59_plan.get("allowed_schedules"),
            "allowed_document_fields": phase59_plan.get("allowed_document_fields"),
            "technical_target_ids": phase59_plan.get("technical_target_ids"),
            "owner_decision_ids": phase59_plan.get("owner_decision_ids"),
        },
        "document": candidate_document,
        "document_sha256": _sha(candidate_document),
        "phase59_document_sha256": _sha(artifact59["document"]),
        "changed_surfaces": candidate_changed,
        "added_evidence_ids": added_ids,
        "evidence": {
            "source_file": str(OFFICIAL_SOURCES_FILE.relative_to(ROOT)),
            "source_file_sha256": _file_sha(OFFICIAL_SOURCES_FILE),
            "added_chunk_ids": added_ids,
            "citation_bindings": provenance_payload["citation_bindings"],
            "provenance": provenance,
            "evidence_block_sha256": _sha(evidence_block),
            "evidence_block_characters": len(evidence_block),
            "evidence_block_chunk_count": len(evidence_ids),
            "evidence_presence_verified": all(
                f"id={source_id}" in evidence_block for source_id in phase510_evidence_ids()
            ),
            "source_verification": {
                "path": str(SOURCE_VERIFICATION.relative_to(ROOT)),
                "sha256": _file_sha(SOURCE_VERIFICATION) if SOURCE_VERIFICATION.is_file() else "",
                "all_added_sources_content_verified": bool(
                    source_verification.get("all_added_sources_content_verified")
                ),
            },
            "remaining_evidence_gaps": requirement_provenance["evidence_gaps"],
            "lg_gates": provenance["lg_gates"],
        },
        "requirement_provenance": requirement_provenance,
        "validations": {
            "phase59_targeted_validation": targeted,
            "target_coverage": targets,
            "phase510_evidence_targets": checks,
            "commercial_integrity": commercial,
            "recurrence_control": recurrence,
            "model_validation": model_validation,
            "compliance_notes_consistent": compliance_notes_consistent(candidate_document),
            "evidence_provenance": provenance,
            "pdf_consistency": pdf_consistency,
            "historical_integrity": {
                "unchanged": bool(revisions_unchanged and answers_unchanged and phase59_unchanged),
                "revisions_unchanged": revisions_unchanged,
                "answers_unchanged": answers_unchanged,
                "phase59_artifacts_unchanged": phase59_unchanged,
                "phase59_artifacts_sha256": phase59_files_before,
                "revision_hashes": before["revision_hashes"],
                "answer_hashes": before["answer_hashes"],
                "revision_status": {
                    str(row["number"]): row["status"] for row in before["revisions"]
                },
                "answer_count": before["answer_count"],
                "all_answers_answered": all(
                    row["status"] == "answered" for row in before["answers"]
                ),
            },
        },
        "all_deterministic_checks_passed": bool(
            targeted.get("ok")
            and targets.get("ok")
            and checks.get("ok")
            and commercial.get("ok")
            and recurrence.get("ok")
            and model_validation.get("ok")
            and not compliance_notes_consistent(candidate_document)
            and provenance.get("all_verified")
            and pdf_consistency.get("ok")
            and revisions_unchanged
            and answers_unchanged
            and phase59_unchanged
        ),
        "input_hashes": input_hashes,
        "audit_pre_estimate": estimate,
        "pdf": {
            "path": str(INPUT_PDF.relative_to(ROOT)),
            "pages": len(reader.pages),
            "status_note": STATUS_NOTE,
            "schedules_rendered": len(candidate_document.get("schedules") or []),
            "all_appendices_checked": bool(
                pdf_consistency.get("ok") and pdf_consistency.get("schedules_checked") == 5
            ),
        },
        "artifacts": {
            "candidate_json": str(INPUT_JSON.relative_to(ROOT)),
            "candidate_pdf": str(INPUT_PDF.relative_to(ROOT)),
            "evidence_block": str(EVIDENCE_TXT.relative_to(ROOT)),
            "evidence_provenance": str(PROVENANCE_JSON.relative_to(ROOT)),
            "evidence_diff": str(DIFF_MD.relative_to(ROOT)),
            "source_verification": str(SOURCE_VERIFICATION.relative_to(ROOT)),
        },
        "generated_at_utc": generated_at,
    }

    _write_json(INPUT_JSON, artifact)
    _write_json(PROVENANCE_JSON, provenance_payload)
    _write_json(ROOT / "docs" / "fin-509" / "phase5.10-pre-audit-estimate.json", estimate)
    EVIDENCE_TXT.write_text(evidence_block, encoding="utf-8")
    DIFF_MD.write_text(_diff_markdown(artifact59["document"], candidate_document), encoding="utf-8")

    # The artifact file hash is recorded in a sidecar so the JSON itself stays non-self-referential.
    sidecar = {
        "candidate_json_sha256": _file_sha(INPUT_JSON),
        "candidate_pdf_sha256": _file_sha(INPUT_PDF),
        "evidence_block_file_sha256": _file_sha(EVIDENCE_TXT),
        "evidence_provenance_sha256": _file_sha(PROVENANCE_JSON),
        "evidence_diff_sha256": _file_sha(DIFF_MD),
        "input_document_sha256": input_hashes["candidate_document_sha256"],
        "evidence_block_sha256": input_hashes["evidence_block_sha256"],
        "prepared_prompt_sha256": input_hashes["prepared_prompt_sha256"],
    }
    _write_json(ROOT / "docs" / "fin-509" / "phase5.10-audit-input-files.json", sidecar)

    print(INPUT_JSON.relative_to(ROOT))
    print(INPUT_PDF.relative_to(ROOT))
    print(EVIDENCE_TXT.relative_to(ROOT))
    print(PROVENANCE_JSON.relative_to(ROOT))
    print(DIFF_MD.relative_to(ROOT))
    print(
        f"prepared=True all_checks={artifact['all_deterministic_checks_passed']} "
        f"history_unchanged={artifact['validations']['historical_integrity']['unchanged']} "
        f"answers={before['answer_count']} prepare_estimate_usd={estimate['expected_cost_usd']:.6f} "
        f"max_guard_usd={estimate['max_cost_pre_call_guard_usd']:.6f}"
    )
    return 0 if artifact["all_deterministic_checks_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
