#!/usr/bin/env python3
"""Prepare the Phase 5.12A Revision 7 candidate offline.

Builds Revision 7 deterministically from the carried Revision 6 content on the
working Revision 1 lineage, applies owner decisions A1 to A8, rewrites the
clause/schedule/structured surfaces, validates the commercial and legal-gate
surfaces, renders the PDF with all six appendices and writes the candidate
artifacts.  It makes no model, network or store call and inserts no revision row.
"""

from __future__ import annotations

import argparse
import copy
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
from sowsprint.review.pdf_consistency import verify_pdf_consistency  # noqa: E402
from sowsprint.review.phase511 import blueprint_sha  # noqa: E402
from sowsprint.review.phase512a import (  # noqa: E402
    BLUEPRINT_BASELINE_SHA256,
    BLUEPRINT_ID,
    BLUEPRINT_PREVIOUS_SHA256,
    BLUEPRINT_VERSION,
    CANDIDATE_DOCUMENT_REVISION,
    CANDIDATE_REVISION,
    PHASE512A_RECORD_VERSION,
    PHASE512A_RULES_VERSION,
    TARGET_REVISION,
    blueprint_identity_phase512a,
    build_revision7_document,
    commercial_integrity_report_phase512a,
    owner_decision_payload_phase512a,
    recurrence_control_report_phase512a,
    validate_blueprint_change_phase512a,
    validate_phase512a_document,
)

RUN_ID = "run-0627ffc6a2ac"
DOCS = ROOT / "docs" / "fin-509"
RUNS_DB = ROOT / "data" / "runs.db"
CLARIFICATIONS_DB = ROOT / "data" / "clarifications.db"
REV6_INPUT = DOCS / "phase5.11-revision-6-audit2-input.json"
REV6_BLUEPRINT = DOCS / "phase5.11-blueprint.json"
PHASE511_FINAL = DOCS / "phase5.11-final-state.json"
BLUEPRINT_BASELINE_FILE = ROOT / "data" / "artifacts" / RUN_ID / "backlog.json"

OUT_CANDIDATE = DOCS / "phase5.12a-revision-7-candidate.json"
OUT_PDF = DOCS / "phase5.12a-revision-7-candidate.pdf"
OUT_BLUEPRINT = DOCS / "phase5.12a-blueprint-v1.2.json"
OUT_OWNER_JSON = DOCS / "phase5.12a-owner-decisions.json"
OUT_OWNER_MD = DOCS / "phase5.12a-owner-decisions.md"
OUT_DIFF = DOCS / "phase5.12a-revision-7-diff.md"
OUT_COMMERCIAL = DOCS / "phase5.12a-commercial-integrity.json"
OUT_FINDINGS = DOCS / "phase5.12a-findings-matrix.md"
OUT_FINAL = DOCS / "phase5.12a-final-state.json"
OUT_HASHES = DOCS / "phase5.12a-artifact-hashes.json"

STATUS_NOTE = (
    "REVISION 7 CANDIDATE — PHASE 5.12A DETERMINISTIC PREPARATION — NOT AUDITED — "
    "NOT ACCEPTED — NOT WORKING — NOT FOR PUBLICATION · Working revision remains Revision 1"
)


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


