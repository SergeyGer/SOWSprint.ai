#!/usr/bin/env python3
"""Prepare the Phase 5.11 Revision 6 audit input offline.

Builds Revision 6 deterministically from the preserved Revision 5 candidate
content on the working Revision 1 lineage, applies the nine Phase 5.11A owner
decisions, attaches the full Technical Blueprint as Schedule 6, validates every
commercial, legal-gate and regression surface, renders the PDF and writes the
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

from sowsprint.agents import ScopingSession  # noqa: E402
from sowsprint.agents.nodes import _required_clause_headings, _snapshot  # noqa: E402
from sowsprint.agents.prompts import build_critic_messages  # noqa: E402
from sowsprint.config import EmbeddingProvider, Settings, VectorBackend  # noqa: E402
from sowsprint.export.sow_pdf import render_sow_pdf  # noqa: E402
from sowsprint.llm.base import schema_hint, system  # noqa: E402
from sowsprint.models import CritiqueReport, SOWDocument  # noqa: E402
from sowsprint.review.evidence510 import verify_phase510_sources  # noqa: E402
from sowsprint.review.pdf_consistency import verify_pdf_consistency  # noqa: E402
from sowsprint.review.phase511 import (  # noqa: E402
    PHASE511_RULES_VERSION,
    build_revision6_document,
    commercial_integrity_report_phase511,
    owner_decision_payload,
    recurrence_control_report_phase511,
    validate_blueprint_change,
    validate_phase511_document,
)
from sowsprint.storage.store import RunStore  # noqa: E402
from sowsprint.telemetry.pricing import SHADOW_PRICE, lookup  # noqa: E402
from sowsprint.telemetry.tracker import estimate_tokens  # noqa: E402

RUN_ID = "run-0627ffc6a2ac"
DOCS = ROOT / "docs" / "fin-509"
PHASE510_INPUT = DOCS / "phase5.10-revision-5-audited-input.json"
PHASE510_RESULT = DOCS / "phase5.10-audit-result.json"
PHASE510_FINAL = DOCS / "phase5.10-final-state.json"
BLUEPRINT_BASELINE = ROOT / "data" / "artifacts" / RUN_ID / "backlog.json"
INPUT_JSON = DOCS / "phase5.11-revision-6-audited-input.json"
INPUT_PDF = DOCS / "phase5.11-revision-6-audited-input.pdf"
EVIDENCE_TXT = DOCS / "phase5.11-evidence-block.txt"
BLUEPRINT_JSON = DOCS / "phase5.11-blueprint.json"
OWNER_JSON = DOCS / "phase5.11-owner-decisions.json"
OWNER_MD = DOCS / "phase5.11-owner-decisions.md"
DIFF_MD = DOCS / "phase5.11-revision-6-diff.md"
ESTIMATE_JSON = DOCS / "phase5.11-pre-audit-estimate.json"
SIDECAR_JSON = DOCS / "phase5.11-audit-input-files.json"
BUDGET_JSON = DOCS / "phase5.11-budget.json"
STATUS_NOTE = (
    "REVISION 6 AUDIT INPUT — PREPARED FOR AUDIT — NOT YET AUDITED — NOT APPROVED — "
    "NOT FOR PUBLICATION · Working revision remains Revision 1"
)
CRITIC_MODEL = "gpt-6.1-terra"
CRITIC_MAX_TOKENS = 12_000
PHASE511_CAP_USD = 3.0
APPROVED_BUDGET_USD = 24.0
PRIOR_SPENT_USD = 13.621777
REFERENCE_PROMPT_CHARACTERS = 197_066
REFERENCE_CRITIC_PROMPT_TOKENS = 42_320
REFERENCE_CRITIC_COMPLETION_TOKENS = 2_440
PROTECTED_GLOBS = (
    "phase5.5-customer-answers.json",
    "phase5.6-customer-answers.json",
    "phase5.7-customer-answers.json",
    "phase5.8-customer-answers.json",
    "phase5.9-*",
    "phase5.10-*",
)


class _DummyPipeline:
    auto_ingest = False
    is_indexed = False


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


def _protected_files() -> dict[str, str]:
    files: dict[str, str] = {}
    for pattern in PROTECTED_GLOBS:
        for path in sorted(DOCS.glob(pattern)):
            if path.is_file():
                files[path.name] = _file_sha(path)
    return files


def historical_snapshot() -> dict[str, Any]:
    revisions = _read_rows(
        ROOT / "data" / "runs.db",
        "SELECT * FROM revisions WHERE run_id = ? AND number BETWEEN 1 AND 5 ORDER BY number",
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


def _write_json(path: pathlib.Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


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


def pre_audit_estimate(
    *, candidate_prompt_text: str, spent_usd: float = 0.0
) -> dict[str, Any]:
    raw_tokens = estimate_tokens(candidate_prompt_text) + 256
    calibrated_tokens = round(
        REFERENCE_CRITIC_PROMPT_TOKENS
        * len(candidate_prompt_text)
        / max(1, REFERENCE_PROMPT_CHARACTERS)
    )
    price = lookup(CRITIC_MODEL)
    actual_max = price.cost(calibrated_tokens, CRITIC_MAX_TOKENS)
    guard_max = max(
        price.cost(raw_tokens, CRITIC_MAX_TOKENS),
        SHADOW_PRICE.cost(raw_tokens, CRITIC_MAX_TOKENS),
    )
    expected = price.cost(calibrated_tokens, REFERENCE_CRITIC_COMPLETION_TOKENS)
    remaining_phase = round(PHASE511_CAP_USD - spent_usd, 6)
    remaining_total = round(APPROVED_BUDGET_USD - PRIOR_SPENT_USD - spent_usd, 6)
    return {
        "rules_version": "5.11-pre-audit-estimate-1",
        "scope": "one fresh full Critic audit of prepared Revision 6; no Legal or citation-repair call",
        "live_call_made": False,
        "model": CRITIC_MODEL,
        "provider": price.provider,
        "price_book_usd_per_mtok": {
            "input": price.input_per_mtok,
            "output": price.output_per_mtok,
            "cached_input": price.cached_input_per_mtok,
        },
        "price_note": "Price book unchanged from Phase 5.10; OpenAI base rate $1/$5 per 1M tokens.",
        "prompt": {
            "reference_prompt_characters": REFERENCE_PROMPT_CHARACTERS,
            "candidate_prompt_characters": len(candidate_prompt_text),
            "raw_estimator_prompt_tokens": raw_tokens,
            "calibrated_prompt_tokens": calibrated_tokens,
            "anchor_actual_prompt_tokens": REFERENCE_CRITIC_PROMPT_TOKENS,
            "method": (
                "Candidate prompt characters are scaled by the saved actual Phase 5.10 Critic prompt token "
                "count; the prepared prompt includes the JSON-schema hint appended by the client."
            ),
        },
        "max_tokens": CRITIC_MAX_TOKENS,
        "expected_completion_tokens": REFERENCE_CRITIC_COMPLETION_TOKENS,
        "expected_cost_usd": round(expected, 6),
        "max_cost_actual_price_usd": round(actual_max, 6),
        "max_cost_pre_call_guard_usd": round(guard_max, 6),
        "budget": {
            "phase_5_11_cap_usd": PHASE511_CAP_USD,
            "phase_5_11_spent_usd": round(spent_usd, 6),
            "phase_5_11_remaining_usd": remaining_phase,
            "overall_approved_budget_usd": APPROVED_BUDGET_USD,
            "overall_prior_spent_usd": PRIOR_SPENT_USD,
            "overall_remaining_usd": remaining_total,
            "fits_phase_cap": bool(guard_max <= remaining_phase + 1e-9),
            "fits_overall_budget": bool(guard_max <= remaining_total + 1e-9),
        },
    }


def _diff_markdown(
    rev5: dict[str, Any], candidate: dict[str, Any], rev1: dict[str, Any]
) -> str:
    lines = [
        "# Phase 5.11 — Revision 6 diffs",
        "",
        "Two comparisons are shown: Revision 1 → Revision 6 (the working-lineage diff) and "
        "Revision 5 → Revision 6 (the selectively carried candidate diff). Revision 5 stays rejected; "
        "nothing in either historical document is modified.",
        "",
        "## Revision 1 → Revision 6 (clauses)",
        "",
        "| Clause | Change |",
        "|---|---|",
    ]
    for before, after in zip(
        rev1.get("clauses") or [], candidate.get("clauses") or [], strict=False
    ):
        if before.get("body") != after.get("body"):
            lines.append(f"| {after.get('number')} | changed |")
    lines += ["", "## Revision 5 → Revision 6 (clauses)", "", "| Clause | Change |", "|---|---|"]
    for before, after in zip(
        rev5.get("clauses") or [], candidate.get("clauses") or [], strict=False
    ):
        if before.get("body") != after.get("body"):
            lines.append(f"| {after.get('number')} | changed |")
    lines += [
        "",
        "## Revision 5 → Revision 6 (other surfaces)",
        "",
        "| Surface | Change |",
        "|---|---|",
    ]
    other_surfaces = [
        ("acceptance_process", "updated"),
        ("payment_schedule", "M1–M5 triggers updated; amounts/percentages/names/order unchanged"),
        ("compliance_notes", "synchronised with the owner decisions"),
        ("assumptions_and_dependencies", "governing-law, warranty, effective-date and Blueprint assumptions synchronised"),
        ("data_protection", "works-council, notification, DPO-approval and liability summaries synchronised"),
        ("intellectual_property", "liability summary synchronised"),
        ("termination", "pro-rata Blueprint reference synchronised"),
        ("acceptance_process", "all mandatory Acceptance Criteria plus Definition of Done"),
        ("effective_date", "null until the last signature; relative-week basis recorded"),
        ("blueprint_id/version/sha256", "stable Schedule 6 identity added"),
        ("schedules", "Schedule 6 Table added; Schedules 1 and 5 synchronised"),
    ]
    seen: set[str] = set()
    for surface, detail in other_surfaces:
        if surface in seen:
            continue
        seen.add(surface)
        unchanged = rev5.get(surface) == candidate.get(surface) if not surface.startswith(
            ("payment", "effective", "blueprint", "schedules", "acceptance")
        ) else False
        if surface in {"payment_schedule", "acceptance_process", "schedules", "effective_date"}:
            unchanged = False
        lines.append(f"| {surface} | {'unchanged' if unchanged else detail} |")
    lines += [
        "",
        "## Schedule 6 — Technical Blueprint",
        "",
        "The full Blueprint was added as Schedule 6 with stable identifier "
        f"{candidate.get('blueprint_id')}, version {candidate.get('blueprint_version')} and SHA-256 "
        f"{candidate.get('blueprint_sha256')}. It carries {sum(len(e['stories']) for m in candidate['schedules'][5]['milestones'] for e in m['epics'])} stories, "
        f"{candidate['schedules'][5]['estimated_total_points']} story points, dependencies, Acceptance Criteria, "
        "non-functional requirements and the Definition of Done.",
        "",
        "## Clause 6 acceptance text",
        "",
        "```diff",
    ]
    before = next(c for c in rev5["clauses"] if c["number"] == "6")["body"].splitlines()
    after = next(c for c in candidate["clauses"] if c["number"] == "6")["body"].splitlines()
    lines.extend(
        difflib.unified_diff(before, after, fromfile="Revision 5 clause 6", tofile="Revision 6 clause 6", lineterm="")
    )
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


def _owner_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# Phase 5.11A — owner decisions for the synthetic SOW scenario",
        "",
        "**Synthetic demonstration policy — not real legal advice.** These are new versioned records that refine "
        "the Phase 5.9 owner decisions and the stated customer answers. They do not determine any real contract, "
        "do not confirm legal applicability and do not replace qualified legal advice. No Customer approval or "
        "legal sign-off is simulated. All previous decisions remain valid.",
        "",
        f"Run `{RUN_ID}` · record version `{payload['record_version']}` · "
        f"working **Revision 1** · Revision 6 candidate prepared offline · **$0 additional spend in this file.**",
        "",
        "| ID | Topic | Refines | Status |",
        "|---|---|---|---|",
    ]
    for item in payload["decisions"]:
        refines = ", ".join(
            [*item.get("refines_answers", []), *item.get("refines_owner_decisions", [])]
        ) or "—"
        lines.append(
            f"| {item['id']} | {item['title']} | {refines} | {item['status']} |"
        )
    lines += ["", "## Decision details", ""]
    for item in payload["decisions"]:
        lines += [
            f"### {item['id']} — {item['title']}",
            "",
            item["decision"],
            "",
            f"- **Implementation:** {item['implementation']}",
            f"- **Legal gate:** {item['legal_gate']}",
            f"- **Commercial change:** {'yes' if item['commercial_change'] else 'no'}",
            "",
        ]
    lines += [
        "## Blueprint identity",
        "",
        f"- Identifier: `{payload['blueprint']['blueprint_id']}`",
        f"- Version: `{payload['blueprint']['blueprint_version']}`",
        f"- SHA-256: `{payload['blueprint']['blueprint_sha256']}`",
        f"- Phase 5.10 baseline version: `{payload['blueprint']['baseline_blueprint_version']}` "
        f"(`{payload['blueprint']['baseline_blueprint_sha256']}`)",
        "",
        "## Legal gates still open",
        "",
    ]
    for gate in payload["legal_gates"]:
        lines.append(f"- **{gate['id']} — {gate['requirement']}** ({gate['status']}): {gate['detail']}")
    lines += ["", "External writes: 0. No model or network call was made while creating this record.", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force",
        action="store_true",
        help="overwrite the Phase 5.11 candidate artifacts (never historical revision artifacts)",
    )
    args = parser.parse_args(argv)
    if INPUT_JSON.exists() and not args.force:
        print(f"Refusing to overwrite {INPUT_JSON.relative_to(ROOT)} without --force.", file=sys.stderr)
        return 2

    before = historical_snapshot()
    protected_before = _protected_files()
    phase510 = json.loads(PHASE510_INPUT.read_text(encoding="utf-8"))
    phase510_result = json.loads(PHASE510_RESULT.read_text(encoding="utf-8"))
    phase510_final = json.loads(PHASE510_FINAL.read_text(encoding="utf-8"))
    if (
        phase510.get("phase") != "5.10"
        or phase510_result.get("phase") != "5.10"
        or phase510_result.get("input_document_sha256") != phase510.get("document_sha256")
    ):
        raise ValueError("Phase 5.10 audited input/result artifacts are missing or inconsistent")

    store = RunStore.from_url(f"sqlite:///{ROOT / 'data' / 'runs.db'}")
    parent = store.get_revision(RUN_ID, 1)
    rev5 = store.get_revision(RUN_ID, 5)
    rev4 = store.get_revision(RUN_ID, 4)
    if parent is None or rev5 is None or rev4 is None:
        raise RuntimeError("expected Revision 1, 4 and 5 rows")
    if rev5.status != "rejected" or phase510_final.get("working_revision") != 1:
        raise ValueError("Revision 5 must remain rejected and Revision 1 must remain working")
    if rev5.document != phase510.get("document"):
        raise ValueError("Revision 5 row does not match the audited input document")
    if _sha(parent.document) != phase510.get("input_hashes", {}).get("revision_1_document_sha256"):
        raise ValueError("Revision 1 document hash changed")

    baseline_blueprint = json.loads(BLUEPRINT_BASELINE.read_text(encoding="utf-8"))
    candidate, blueprint = build_revision6_document(
        rev5.document, baseline_blueprint=baseline_blueprint
    )
    candidate["generated_at"] = datetime.now(UTC).isoformat()
    blueprint_change = validate_blueprint_change(baseline_blueprint, blueprint)
    evidence_block = __import__(
        "sowsprint.review.evidence59", fromlist=["build_evidence_block"]
    ).build_evidence_block(candidate.get("retrieved_evidence_ids") or [])
    source_verification = verify_phase510_sources(evidence_block)

    validation = validate_phase511_document(
        parent_document=parent.document,
        rev5_document=rev5.document,
        candidate_document=candidate,
        baseline_blueprint=baseline_blueprint,
        blueprint=blueprint,
    )
    recurrence = recurrence_control_report_phase511(candidate)
    commercial = commercial_integrity_report_phase511(parent.document, candidate)
    model_validation: dict[str, Any]
    try:
        model = SOWDocument.model_validate(candidate)
        model_validation = {"ok": True, "errors": []}
    except Exception as exc:  # pragma: no cover
        model = None
        model_validation = {"ok": False, "errors": [str(exc)]}

    if model is not None:
        render_sow_pdf(model, INPUT_PDF, status_note=STATUS_NOTE)
    reader = PdfReader(str(INPUT_PDF))
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    expected_schedules = tuple(f"Schedule {number}" for number in range(1, 7))
    pdf_consistency = verify_pdf_consistency(
        candidate,
        pdf_text,
        require_all_schedules=True,
        expected_schedules=expected_schedules,
    )
    schedule_ids = [
        str(item.get("schedule") or item.get("id") or "") for item in candidate.get("schedules") or []
    ]
    six_appendices = {
        "ok": schedule_ids == ["1", "2", "3", "4", "5", "6"]
        and pdf_consistency.get("schedules_checked") == 6
        and all(f"Schedule {i}" in pdf_text for i in range(1, 7)),
        "schedule_ids": schedule_ids,
        "schedules_checked": pdf_consistency.get("schedules_checked"),
    }

    # Snapshot/audit lineage that the controlled audit must reproduce.
    settings = Settings(
        dry_run_integrations=True,
        vector_backend=VectorBackend.MEMORY,
        embedding_provider=EmbeddingProvider.HASH,
        log_json=False,
    )
    session = ScopingSession.restore(
        RUN_ID,
        settings=settings,
        session_id=f"phase511-prepare-{datetime.now(UTC).timestamp():.0f}",
        pipeline=_DummyPipeline(),
    )
    state = dict(session.state)
    state["draft_sow"] = candidate
    state["blueprint"] = blueprint
    snapshot = _snapshot(state)

    candidate_prompt_text = _prepared_prompt_text(candidate, evidence_block, blueprint)
    estimate = pre_audit_estimate(candidate_prompt_text=candidate_prompt_text)

    after = historical_snapshot()
    protected_after = _protected_files()
    historical_unchanged = (
        before["revision_hashes"] == after["revision_hashes"]
        and before["answer_hashes"] == after["answer_hashes"]
        and protected_before == protected_after
    )

    validations = {
        "phase511_targets": validation,
        "recurrence_control": recurrence,
        "commercial_integrity": commercial,
        "model_validation": model_validation,
        "evidence_provenance": source_verification,
        "pdf_consistency": pdf_consistency,
        "six_appendices": six_appendices,
        "blueprint_change": blueprint_change,
        "phase59_legacy_targets": validation.get(
            "phase511_targets", {}
        ).get("checks"),
        "historical_integrity": {
            "unchanged": bool(historical_unchanged),
            "revisions_1_5_unchanged": before["revision_hashes"] == after["revision_hashes"],
            "answers_unchanged": before["answer_hashes"] == after["answer_hashes"],
            "phase5_9_5_10_artifacts_unchanged": protected_before == protected_after,
            "revision_hashes": before["revision_hashes"],
            "answer_hashes": before["answer_hashes"],
            "revision_count": before["revision_count"],
            "answer_count": before["answer_count"],
            "all_answers_answered": all(row["status"] == "answered" for row in before["answers"]),
            "phase5_10_artifacts_sha256": protected_before,
        },
    }
    all_ok = bool(
        validation.get("ok")
        and recurrence.get("ok")
        and commercial.get("ok")
        and model_validation.get("ok")
        and source_verification.get("all_verified")
        and pdf_consistency.get("ok")
        and six_appendices.get("ok")
        and historical_unchanged
        and estimate["budget"]["fits_phase_cap"]
        and estimate["budget"]["fits_overall_budget"]
    )

    input_hashes = {
        "candidate_document_sha256": _sha(candidate),
        "evidence_block_sha256": _sha(evidence_block),
        "prepared_prompt_sha256": _sha(candidate_prompt_text),
        "blueprint_sha256": _sha(blueprint),
        "phase510_artifact_sha256": _file_sha(PHASE510_INPUT),
        "phase510_audit_sha256": _file_sha(PHASE510_RESULT),
        "phase510_final_state_sha256": _file_sha(PHASE510_FINAL),
        "revision_1_document_sha256": _sha(parent.document),
        "revision_1_audit_sha256": _sha(parent.audit_report),
        "revision_1_snapshot_hash": parent.snapshot_hash,
        "revision_1_audit_id": parent.audit_id,
        "revision_5_document_sha256": _sha(rev5.document),
        "revision_5_audit_sha256": _sha(rev5.audit_report),
        "revision_4_document_sha256": _sha(rev4.document),
        "revisions_1_5_snapshot_sha256": before["combined_sha256"],
        "clarifications_snapshot_sha256": _sha(before["answers"]),
        "official_blueprint_baseline_file_sha256": _file_sha(BLUEPRINT_BASELINE),
    }

    artifact: dict[str, Any] = {
        "phase": "5.11",
        "rules_version": PHASE511_RULES_VERSION,
        "run_id": RUN_ID,
        "candidate_revision": 6,
        "document_revision_field": 5,
        "base_working_revision": 1,
        "carried_reference_revision": 5,
        "status": "prepared_audit_input_not_yet_audited",
        "candidate_only": True,
        "audited": False,
        "accepted": False,
        "promoted": False,
        "revision_5_remains_rejected": True,
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
        "llm_calls": 0,
        "live_calls": 0,
        "network_calls": 0,
        "spend_usd": 0.0,
        "document": candidate,
        "document_sha256": _sha(candidate),
        "blueprint": blueprint,
        "blueprint_identity": {
            key: candidate[key]
            for key in ("blueprint_id", "blueprint_version", "blueprint_sha256")
        },
        "blueprint_change": blueprint_change,
        "evidence": {
            "evidence_block_sha256": _sha(evidence_block),
            "evidence_block_characters": len(evidence_block),
            "evidence_block_chunk_count": len(candidate.get("retrieved_evidence_ids") or []),
            "source_verification": source_verification,
            "added_evidence_ids": [],
            "note": "Evidence sources are unchanged from Phase 5.10; no new legal source was added in Phase 5.11.",
        },
        "validations": validations,
        "all_deterministic_checks_passed": all_ok,
        "input_hashes": input_hashes,
        "audit_pre_estimate": estimate,
        "prepared_snapshot": {
            "snapshot_hash": snapshot.digest,
            "audit_id": snapshot.audit_id,
            "parent_revision": 1,
            "parent_digest": parent.snapshot_hash,
            "parent_audit_id": parent.audit_id,
        },
        "pdf": {
            "path": str(INPUT_PDF.relative_to(ROOT)),
            "pages": len(reader.pages),
            "status_note": STATUS_NOTE,
            "schedules_rendered": len(candidate.get("schedules") or []),
            "all_appendices_checked": bool(six_appendices.get("ok")),
        },
        "artifacts": {
            "candidate_json": str(INPUT_JSON.relative_to(ROOT)),
            "candidate_pdf": str(INPUT_PDF.relative_to(ROOT)),
            "evidence_block": str(EVIDENCE_TXT.relative_to(ROOT)),
            "blueprint": str(BLUEPRINT_JSON.relative_to(ROOT)),
            "owner_decisions": str(OWNER_JSON.relative_to(ROOT)),
            "owner_decisions_markdown": str(OWNER_MD.relative_to(ROOT)),
            "diff": str(DIFF_MD.relative_to(ROOT)),
            "estimate": str(ESTIMATE_JSON.relative_to(ROOT)),
        },
        "generated_at_utc": datetime.now(UTC).isoformat(),
    }

    _write_json(INPUT_JSON, artifact)
    EVIDENCE_TXT.write_text(evidence_block, encoding="utf-8")
    _write_json(BLUEPRINT_JSON, {"payload": blueprint, "change_validation": blueprint_change})
    owner_payload = owner_decision_payload(blueprint)
    _write_json(OWNER_JSON, owner_payload)
    OWNER_MD.write_text(_owner_markdown(owner_payload), encoding="utf-8")
    DIFF_MD.write_text(_diff_markdown(rev5.document, candidate, parent.document), encoding="utf-8")
    _write_json(ESTIMATE_JSON, estimate)
    if not BUDGET_JSON.exists():
        _write_json(
            BUDGET_JSON,
            {
                "phase": "5.11",
                "rules_version": PHASE511_RULES_VERSION,
                "cap_usd": PHASE511_CAP_USD,
                "spent_usd": 0.0,
                "remaining_usd": PHASE511_CAP_USD,
                "prior_total_spent_usd": PRIOR_SPENT_USD,
                "prior_remaining_usd": round(APPROVED_BUDGET_USD - PRIOR_SPENT_USD, 6),
                "approved_budget_usd": APPROVED_BUDGET_USD,
                "attempts": [],
                "deterministic_preparation_cost_usd": 0.0,
            },
        )
    sidecar = {
        "candidate_json_sha256": _file_sha(INPUT_JSON),
        "candidate_pdf_sha256": _file_sha(INPUT_PDF),
        "evidence_block_file_sha256": _file_sha(EVIDENCE_TXT),
        "blueprint_file_sha256": _file_sha(BLUEPRINT_JSON),
        "owner_decisions_sha256": _file_sha(OWNER_JSON),
        "owner_decisions_markdown_sha256": _file_sha(OWNER_MD),
        "diff_sha256": _file_sha(DIFF_MD),
        "input_document_sha256": input_hashes["candidate_document_sha256"],
        "evidence_block_sha256": input_hashes["evidence_block_sha256"],
        "prepared_prompt_sha256": input_hashes["prepared_prompt_sha256"],
    }
    _write_json(SIDECAR_JSON, sidecar)

    print(INPUT_JSON.relative_to(ROOT))
    print(INPUT_PDF.relative_to(ROOT))
    print(BLUEPRINT_JSON.relative_to(ROOT))
    print(OWNER_JSON.relative_to(ROOT))
    print(DIFF_MD.relative_to(ROOT))
    print(
        f"prepared=True all_checks={all_ok} history_unchanged={historical_unchanged} "
        f"rev6_doc_sha={artifact['document_sha256'][:12]} blueprint_sha={candidate['blueprint_sha256'][:12]} "
        f"predict_expected_usd={estimate['expected_cost_usd']:.6f} "
        f"max_guard_usd={estimate['max_cost_pre_call_guard_usd']:.6f} "
        f"prompt_chars={len(candidate_prompt_text)}"
    )
    return 0 if all_ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