def _write_json(path: pathlib.Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _protected_docs() -> dict[str, str]:
    files: dict[str, str] = {}
    for path in sorted(DOCS.iterdir()):
        if not path.is_file():
            continue
        if path.name.startswith("phase5.12a") or path.name.startswith("scenario-b"):
            continue
        files[path.name] = _file_sha(path)
    return files


def historical_snapshot() -> dict[str, Any]:
    revisions = _read_rows(
        RUNS_DB,
        "SELECT * FROM revisions WHERE run_id = ? AND number BETWEEN 1 AND 6 ORDER BY number",
        (RUN_ID,),
    )
    revision_7 = _read_rows(
        RUNS_DB,
        "SELECT * FROM revisions WHERE run_id = ? AND number = 7",
        (RUN_ID,),
    )
    run = _read_rows(RUNS_DB, "SELECT * FROM runs WHERE run_id = ?", (RUN_ID,))
    answers = _read_rows(
        CLARIFICATIONS_DB,
        "SELECT * FROM clarification_requests WHERE run_id = ? ORDER BY request_id",
        (RUN_ID,),
    )
    return {
        "revisions": revisions,
        "answers": answers,
        "run": run,
        "revision_hashes": {str(row["number"]): _sha(row) for row in revisions},
        "answer_hashes": {row["request_id"]: _sha(row) for row in answers},
        "run_row_sha256": _sha(run[0]) if run else None,
        "revision_count": len(revisions),
        "answer_count": len(answers),
        "revision_7_row_absent": len(revision_7) == 0,
        "revision_1_document_sha256": _sha(
            json.loads(revisions[0]["document"]) if revisions else None
        ),
        "revision_6_document_sha256": _sha(
            json.loads(revisions[-1]["document"]) if revisions else None
        ),
        "combined_sha256": _sha(
            {"revisions": revisions, "answers": answers, "run": run}
        ),
    }


def _clause_map(document: dict[str, Any]) -> dict[str, str]:
    return {
        str(clause.get("number")): str(clause.get("body") or "")
        for clause in document.get("clauses") or []
        if isinstance(clause, dict)
    }


def _schedule_map(document: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(item.get("schedule") or item.get("id") or ""): item
        for item in document.get("schedules") or []
        if isinstance(item, dict)
    }


def _unified(before: str, after: str, fromfile: str, tofile: str) -> str:
    lines = difflib.unified_diff(
        before.splitlines(),
        after.splitlines(),
        fromfile=fromfile,
        tofile=tofile,
        lineterm="",
    )
    return "\n".join(lines)


def _pretty(value: object) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False)


def _document_diff(
    before: dict[str, Any], after: dict[str, Any], before_label: str, after_label: str
) -> list[str]:
    lines = [f"## {before_label} → {after_label}", ""]
    lines += ["### Clauses", "", "| Clause | Change |", "|---|---|"]
    before_clauses = _clause_map(before)
    after_clauses = _clause_map(after)
    changed_clauses: list[str] = []
    for number in sorted(set(before_clauses) | set(after_clauses), key=lambda n: int(n)):
        old = before_clauses.get(number, "")
        new = after_clauses.get(number, "")
        changed = old != new
        if changed:
            changed_clauses.append(number)
        lines.append(
            f"| {number} | {'added' if not old else ('removed' if not new else ('changed' if changed else 'unchanged'))} |"
        )
    lines += ["", f"Changed clauses: {', '.join(changed_clauses) or 'none'}", ""]
    for number in changed_clauses:
        lines += [
            f"### Clause {number}",
            "",
            "```diff",
            _unified(
                before_clauses.get(number, ""),
                after_clauses.get(number, ""),
                f"{before_label} clause {number}",
                f"{after_label} clause {number}",
            ),
            "```",
            "",
        ]

    excluded = {"clauses", "schedules"}
    lines += ["### Structured fields and metadata", "", "| Field | Change |", "|---|---|"]
    changed_fields: list[str] = []
    for key in sorted(set(before) | set(after)):
        if key in excluded:
            continue
        if before.get(key) != after.get(key):
            changed_fields.append(key)
            lines.append(f"| {key} | changed |")
        else:
            lines.append(f"| {key} | unchanged |")
    lines.append("")
    for key in changed_fields:
        old = before.get(key)
        new = after.get(key)
        old_text = old if isinstance(old, str) else _pretty(old)
        new_text = new if isinstance(new, str) else _pretty(new)
        lines += [
            f"### Field `{key}`",
            "",
            "```diff",
            _unified(old_text or "", new_text or "", f"{before_label} {key}", f"{after_label} {key}"),
            "```",
            "",
        ]

    lines += ["### Attached schedules", "", "| Schedule | Change |", "|---|---|"]
    before_schedules = _schedule_map(before)
    after_schedules = _schedule_map(after)
    changed_schedules: list[str] = []
    for identifier in sorted(
        set(before_schedules) | set(after_schedules), key=lambda n: int(n) if n.isdigit() else n
    ):
        old = before_schedules.get(identifier)
        new = after_schedules.get(identifier)
        if old == new:
            change = "unchanged"
        elif old is None:
            change = "added"
        elif new is None:
            change = "removed"
        else:
            change = "changed"
        if change != "unchanged":
            changed_schedules.append(identifier)
        lines.append(f"| Schedule {identifier} | {change} |")
    lines += ["", f"Changed schedules: {', '.join(changed_schedules) or 'none'}", ""]
    for identifier in changed_schedules:
        old = before_schedules.get(identifier)
        new = after_schedules.get(identifier)
        lines += [
            f"### Schedule {identifier}",
            "",
            "```diff",
            _unified(
                _pretty(old) if old is not None else "",
                _pretty(new) if new is not None else "",
                f"{before_label} Schedule {identifier}",
                f"{after_label} Schedule {identifier}",
            ),
            "```",
            "",
        ]
    return lines


def _diff_markdown(
    rev1: dict[str, Any],
    rev6: dict[str, Any],
    candidate: dict[str, Any],
    previous_blueprint: dict[str, Any],
    blueprint: dict[str, Any],
) -> str:
    lines = [
        "# Phase 5.12A — Revision 7 diffs",
        "",
        "This file contains the full comparison Revision 1 → Revision 7 and Revision 6 → Revision 7, "
        "including every changed clause, structured field, metadata field and attached schedule. "
        "Revisions 1 to 6 remain unchanged; Revision 7 is a candidate only.",
        "",
        f"- Revision 1 document SHA-256: `{_sha(rev1)}`",
        f"- Revision 6 document SHA-256: `{_sha(rev6)}`",
        f"- Revision 7 candidate document SHA-256: `{_sha(candidate)}`",
        f"- Blueprint v1.1 SHA-256: `{blueprint_sha(previous_blueprint)}`",
        f"- Blueprint v1.2 SHA-256: `{blueprint_sha(blueprint)}`",
        "",
    ]
    lines += _document_diff(rev1, candidate, "Revision 1", "Revision 7")
    lines += _document_diff(rev6, candidate, "Revision 6", "Revision 7")
    lines += [
        "## Blueprint v1.1 → v1.2",
        "",
        "Version history preserves both earlier versions and their SHA-256 values. The structural diff "
        "below shows every changed path.",
        "",
        "```diff",
        _unified(
            _pretty(previous_blueprint),
            _pretty(blueprint),
            "Blueprint v1.1",
            "Blueprint v1.2",
        ),
        "```",
        "",
    ]
    return "\n".join(lines)


def _owner_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# Phase 5.12A — owner decisions A1 to A8 for the synthetic SOW scenario",
        "",
        "**Synthetic demonstration policy — not real legal advice.** These are versioned records that refine "
        "the stated customer answers and prior owner decisions. They do not determine any real contract, do not "
        "confirm legal applicability and do not replace qualified legal advice. No Customer approval, DPO "
        "confirmation, Compliance Lead sign-off or legal sign-off is simulated. All previous decisions remain "
        "valid.",
        "",
        f"Run `{RUN_ID}` · record version `{payload['record_version']}` · working **Revision 1** · "
        f"Revision 7 candidate prepared offline · **$0 additional spend in this file.**",
        "",
        "| ID | Topic | Refines answers / decisions | Findings refined | Status |",
        "|---|---|---|---|---|",
    ]
    for item in payload["decisions"]:
        refines = ", ".join(
            [*item.get("refines_answers", []), *item.get("refines_owner_decisions", [])]
        ) or "—"
        findings = ", ".join(item.get("refines_findings", [])) or "—"
        lines.append(
            f"| {item['id']} | {item['title']} | {refines} | {findings} | {item['status']} |"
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
        "## Blueprint identity and history",
        "",
        f"- Identifier: `{payload['blueprint']['blueprint_id']}`",
        f"- Version: `{payload['blueprint']['blueprint_version']}`",
        f"- SHA-256: `{payload['blueprint']['blueprint_sha256']}`",
        f"- Previous version: `{payload['blueprint']['previous_blueprint_version']}` "
        f"(`{payload['blueprint']['previous_blueprint_sha256']}`)",
        f"- Baseline version: `{payload['blueprint']['baseline_blueprint_version']}` "
        f"(`{payload['blueprint']['baseline_blueprint_sha256']}`)",
        "",
    ]
    for entry in payload["blueprint_version_history"]:
        lines.append(
            f"- Version {entry['version']} — `{entry['sha256']}` — {entry['recorded_in']} — {entry['status']}"
        )
    lines += ["", "## Legal separation", ""]
    for gate in payload["legal_separation"]["gates"]:
        lines.append(f"- {gate}")
    lines += ["", "## Legal gates still open", ""]
    for gate in payload["legal_gates"]:
        lines.append(f"- **{gate['id']} — {gate['requirement']}** ({gate['status']}): {gate['detail']}")
    lines += [
        "",
        "## Commercial protections",
        "",
        f"- Total contract value: EUR {payload['commercial_integrity']['total_eur']:,}",
        f"- Six payments (EUR): {payload['commercial_integrity']['payment_amounts_eur']}",
        f"- Percentages: {payload['commercial_integrity']['payment_percentages']} (100%)",
        f"- Liability caps (EUR): {payload['commercial_integrity']['liability_caps_eur']}",
        f"- Success report fee: EUR {payload['commercial_integrity']['success_report_fee_eur']:,}; "
        f"components: {payload['commercial_integrity']['success_report_components_eur']}",
        "- Total and six-payment schedule unchanged: yes",
        "",
        "External writes: 0. No model, network or paid call was made while creating this record.",
        "",
    ]
    return "\n".join(lines)


def _findings_markdown(artifact: dict[str, Any]) -> str:
    owner = artifact["owner_decisions_payload"]
    lines = [
        "# Phase 5.12A — findings and commercial-integrity matrix",
        "",
        "**Synthetic demonstration policy — not real legal advice.** Revision 7 is a candidate only: not audited "
        "by a paid call, not accepted, not working and not published.",
        "",
        f"Run `{RUN_ID}` · Blueprint `{artifact['blueprint_identity']['blueprint_id']}` version "
        f"`{artifact['blueprint_identity']['blueprint_version']}` · document SHA-256 "
        f"`{artifact['document_sha256']}`",
        "",
        "## Owner decision coverage A1 to A8",
        "",
        "| ID | Decision | Status |",
        "|---|---|---|",
    ]
    for item in owner["decisions"]:
        lines.append(f"| {item['id']} | {item['title']} | {item['status']} |")
    lines += [
        "",
        "## Phase 5.11 findings and open decisions",
        "",
        "| ID | Source | Decision | Treatment | Status |",
        "|---|---|---|---|---|",
    ]
    for item in owner["findings_matrix"]:
        lines.append(
            f"| {item['id']} | {item['source']} | {item['decision']} | {item['treatment']} | {item['status']} |"
        )
    lines += [
        "",
        "## Commercial integrity checks",
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
    ]
    for item in artifact["validations"]["commercial_integrity"]["checks"]:
        lines.append(
            f"| {item['name']} | {'PASS' if item['ok'] else 'FAIL'} | {item['detail']} |"
        )
    lines += [
        "",
        "## Previously fixed defects (recurrence controls)",
        "",
        "| Control | Result | Detail |",
        "|---|---|---|",
    ]
    for item in artifact["validations"]["recurrence_control"]["probes"]:
        lines.append(
            f"| {item['requirement']} | {'PASS' if item['ok'] else 'FAIL'} | {item['detail']} |"
        )
    lines += [
        "",
        "## Legal gates (not closed, not simulated)",
        "",
    ]
    for gate in owner["legal_gates"]:
        lines.append(f"- **{gate['id']} — {gate['requirement']}** ({gate['status']}): {gate['detail']}")
    lines += [
        "",
        "## Result",
        "",
        f"All Phase 5.12A deterministic checks passed: **{artifact['all_deterministic_checks_passed']}**. "
        "Revision 7 remains a candidate; Revision 1 remains the working revision.",
        "",
    ]
    return "\n".join(lines)


def _check_historical_consistency(
    artifact: dict[str, Any], before: dict[str, Any], after: dict[str, Any]
) -> dict[str, Any]:
    return {
        "unchanged": (
            before["revision_hashes"] == after["revision_hashes"]
            and before["answer_hashes"] == after["answer_hashes"]
            and before["run_row_sha256"] == after["run_row_sha256"]
            and before["revision_7_row_absent"]
            and after["revision_7_row_absent"]
        ),
        "revisions_1_6_unchanged": before["revision_hashes"] == after["revision_hashes"],
        "answers_unchanged": before["answer_hashes"] == after["answer_hashes"],
        "run_row_unchanged": before["run_row_sha256"] == after["run_row_sha256"],
        "revision_7_row_absent_before_and_after": before["revision_7_row_absent"]
        and after["revision_7_row_absent"],
        "historical_artifacts_unchanged": before["protected_artifacts"]
        == after["protected_artifacts"],
        "revision_hashes": before["revision_hashes"],
        "answer_hashes": before["answer_hashes"],
        "run_row_sha256": before["run_row_sha256"],
        "protected_artifacts_sha256": before["protected_artifacts"],
        "revision_count": before["revision_count"],
        "answer_count": before["answer_count"],
        "all_answers_answered": all(row["status"] == "answered" for row in before["answers"]),
        "working_revision_expected": 1,
        "candidate_persisted": False,
    }


def _prepare() -> int:
    historical_before = historical_snapshot()
    historical_before["protected_artifacts"] = _protected_docs()

    rev6_input = json.loads(REV6_INPUT.read_text(encoding="utf-8"))
    rev6_blueprint_file = json.loads(REV6_BLUEPRINT.read_text(encoding="utf-8"))
    previous_blueprint = rev6_blueprint_file["payload"]
    phase511_final = json.loads(PHASE511_FINAL.read_text(encoding="utf-8"))
    baseline_blueprint = json.loads(BLUEPRINT_BASELINE_FILE.read_text(encoding="utf-8"))
    if rev6_input.get("phase") != "5.11":
        raise ValueError("the carried Revision 6 input artifact is missing")
    if rev6_input.get("document_sha256") != _sha(rev6_input.get("document")):
        raise ValueError("the carried Revision 6 input document hash does not match")
    if phase511_final.get("working_revision") != 1 or phase511_final.get("final_status") != "rejected":
        raise ValueError("Phase 5.11 final state does not leave Revision 1 working and Revision 6 rejected")
    if blueprint_sha(previous_blueprint) != BLUEPRINT_PREVIOUS_SHA256:
        raise ValueError("the carried Blueprint is not the expected v1.1 content")
    if blueprint_sha(baseline_blueprint) != BLUEPRINT_BASELINE_SHA256:
        raise ValueError("the baseline Blueprint file does not have the expected v1.0 hash")

    if historical_before["revision_count"] != 6 or not historical_before["revision_7_row_absent"]:
        raise ValueError("expected revisions 1 to 6 and no Revision 7 row")
    if historical_before["revision_6_document_sha256"] != rev6_input["document_sha256"]:
        raise ValueError("the Revision 6 database row does not match the carried audit input")
    expected_rev1 = rev6_input.get("input_hashes", {}).get("revision_1_document_sha256")
    if expected_rev1 and historical_before["revision_1_document_sha256"] != expected_rev1:
        raise ValueError("the working Revision 1 document hash changed")

    candidate, blueprint = build_revision7_document(
        rev6_input["document"], previous_blueprint=previous_blueprint
    )
    revision_1 = json.loads(
        _read_rows(
            RUNS_DB,
            "SELECT document FROM revisions WHERE run_id = ? AND number = 1",
            (RUN_ID,),
        )[0]["document"]
    )
    model_validation: dict[str, Any]
    try:
        model = SOWDocument.model_validate(candidate)
        model_validation = {"ok": True, "errors": []}
    except Exception as exc:  # pragma: no cover
        model = None
        model_validation = {"ok": False, "errors": [str(exc)]}

    if model is not None:
        render_sow_pdf(model, OUT_PDF, status_note=STATUS_NOTE)
    reader = PdfReader(str(OUT_PDF))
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

    validation = validate_phase512a_document(
        parent_document=revision_1,
        rev6_document=rev6_input["document"],
        candidate_document=candidate,
        previous_blueprint=previous_blueprint,
        blueprint=blueprint,
    )
    recurrence = recurrence_control_report_phase512a(candidate)
    commercial = commercial_integrity_report_phase512a(revision_1, candidate)
    blueprint_change = validate_blueprint_change_phase512a(previous_blueprint, blueprint)
    historical_after = historical_snapshot()
    historical_after["protected_artifacts"] = _protected_docs()
    historical_integrity = _check_historical_consistency(
        candidate, historical_before, historical_after
    )

    all_ok = bool(
        validation.get("ok")
        and recurrence.get("ok")
        and commercial.get("ok")
        and blueprint_change.get("ok")
        and model_validation.get("ok")
        and pdf_consistency.get("ok")
        and six_appendices.get("ok")
        and historical_integrity.get("unchanged")
    )

    candidate_document_sha256 = _sha(candidate)
    owner_payload = owner_decision_payload_phase512a(blueprint)
    blueprint_artifact = {
        "record": "phase5.12a-blueprint-v1.2.json",
        "record_version": PHASE512A_RECORD_VERSION,
        "phase": "5.12A",
        "run_id": RUN_ID,
        "status": "candidate_artifact_not_accepted",
        "blueprint_id": BLUEPRINT_ID,
        "blueprint_version": BLUEPRINT_VERSION,
        "blueprint_sha256": blueprint_sha(blueprint),
        "previous_versions": [
            {
                "version": "1.0",
                "sha256": BLUEPRINT_BASELINE_SHA256,
                "recorded_in": "Phase 5.10 Technical Blueprint baseline",
                "artifact": "data/artifacts/run-0627ffc6a2ac/backlog.json",
            },
            {
                "version": "1.1",
                "sha256": BLUEPRINT_PREVIOUS_SHA256,
                "recorded_in": "Phase 5.11 Revision 6 Schedule 6",
                "artifact": "docs/fin-509/phase5.11-blueprint.json",
            },
        ],
        "change_history": copy.deepcopy(blueprint.get("change_history") or []),
        "canonicalization": (
            "SHA-256 of the canonical JSON blueprint (sorted keys, compact separators, acceptance criteria as "
            "given/when/then objects)."
        ),
        "payload": blueprint,
        "change_validation": blueprint_change,
    }

    artifact: dict[str, Any] = {
        "phase": "5.12A",
        "rules_version": PHASE512A_RULES_VERSION,
        "record_version": PHASE512A_RECORD_VERSION,
        "run_id": RUN_ID,
        "candidate_revision": CANDIDATE_REVISION,
        "document_revision_field": CANDIDATE_DOCUMENT_REVISION,
        "base_working_revision": TARGET_REVISION,
        "carried_reference_revision": 6,
        "status": "candidate_prepared_not_audited",
        "candidate_only": True,
        "audited": False,
        "accepted": False,
        "working": False,
        "promoted": False,
        "revisions_1_6_remain_unchanged": True,
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
        "llm_calls": 0,
        "live_calls": 0,
        "network_calls": 0,
        "paid_calls": 0,
        "spend_usd": 0.0,
        "document": candidate,
        "document_sha256": candidate_document_sha256,
        "blueprint": blueprint,
        "blueprint_identity": blueprint_identity_phase512a(blueprint),
        "blueprint_change": blueprint_change,
        "owner_decisions_payload": owner_payload,
        "decision_coverage": [
            {
                "id": item["id"],
                "title": item["title"],
                "status": item["status"],
                "commercial_change": item["commercial_change"],
            }
            for item in owner_payload["decisions"]
        ],
        "findings_matrix": [dict(item) for item in owner_payload["findings_matrix"]],
        "validations": {
            "phase512a_targets": validation,
            "recurrence_control": recurrence,
            "commercial_integrity": commercial,
            "blueprint_change": blueprint_change,
            "model_validation": model_validation,
            "pdf_consistency": pdf_consistency,
            "six_appendices": six_appendices,
            "historical_integrity": historical_integrity,
        },
        "all_deterministic_checks_passed": all_ok,
        "input_hashes": {
            "revision_1_document_sha256": _sha(revision_1),
            "revision_6_document_sha256": _sha(rev6_input["document"]),
            "revision_6_audit_sha256": _sha(
                json.loads(
                    _read_rows(
                        RUNS_DB,
                        "SELECT * FROM revisions WHERE run_id = ? AND number = 6",
                        (RUN_ID,),
                    )[0]["audit_report"]
                )
            ),
            "phase511_revision_6_input_sha256": _file_sha(REV6_INPUT),
            "phase511_blueprint_file_sha256": _file_sha(REV6_BLUEPRINT),
            "phase511_blueprint_payload_sha256": blueprint_sha(previous_blueprint),
            "phase511_final_state_sha256": _file_sha(PHASE511_FINAL),
            "baseline_blueprint_file_sha256": _file_sha(BLUEPRINT_BASELINE_FILE),
            "blueprint_v1_0_sha256": BLUEPRINT_BASELINE_SHA256,
            "blueprint_v1_1_sha256": BLUEPRINT_PREVIOUS_SHA256,
            "blueprint_v1_2_sha256": blueprint_sha(blueprint),
        },
        "pdf": {
            "path": str(OUT_PDF.relative_to(ROOT)),
            "pages": len(reader.pages),
            "sha256": _file_sha(OUT_PDF),
            "status_note": STATUS_NOTE,
            "schedules_rendered": len(candidate.get("schedules") or []),
            "all_appendices_checked": bool(six_appendices.get("ok")),
        },
        "artifacts": {
            "candidate_json": str(OUT_CANDIDATE.relative_to(ROOT)),
            "candidate_pdf": str(OUT_PDF.relative_to(ROOT)),
            "blueprint": str(OUT_BLUEPRINT.relative_to(ROOT)),
            "owner_decisions": str(OUT_OWNER_JSON.relative_to(ROOT)),
            "owner_decisions_markdown": str(OUT_OWNER_MD.relative_to(ROOT)),
            "diff": str(OUT_DIFF.relative_to(ROOT)),
            "commercial_integrity": str(OUT_COMMERCIAL.relative_to(ROOT)),
            "findings_matrix": str(OUT_FINDINGS.relative_to(ROOT)),
            "final_state": str(OUT_FINAL.relative_to(ROOT)),
        },
        "generated_at_utc": datetime.now(UTC).isoformat(),
    }

    _write_json(OUT_CANDIDATE, artifact)
    _write_json(OUT_BLUEPRINT, blueprint_artifact)
    _write_json(OUT_OWNER_JSON, owner_payload)
    OUT_OWNER_MD.write_text(_owner_markdown(owner_payload), encoding="utf-8")
    OUT_DIFF.write_text(
        _diff_markdown(
            revision_1,
            rev6_input["document"],
            candidate,
            previous_blueprint,
            blueprint,
        ),
        encoding="utf-8",
    )
    _write_json(OUT_COMMERCIAL, commercial)
    OUT_FINDINGS.write_text(_findings_markdown(artifact), encoding="utf-8")
    final_state = {
        "phase": "5.12A",
        "run_id": RUN_ID,
        "candidate_revision": CANDIDATE_REVISION,
        "final_status": "candidate_prepared_not_audited",
        "working_revision": 1,
        "revision_1_is_working": True,
        "candidate_persisted": False,
        "candidate_accepted": False,
        "revision_7_audited": False,
        "revision_7_working": False,
        "historical_revisions_1_6_unchanged": historical_integrity["revisions_1_6_unchanged"],
        "historical_artifacts_unchanged": historical_integrity["historical_artifacts_unchanged"],
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
        "budget": {
            "phase_5_12a_spend_usd": 0.0,
            "paid_calls": 0,
            "live_calls": 0,
            "network_calls": 0,
            "deterministic_preparation_cost_usd": 0.0,
        },
        "blueprint_identity": blueprint_identity_phase512a(blueprint),
        "blueprint_version_history": blueprint.get("version_history"),
        "blueprint_change_history": blueprint.get("change_history"),
        "pdf": artifact["pdf"],
        "document_sha256": candidate_document_sha256,
        "all_deterministic_checks_passed": all_ok,
        "artifacts": artifact["artifacts"],
        "created_at_utc": datetime.now(UTC).isoformat(),
    }
    _write_json(OUT_FINAL, final_state)

    print(OUT_CANDIDATE.relative_to(ROOT))
    print(OUT_PDF.relative_to(ROOT))
    print(OUT_BLUEPRINT.relative_to(ROOT))
    print(OUT_OWNER_JSON.relative_to(ROOT))
    print(OUT_DIFF.relative_to(ROOT))
    print(OUT_COMMERCIAL.relative_to(ROOT))
    print(OUT_FINDINGS.relative_to(ROOT))
    print(OUT_FINAL.relative_to(ROOT))
    print(
        f"prepared=True all_checks={all_ok} pages={len(reader.pages)} "
        f"schedules={len(candidate.get('schedules') or [])} "
        f"rev7_doc_sha={candidate_document_sha256[:12]} "
        f"blueprint_sha={blueprint_sha(blueprint)[:12]} "
        f"history_unchanged={historical_integrity['unchanged']}"
    )
    return 0 if all_ok else 2


def _finalize() -> int:
    artifact = json.loads(OUT_CANDIDATE.read_text(encoding="utf-8"))
    historical = artifact["validations"]["historical_integrity"]
    revision_hashes = {
        str(row["number"]): _sha(row)
        for row in _read_rows(
            RUNS_DB,
            "SELECT * FROM revisions WHERE run_id = ? AND number BETWEEN 1 AND 6 ORDER BY number",
            (RUN_ID,),
        )
    }
    answer_hashes = {
        row["request_id"]: _sha(row)
        for row in _read_rows(
            CLARIFICATIONS_DB,
            "SELECT * FROM clarification_requests WHERE run_id = ? ORDER BY request_id",
            (RUN_ID,),
        )
    }
    run_rows = _read_rows(RUNS_DB, "SELECT * FROM runs WHERE run_id = ?", (RUN_ID,))
    revision_7 = _read_rows(
        RUNS_DB, "SELECT * FROM revisions WHERE run_id = ? AND number = 7", (RUN_ID,)
    )
    protected = _protected_docs()
    checks = {
        "revision_hashes_unchanged": revision_hashes == historical["revision_hashes"],
        "answer_hashes_unchanged": answer_hashes == historical["answer_hashes"],
        "run_row_unchanged": bool(run_rows)
        and _sha(run_rows[0]) == historical["run_row_sha256"],
        "revision_7_row_absent": not revision_7,
        "historical_artifacts_unchanged": protected
        == historical["protected_artifacts_sha256"],
        "candidate_document_hash_matches": _sha(artifact["document"])
        == artifact["document_sha256"],
        "candidate_pdf_hash_matches": _file_sha(OUT_PDF) == artifact["pdf"]["sha256"],
        "candidate_blueprint_hash_matches": blueprint_sha(artifact["blueprint"])
        == artifact["blueprint_identity"]["blueprint_sha256"],
    }
    manifest = {
        "phase": "5.12A",
        "rules_version": PHASE512A_RULES_VERSION,
        "run_id": RUN_ID,
        "record_version": PHASE512A_RECORD_VERSION,
        "candidate_revision": CANDIDATE_REVISION,
        "status": "candidate_prepared_not_audited",
        "checks": checks,
        "all_checks_passed": all(checks.values()),
        "revision_1_to_6_hashes": revision_hashes,
        "answer_hashes": answer_hashes,
        "run_row_sha256": historical["run_row_sha256"],
        "artifacts_sha256": {},
        "generated_at_utc": datetime.now(UTC).isoformat(),
    }
    for path in sorted(DOCS.glob("phase5.12a-*")):
        if not path.is_file() or path.name == OUT_HASHES.name:
            continue
        manifest["artifacts_sha256"][path.name] = _file_sha(path)
    _write_json(OUT_HASHES, manifest)
    print(OUT_HASHES.relative_to(ROOT))
    print(f"checks={checks}")
    print(f"artifacts_hashed={len(manifest['artifacts_sha256'])}")
    return 0 if manifest["all_checks_passed"] else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force",
        action="store_true",
        help="overwrite the Phase 5.12A candidate artifacts (never historical revision artifacts)",
    )
    parser.add_argument(
        "--finalize",
        action="store_true",
        help="verify historical state and write the final artifact hash manifest",
    )
    args = parser.parse_args(argv)
    if args.finalize:
        return _finalize()
    if OUT_CANDIDATE.exists() and not args.force:
        print(
            f"Refusing to overwrite {OUT_CANDIDATE.relative_to(ROOT)} without --force.",
            file=sys.stderr,
        )
        return 2
    return _prepare()


if __name__ == "__main__":
    raise SystemExit(main())
