#!/usr/bin/env python3
"""Prepare the separate configuration/budget/preflight for the pending B28 audit.

Offline only.  It does not call a model, make a network request, insert a live revision
row, grant an authorization, append to the audit trail, or modify a historical artifact.
The active v1.6.0 controlled-live configuration is left untouched and archived
byte-for-byte; the new v1.7.0 pending configuration is a separate, non-effective file.
"""

from __future__ import annotations

import contextlib
import copy
import hashlib
import json
import pathlib
import sqlite3
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import phase519_common as common  # noqa: E402

from sowsprint.agents.nodes import _snapshot  # noqa: E402
from sowsprint.review import scenario_b_b28 as b28  # noqa: E402
from sowsprint.review import scenario_b_correction as correction  # noqa: E402
from sowsprint.review import scenario_b_correction_preflight as preflight_mod  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review.scenario_b_fixtures import canonical_digest  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
ARCHIVE = FIXTURES / "archive"

ACTIVE_CONFIG = FIXTURES / "controlled-live-config.json"
ARCHIVED_V160 = ARCHIVE / "controlled-live-config-v1.6.0.json"
PENDING_CONFIG = FIXTURES / "controlled-live-config-v1.7.0-pending.json"
BUDGET_LEDGER = DOCS / "phase5.12b-budget.json"
CORRECTED_CANDIDATE = DOCS / "phase5.19-correction-revision-8-candidate.json"
CORRECTED_EVIDENCE = DOCS / "phase5.19-correction-evidence.txt"
CORRECTED_MATRIX = DOCS / "phase5.19-correction-semantic-support-matrix.json"
EVIDENCE_OVERLAY = DOCS / "phase5.19-correction-evidence-overlay.json"
OLD_CANDIDATE = DOCS / "phase5.18-revision-8-candidate.json"
BASE_CANDIDATE_SHA = "58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d"
PHASE519_PROTECTED_BASELINE = DOCS / "phase5.19-protected-baseline.json"
HISTORICAL_BASELINE = DOCS / "phase5.19-correction-historical-baseline.json"
FIXED = correction.FIXED_GENERATED_AT
PHASE = preflight_mod.PHASE
AUTH_ID = preflight_mod.AUTHORISATION_ID
SESSION_IDS = {
    1: "phase519-correction-live-1",
    2: "phase519-correction-live-2",
    3: "phase519-correction-live-3",
}
AUDIT_ATTEMPT = 8


def _read(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: pathlib.Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _binding(path: pathlib.Path) -> dict[str, Any]:
    return {"path": str(path.relative_to(ROOT)), "sha256": _sha(path)}


def _canonical(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


def _tree(root: pathlib.Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if path.is_file():
            digest.update(path.relative_to(root).as_posix().encode("utf-8"))
            digest.update(b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def _revision_rows(database: pathlib.Path) -> list[dict[str, Any]]:
    with sqlite3.connect(f"file:{database}?mode=ro", uri=True) as connection:
        connection.row_factory = sqlite3.Row
        rows = []
        for row in connection.execute("SELECT * FROM revisions ORDER BY number"):
            data = dict(row)
            for key in ("audit_report", "destinations", "artifacts", "document"):
                if key in data and isinstance(data[key], str) and data[key]:
                    with contextlib.suppress(Exception):
                        data[key] = json.loads(data[key])
            rows.append(data)
    return rows


def _historical_state() -> dict[str, Any]:
    audit_root = ROOT / "data" / "scenario_b_live" / "audit-trail" / "audits"
    snapshot: dict[str, Any] = {}
    for path in (
        OLD_CANDIDATE,
        DOCS / "phase5.18-revision-8-candidate.pdf",
        DOCS / "phase5.18-revision-8-word.docx",
        DOCS / "phase5.19-revision-8-rejected-candidate.pdf",
        DOCS / "phase5.19-revision-8-word.docx",
    ):
        snapshot[str(path.relative_to(ROOT))] = _sha(path)
    for directory in sorted(audit_root.iterdir()):
        if directory.name[:4] in {"0021", "0022", "0023", "0024", "0025", "0026"}:
            snapshot[f"tree:{directory.relative_to(ROOT)}"] = _tree(directory)
    scenario_rows = _revision_rows(ROOT / "data/scenario_b_live/runs.db")
    snapshot["scenario_b_live_revision_row_hashes"] = {
        str(row["number"]): _canonical(row) for row in scenario_rows
    }
    snapshot["scenario_b_live_revision_status"] = {
        str(row["number"]): str(row["status"]) for row in scenario_rows
    }
    with sqlite3.connect(
        f"file:{ROOT / 'data/scenario_b_live/runs.db'}?mode=ro", uri=True
    ) as connection:
        current = connection.execute(
            "SELECT current_version FROM runs WHERE run_id = ?",
            ("run-scenario-b-live-001",),
        ).fetchone()
    snapshot["scenario_b_live_run_current_version"] = int(current[0]) if current else None
    workspace_rows = _revision_rows(ROOT / "data/workspace-5.16d/real/runs.db")
    snapshot["workspace_revision_rows"] = [
        [int(row["number"]), str(row["status"])] for row in workspace_rows
    ]
    with sqlite3.connect(
        f"file:{ROOT / 'data/workspace-5.16d/real/runs.db'}?mode=ro", uri=True
    ) as connection:
        current = connection.execute(
            "SELECT current_version FROM runs WHERE run_id = ?",
            ("run-scenario-b-live-001",),
        ).fetchone()
    snapshot["workspace_current_version"] = int(current[0]) if current else None
    snapshot["db_sha256"] = {
        path: _sha(ROOT / path)
        for path in (
            "data/runs.db",
            "data/clarifications.db",
            "data/scenario_b_live/runs.db",
            "data/scenario_b_live/clarifications.db",
            "data/workspace-5.16d/real/runs.db",
        )
    }
    ledger = _read(BUDGET_LEDGER)
    snapshot["budget"] = {
        key: ledger.get(key)
        for key in (
            "approved_budget_usd",
            "cap_usd",
            "spent_usd",
            "remaining_usd",
            "total_approved_spent_usd",
            "total_approved_remaining_usd",
            "last_phase",
        )
    }
    snapshot["budget_attempts"] = len(ledger.get("attempts") or [])
    snapshot["budget_phase_authorisations"] = len(ledger.get("phase_authorisations") or [])
    snapshot["budget_attempts_sha256"] = _canonical(ledger.get("attempts") or [])
    snapshot["budget_phase_auth_sha256"] = _canonical(
        ledger.get("phase_authorisations") or []
    )
    return snapshot


def _verify_protected_historical_documents() -> dict[str, Any]:
    baseline = _read(PHASE519_PROTECTED_BASELINE)["historical_documents"]
    errors = []
    checked = 0
    for path, digest in baseline.items():
        if path == "docs/fin-509/phase5.12b-budget.json":
            continue
        checked += 1
        current = ROOT / path
        if not current.is_file():
            errors.append(f"missing historical file: {path}")
            continue
        if _sha(current) != digest:
            errors.append(f"changed historical file: {path}")
    return {
        "baseline": _binding(PHASE519_PROTECTED_BASELINE),
        "checked": checked,
        "budget_ledger_excluded_because_append_only": True,
        "errors": errors,
        "ok": not errors,
    }


def _historical_invariants(baseline: dict[str, Any]) -> dict[str, Any]:
    after = _historical_state()
    errors: list[str] = []
    for key, expected in baseline.items():
        if key in {"generated_at_utc", "budget_phase_authorisations", "budget_phase_auth_sha256"}:
            continue
        if key == "budget":
            if after.get(key) != expected:
                errors.append(f"budget totals changed: {expected} -> {after.get(key)}")
            continue
        if after.get(key) != expected:
            errors.append(f"{key} changed")
    current_ledger = _read(BUDGET_LEDGER)
    prior_auth = current_ledger.get("phase_authorisations") or []
    prior_count = int(baseline.get("budget_phase_authorisations") or 0)
    if len(prior_auth) < prior_count:
        errors.append("prior ledger phase authorisations were removed")
    elif _canonical(prior_auth[:prior_count]) != baseline.get("budget_phase_auth_sha256"):
        errors.append("prior ledger phase authorisations were modified")
    pending_record = [
        item
        for item in prior_auth
        if item.get("authorisation_id") == AUTH_ID
    ]
    if len(pending_record) != 1:
        errors.append("new pending ledger record is not exactly once")
    elif pending_record[0].get("status") != preflight_mod.PENDING_STATUS:
        errors.append("new ledger record is not pending")
    protected = _verify_protected_historical_documents()
    if not protected["ok"]:
        errors.extend(protected["errors"])
    return {
        "historical_baseline": _binding(HISTORICAL_BASELINE),
        "before": baseline,
        "after": after,
        "checks": {
            "old_candidate_files_unchanged": all(
                after.get(key) == baseline.get(key)
                for key in baseline
                if key.startswith("docs/fin-509/phase5.18") or key.startswith("docs/fin-509/phase5.19")
            ),
            "audits_0021_0026_unchanged": all(
                after.get(key) == baseline.get(key)
                for key in baseline
                if key.startswith("tree:data/scenario_b_live/audit-trail/audits/002")
            ),
            "live_revision_rows_1_to_8_unchanged": after[
                "scenario_b_live_revision_row_hashes"
            ]
            == baseline["scenario_b_live_revision_row_hashes"],
            "old_rev8_row_still_rejected": after["scenario_b_live_revision_status"].get("8")
            == "rejected",
            "workspace_still_pinned_to_revision_7": after["workspace_revision_rows"]
            == baseline["workspace_revision_rows"]
            and after["workspace_current_version"] == 7,
            "scenario_a_main_databases_unchanged": all(
                after["db_sha256"].get(path) == baseline["db_sha256"].get(path)
                for path in ("data/runs.db", "data/clarifications.db")
            ),
            "scenario_b_live_databases_unchanged": all(
                after["db_sha256"].get(path) == baseline["db_sha256"].get(path)
                for path in (
                    "data/scenario_b_live/runs.db",
                    "data/scenario_b_live/clarifications.db",
                )
            ),
            "budget_totals_unchanged": after["budget"] == baseline["budget"],
            "budget_attempts_unchanged": after["budget_attempts_sha256"]
            == baseline["budget_attempts_sha256"],
            "prior_phase_authorisations_preserved": _canonical(prior_auth[:prior_count])
            == baseline.get("budget_phase_auth_sha256"),
            "pending_ledger_record_added": len(pending_record) == 1
            and after["budget_phase_authorisations"] == prior_count + 1,
            "no_new_paid_spend": round(
                float(after["budget"]["total_approved_spent_usd"] or 0), 6
            )
            == 15.186967,
            "phase519_old_spend_preserved": round(
                sum(
                    float(item.get("spent_usd") or 0)
                    for item in current_ledger.get("attempts") or []
                    if item.get("phase") == "5.19"
                ),
                6,
            )
            == 0.087022,
            "phase519_protected_historical_documents_unchanged": protected["ok"],
        },
        "protected_phase519_documents": protected,
        "new_pending_ledger_record": pending_record[0] if pending_record else None,
        "errors": errors,
        "ok": not errors,
    }


def _build_pending_config(
    active: dict[str, Any],
    *,
    archive_binding: dict[str, Any],
    estimate: dict[str, Any],
    audit_plan: dict[str, Any],
    corrected_document_sha: str,
) -> dict[str, Any]:
    config = copy.deepcopy(active)
    config["live_config_version"] = preflight_mod.CONFIG_VERSION
    config["previous_live_config_version"] = preflight_mod.PREVIOUS_CONFIG_VERSION
    config["label"] = (
        "SYNTHETIC TEST FIXTURE — SCENARIO B CONTROLLED-LIVE CONFIGURATION v1.7.0 — "
        "CORRECTED REVISION 8 — PENDING OWNER AUTHORIZATION — TEST ONLY, ZERO EXTERNAL "
        "CALLS (INCLUDING READ-ONLY) OR WRITES"
    )
    config["stale_phase_5_12c_permissions_excluded"] = True
    historical = list(config.get("historical_authorisations") or [])
    historical.append(
        {
            "phase": "5.19",
            "authorisation_id": "SCENARIO-B-PHASE519-REV8-THREE-CRITIC-AUDITS",
            "status": "historical_completed_old_sha_rejected",
            "effective": False,
            "document_sha256": BASE_CANDIDATE_SHA,
            "spent_usd": 0.087022,
            "audits": [
                "0021-freeze-audit-f2d51a2ab527fc2d",
                "0022-audit-f2d51a2ab527fc2d",
                "0023-freeze-audit-f2d51a2ab527fc2d",
                "0024-audit-f2d51a2ab527fc2d",
                "0025-freeze-audit-f2d51a2ab527fc2d",
                "0026-audit-f2d51a2ab527fc2d",
            ],
            "archive": archive_binding,
            "note": (
                "Historical Phase 5.19 authorization is exhausted and effective=false. Its "
                "active config is archived unchanged; the old Revision 8 audits and live "
                "rejected row are preserved."
            ),
        }
    )
    config["historical_authorisations"] = historical
    config["live_authorisation"] = {
        "phase": PHASE,
        "authorisation_id": AUTH_ID,
        "authorisation_status": preflight_mod.PENDING_STATUS,
        "status": preflight_mod.PENDING_STATUS,
        "authorised_by": None,
        "authorised": False,
        "pending_owner_decision": True,
        "additional_cap_usd": preflight_mod.PHASE_CAP_USD,
        "proposed_cap_usd": preflight_mod.PHASE_CAP_USD,
        "approved_project_budget_usd": preflight_mod.APPROVED_BUDGET_USD,
        "prior_total_spent_usd": preflight_mod.PRIOR_TOTAL_SPENT_USD,
        "overall_remaining_usd": preflight_mod.OVERALL_REMAINING_USD,
        "planned_critic_calls": preflight_mod.CRITIC_CALLS,
        "critic_calls_authorised": 0,
        "primary_audits": preflight_mod.PRIMARY_AUDITS,
        "diagnostic_audits": preflight_mod.DIAGNOSTIC_AUDITS,
        "audit_group_id": audit_plan["audit_group_id"],
        "audit_plan": audit_plan,
        "document_sha256": corrected_document_sha,
        "old_document_sha256": BASE_CANDIDATE_SHA,
        "blueprint_version": preflight_mod.BLUEPRINT_VERSION,
        "blueprint_sha256": "02de7ade8a5bc250c18bba5dc72cf9267f540e6fc8ac1ee3771765500f5b3478",
        "commercial_record": preflight_mod.COMMERCIAL_RECORD,
        "legal_calls_authorised": 0,
        "full_regenerations_authorised": 0,
        "repair_cycles_authorised": 0,
        "additional_audits_authorised": 0,
        "retries_authorised": 0,
        "token_limit_increases_authorised": 0,
        "external_calls": 0,
        "external_read_calls": 0,
        "external_writes": 0,
        "integration_calls_authorised": 0,
        "dry_run_integrations": True,
        "publication": "not_allowed",
        "provisioning": "not_allowed",
        "human_approval": "not_automatic; a real Workspace decision is required",
        "unused_cap_remains_in_general_budget": True,
        "no_budget_increase": True,
        "carry_over_assumptions": False,
        "proposed_authorised_provider_calls": (
            "if owner-authorized: exactly three Critic calls (one primary, two diagnostics) "
            "on the corrected Revision 8; no Legal, repair, regeneration, retry or "
            "integration call"
        ),
        "cutoff": (
            "Corrected Revision 8 SHA-256 must match exactly; historical old Revision 8 "
            "authorization is spent and cannot be reused."
        ),
        "stop_rules": [
            "input mismatch",
            "budget risk",
            "no progress",
            "repeated unresolved finding",
            "new commercial decision required",
        ],
    }
    config["allowance"] = {
        "full_generations": 0,
        "initial_full_audits": 0,
        "targeted_repair_cycles": 0,
        "additional_full_audits": 0,
        "second_full_regeneration_allowed": False,
        "targeted_repairs_only": False,
        "retries_authorised": 0,
        "legal_calls_authorised": 0,
        "critic_audits_authorised": 0,
        "primary_critic_audits": 0,
        "diagnostic_critic_audits": 0,
        "additional_audits_after_this_phase": 0,
        "full_regenerations_authorised": 0,
        "token_limit_increases_authorised": 0,
        "proposed_critic_audits": 3,
        "proposed_primary_critic_audits": 1,
        "proposed_diagnostic_critic_audits": 2,
    }
    guards = dict(config.get("guards") or {})
    guards.update(
        {
            "full_generation_disabled": True,
            "repair_disabled": True,
            "additional_audits_disabled": True,
            "retries_disabled": True,
            "legal_calls": 0,
            "external_calls": 0,
            "external_read_calls": 0,
            "external_jira_notion_writes": 0,
            "authorization_pending_blocks_paid_calls": True,
            "corrected_candidate_only": True,
            "live_row_insertion_disallowed": True,
        }
    )
    config["guards"] = guards
    config["approved_inputs"] = {
        **dict(config.get("approved_inputs") or {}),
        "commercial_record": preflight_mod.COMMERCIAL_RECORD,
    }
    run = dict(config.get("run") or {})
    run.update(
        {
            "session_id": SESSION_IDS[1],
            "live_row_insertion_allowed": False,
            "corrected_candidate_only": True,
            "note": (
                "The corrected Revision 8 candidate is prepared only. No live revision row is "
                "inserted; the Workspace remains pinned to Revision 7. Historical Revision 1-8 "
                "rows and audits are immutable."
            ),
        }
    )
    config["run"] = run
    config["b28_correction"] = {
        "finding_id": "B28",
        "document_sha256": corrected_document_sha,
        "old_document_sha256": BASE_CANDIDATE_SHA,
        "corrected_candidate": _binding(CORRECTED_CANDIDATE),
        "corrected_evidence": _binding(CORRECTED_EVIDENCE),
        "corrected_semantic_support_matrix": _binding(CORRECTED_MATRIX),
        "evidence_overlay": _binding(EVIDENCE_OVERLAY),
        "historical_inputs_preserved": True,
        "active_legacy_evidence_sha256": json.loads(
            EVIDENCE_OVERLAY.read_text(encoding="utf-8")
        )["active_evidence"]["sha256"],
        "projected_worst_case_per_call_usd": estimate["worst_case_usd"],
        "projected_worst_case_total_usd": estimate["worst_case_total_usd"],
        "audit_group_id": audit_plan["audit_group_id"],
        "old_phase_5_19": {
            "authorisation_id": "SCENARIO-B-PHASE519-REV8-THREE-CRITIC-AUDITS",
            "document_sha256": BASE_CANDIDATE_SHA,
            "spent_usd": 0.087022,
            "audits": [
                "0021-freeze-audit-f2d51a2ab527fc2d",
                "0022-audit-f2d51a2ab527fc2d",
                "0023-freeze-audit-f2d51a2ab527fc2d",
                "0024-audit-f2d51a2ab527fc2d",
                "0025-freeze-audit-f2d51a2ab527fc2d",
                "0026-audit-f2d51a2ab527fc2d",
            ],
        },
    }
    return config


def main() -> int:
    # 1. Archive the effective v1.6.0 file byte-for-byte; never modify the active file.
    active_bytes = ACTIVE_CONFIG.read_bytes()
    active = json.loads(active_bytes)
    if active.get("live_config_version") != "1.6.0":
        raise SystemExit("active config is not the expected historical v1.6.0 file")
    if ARCHIVED_V160.is_file() and ARCHIVED_V160.read_bytes() != active_bytes:
        raise SystemExit("archived v1.6.0 config differs; refusing to overwrite")
    ARCHIVED_V160.parent.mkdir(parents=True, exist_ok=True)
    if not ARCHIVED_V160.is_file():
        ARCHIVED_V160.write_bytes(active_bytes)
    if ARCHIVED_V160.read_bytes() != active_bytes:
        raise SystemExit("v1.6.0 archive is not byte-identical to the active config")

    candidate = _read(CORRECTED_CANDIDATE)
    corrected_evidence = CORRECTED_EVIDENCE.read_text(encoding="utf-8")
    corrected_sha = canonical_digest(candidate["document"])
    if corrected_sha != candidate["document_sha256"]:
        raise SystemExit("corrected candidate document digest mismatch")
    word_text = correction.read_docx_text(
        DOCS / "phase5.19-correction-revision-8-word.docx"
    )
    b28_check = b28.check_b28_history(
        candidate["document"],
        artifact=candidate,
        pdf_text=candidate["pdf"]["text"],
        word_text=word_text,
        evidence_text=corrected_evidence,
    )
    evidence_check = b28.check_b28_history(
        candidate["document"], evidence_text=corrected_evidence
    )
    if not b28_check["ok"] or not evidence_check["ok"]:
        raise SystemExit("corrected candidate or evidence failed the B28 check")

    inputs = sbl.load_live_inputs()
    prepared, _request = common.prepare_with_schema_and_request(
        inputs, candidate["document"], corrected_evidence
    )
    estimate = common.critic_estimate(
        prepared,
        phase_remaining=preflight_mod.PHASE_CAP_USD,
        overall_remaining=preflight_mod.OVERALL_REMAINING_USD,
    )
    if estimate["worst_case_total_usd"] > preflight_mod.PHASE_CAP_USD:
        raise SystemExit("projected worst case exceeds the USD 3.00 cap")
    state = common.build_state(
        inputs,
        candidate["document"],
        corrected_evidence,
        session_id=SESSION_IDS[1],
    )
    snapshot = _snapshot(state)
    audit_group_id = "audit-group-" + str(snapshot.digest)[:16]
    audit_plan = {
        "audit_group_id": audit_group_id,
        "audit_id": snapshot.audit_id,
        "snapshot_digest": snapshot.digest,
        "snapshot_version": snapshot.version,
        "plan_hash": snapshot.plan_hash,
        "destinations": list(snapshot.destinations),
        "primary_audit_ordinal": 1,
        "diagnostic_audit_ordinals": [2, 3],
        "roles_pre_assigned": [
            {"audit_ordinal": 1, "role": "primary"},
            {"audit_ordinal": 2, "role": "diagnostic"},
            {"audit_ordinal": 3, "role": "diagnostic"},
        ],
        "session_ids": {str(key): value for key, value in SESSION_IDS.items()},
        "audit_attempt": AUDIT_ATTEMPT,
        "preassigned_before_any_paid_call": True,
        "primary_audits": 1,
        "diagnostic_audits": 2,
    }

    # 2. Write the separate pending config; the effective active config stays v1.6.0.
    archive_binding = _binding(ARCHIVED_V160)
    pending_config = _build_pending_config(
        active,
        archive_binding=archive_binding,
        estimate=estimate,
        audit_plan=audit_plan,
        corrected_document_sha=corrected_sha,
    )
    active_sha_after = _sha(ACTIVE_CONFIG)
    if ACTIVE_CONFIG.read_bytes() != active_bytes:
        raise SystemExit("active v1.6.0 config changed while preparing v1.7.0")
    _write_json(PENDING_CONFIG, pending_config)
    config_preparation = {
        "phase": PHASE,
        "generated_at_utc": FIXED,
        "active_config": {
            **_binding(ACTIVE_CONFIG),
            "live_config_version": "1.6.0",
            "unchanged": True,
            "note": "Active v1.6.0 is preserved for historical Phase 5.19 reproducibility.",
        },
        "archived_previous_config": {
            **_binding(ARCHIVED_V160),
            "live_config_version": "1.6.0",
            "byte_identical_to_active_before_preparation": True,
        },
        "new_pending_config": {
            **_binding(PENDING_CONFIG),
            "live_config_version": "1.7.0",
            "status": preflight_mod.PENDING_STATUS,
            "effective": False,
            "note": "Separate file; must not be promoted until the owner authorizes the new SHA.",
        },
        "active_config_sha_before": hashlib.sha256(active_bytes).hexdigest(),
        "active_config_sha_after": active_sha_after,
        "previous_active_config_sha_preserved": archive_binding["sha256"],
        "corrected_candidate_document_sha256": corrected_sha,
        "audit_group_id": audit_group_id,
        "projected_worst_case_per_call_usd": estimate["worst_case_usd"],
        "projected_worst_case_total_usd": estimate["worst_case_total_usd"],
        "cap_usd": preflight_mod.PHASE_CAP_USD,
        "budget_increase": False,
        "notes": [
            "The old Phase 5.19 authorization remains historical and exhausted.",
            "The new config is pending owner decision and authorizes zero calls.",
        ],
    }
    _write_json(DOCS / "phase5.19-correction-config-preparation.json", config_preparation)

    # 3. Append the pending/unspent ledger record; never alter prior attempts or totals.
    ledger = _read(BUDGET_LEDGER)
    all_phase_auth = copy.deepcopy(ledger.get("phase_authorisations") or [])
    existing_pending = [
        item for item in all_phase_auth if item.get("authorisation_id") == AUTH_ID
    ]
    if len(existing_pending) > 1:
        raise SystemExit("duplicate pending correction authorization records exist")
    prior_phase_auth = [
        item for item in all_phase_auth if item.get("authorisation_id") != AUTH_ID
    ]
    pending_entry = {
        "phase": PHASE,
        "authorisation_id": AUTH_ID,
        "status": preflight_mod.PENDING_STATUS,
        "authorisation_status": preflight_mod.PENDING_STATUS,
        "authorised_by": None,
        "authorised": False,
        "pending_owner_decision": True,
        "additional_cap_usd": preflight_mod.PHASE_CAP_USD,
        "approved_project_budget_usd": preflight_mod.APPROVED_BUDGET_USD,
        "prior_total_spent_usd": preflight_mod.PRIOR_TOTAL_SPENT_USD,
        "overall_remaining_before_usd": preflight_mod.OVERALL_REMAINING_USD,
        "projected_worst_case_per_call_usd": estimate["worst_case_usd"],
        "projected_worst_case_total_usd": estimate["worst_case_total_usd"],
        "fits_phase_cap": estimate["fits_phase_cap"],
        "fits_overall_budget": estimate["fits_overall_budget"],
        "planned_critic_calls": preflight_mod.CRITIC_CALLS,
        "critic_calls_authorised": 0,
        "primary_audits": 1,
        "diagnostic_audits": 2,
        "audit_group_id": audit_group_id,
        "audit_plan": audit_plan,
        "document_sha256": corrected_sha,
        "old_document_sha256": BASE_CANDIDATE_SHA,
        "blueprint_version": preflight_mod.BLUEPRINT_VERSION,
        "blueprint_sha256": "02de7ade8a5bc250c18bba5dc72cf9267f540e6fc8ac1ee3771765500f5b3478",
        "commercial_record": preflight_mod.COMMERCIAL_RECORD,
        "legal_calls_authorised": 0,
        "full_regenerations_authorised": 0,
        "repair_cycles_authorised": 0,
        "additional_audits_authorised": 0,
        "retries_authorised": 0,
        "token_limit_increases_authorised": 0,
        "external_calls": 0,
        "external_read_calls": 0,
        "external_writes": 0,
        "integration_calls_authorised": 0,
        "dry_run_integrations": True,
        "publication": "not_allowed",
        "provisioning": "not_allowed",
        "human_approval": "not_automatic; a real Workspace decision is required",
        "unused_cap_remains_in_general_budget": True,
        "no_budget_increase": True,
        "carry_over_assumptions": False,
        "spent_usd": 0.0,
        "unspent": True,
        "recorded_at_utc": FIXED,
        "scope": (
            "Pending owner decision: corrected Revision 8 with new SHA-256; if authorized, "
            "exactly three Critic calls (1 primary, 2 diagnostics); zero Legal, repair, "
            "regeneration, retry, extra audit or integration calls."
        ),
        "stop_rules": [
            "input mismatch",
            "budget risk",
            "no progress",
            "repeated unresolved finding",
            "new commercial decision required",
        ],
        "old_phase_5_19_authorisation_id": "SCENARIO-B-PHASE519-REV8-THREE-CRITIC-AUDITS",
        "old_phase_5_19_spent_usd": 0.087022,
    }
    if existing_pending:
        pending_entry = existing_pending[0]
    else:
        ledger.setdefault("phase_authorisations", []).append(pending_entry)
        _write_json(BUDGET_LEDGER, ledger)
    if ledger.get("attempts") != common.read_json(BUDGET_LEDGER).get("attempts"):
        raise SystemExit("budget attempts changed while appending pending record")
    if _canonical(prior_phase_auth) != _canonical(
        common.read_json(BUDGET_LEDGER).get("phase_authorisations", [])[: len(prior_phase_auth)]
    ):
        raise SystemExit("prior phase authorisations changed while appending")
    if len(common.read_json(BUDGET_LEDGER).get("phase_authorisations") or []) != len(prior_phase_auth) + 1:
        raise SystemExit("pending ledger record is not present exactly once")

    budget_payload = {
        "phase": PHASE,
        "generated_at_utc": FIXED,
        "status": "PENDING_OWNER_AUTHORIZATION_UNSPENT",
        "old_phase_5_19": {
            "authorisation_id": "SCENARIO-B-PHASE519-REV8-THREE-CRITIC-AUDITS",
            "document_sha256": BASE_CANDIDATE_SHA,
            "spent_usd": 0.087022,
            "audits": [
                "0021-freeze-audit-f2d51a2ab527fc2d",
                "0022-audit-f2d51a2ab527fc2d",
                "0023-freeze-audit-f2d51a2ab527fc2d",
                "0024-audit-f2d51a2ab527fc2d",
                "0025-freeze-audit-f2d51a2ab527fc2d",
                "0026-audit-f2d51a2ab527fc2d",
            ],
            "total_spent_after_old_phase_usd": 15.186967,
            "remaining_after_old_phase_usd": 8.813033,
        },
        "new_pending_request": {
            "authorisation_id": AUTH_ID,
            "authorisation_status": preflight_mod.PENDING_STATUS,
            "document_sha256": corrected_sha,
            "audit_group_id": audit_group_id,
            "additional_cap_usd": preflight_mod.PHASE_CAP_USD,
            "projected_worst_case_per_call_usd": estimate["worst_case_usd"],
            "projected_worst_case_total_usd": estimate["worst_case_total_usd"],
            "fits_phase_cap": estimate["fits_phase_cap"],
            "fits_overall_budget": estimate["fits_overall_budget"],
            "spent_usd": 0.0,
            "unspent": True,
            "planned_critic_calls": 3,
            "critic_calls_authorised": 0,
            "legal_calls_authorised": 0,
            "full_regenerations_authorised": 0,
            "repair_cycles_authorised": 0,
            "additional_audits_authorised": 0,
            "retries_authorised": 0,
            "token_limit_increases_authorised": 0,
            "no_budget_increase": True,
            "carry_over_assumptions": False,
        },
        "budget_after_preparation": {
            "approved_budget_usd": 24.0,
            "total_approved_spent_usd": 15.186967,
            "total_approved_remaining_usd": 8.813033,
            "pending_unspent_cap_usd": 3.0,
            "remaining_not_reduced_until_spent": True,
            "fits_existing_overall_remaining": True,
        },
        "ledger": {
            **_binding(BUDGET_LEDGER),
            "prior_attempts_count": 14,
            "attempts_count_after": len(ledger.get("attempts") or []),
            "prior_phase_authorisations_count": len(prior_phase_auth),
            "phase_authorisations_count_after": len(ledger.get("phase_authorisations") or []),
            "pending_record_authorisation_id": AUTH_ID,
            "prior_attempts_preserved": True,
            "prior_phase_authorisations_preserved": True,
            "totals_unchanged": True,
        },
        "note": (
            "No budget increase and no carry-over assumptions. The $3.00 cap is a proposed "
            "pending allocation from the existing $8.813033 overall remaining; it is unspent "
            "and does not reduce the ledger until a paid call is actually made."
        ),
    }
    _write_json(DOCS / "phase5.19-correction-budget.json", budget_payload)

    # 4. Pending authorization record (not authorized).
    authorization_pending = {
        "phase": PHASE,
        "generated_at_utc": FIXED,
        "authorisation_id": AUTH_ID,
        "status": preflight_mod.PENDING_STATUS,
        "authorisation_status": preflight_mod.PENDING_STATUS,
        "authorised": False,
        "authorised_by": None,
        "pending_owner_decision": True,
        "owner_decision_required": True,
        "document_sha256": corrected_sha,
        "old_document_sha256": BASE_CANDIDATE_SHA,
        "candidate_binding": _binding(CORRECTED_CANDIDATE),
        "corrected_evidence": _binding(CORRECTED_EVIDENCE),
        "audit_group_id": audit_group_id,
        "audit_plan": audit_plan,
        "additional_cap_usd": preflight_mod.PHASE_CAP_USD,
        "cap_usd": preflight_mod.PHASE_CAP_USD,
        "approved_project_budget_usd": preflight_mod.APPROVED_BUDGET_USD,
        "prior_total_spent_usd": preflight_mod.PRIOR_TOTAL_SPENT_USD,
        "overall_remaining_before_usd": preflight_mod.OVERALL_REMAINING_USD,
        "projected_worst_case_per_call_usd": estimate["worst_case_usd"],
        "projected_worst_case_total_usd": estimate["worst_case_total_usd"],
        "fits_phase_cap": estimate["fits_phase_cap"],
        "fits_overall_budget": estimate["fits_overall_budget"],
        "planned_critic_calls": 3,
        "critic_calls_authorised": 0,
        "primary_audits": 1,
        "diagnostic_audits": 2,
        "legal_calls_authorised": 0,
        "full_regenerations_authorised": 0,
        "repair_cycles_authorised": 0,
        "additional_audits_authorised": 0,
        "retries_authorised": 0,
        "token_limit_increases_authorised": 0,
        "external_calls": 0,
        "external_read_calls": 0,
        "external_writes": 0,
        "integration_calls_authorised": 0,
        "dry_run_integrations": True,
        "publication": "not_allowed",
        "provisioning": "not_allowed",
        "spent_usd": 0.0,
        "unspent": True,
        "blueprint_version": preflight_mod.BLUEPRINT_VERSION,
        "blueprint_sha256": "02de7ade8a5bc250c18bba5dc72cf9267f540e6fc8ac1ee3771765500f5b3478",
        "commercial_record": preflight_mod.COMMERCIAL_RECORD,
        "budget_ledger_pending_record": {
            "path": str(BUDGET_LEDGER.relative_to(ROOT)),
            "sha256": _sha(BUDGET_LEDGER),
            "authorisation_id": AUTH_ID,
        },
        "owner_decisions_required": [
            {
                "id": "OD-B28-AUTHORIZATION",
                "status": "PENDING",
                "decision": "Authorize or decline the paid audit of the corrected Revision 8 SHA-256.",
                "detail": (
                    "Owner must independently verify the new corrected candidate SHA-256, "
                    "the corrected history table, the evidence overlay and the cap. Until a "
                    "separate record has status AUTHORIZED, matching this SHA and the "
                    "pre-assigned audit group, the live path is refused."
                ),
            },
            {
                "id": "OD-B28-REVISION-NUMBERING",
                "status": "OPEN",
                "decision": (
                    "Decide how the corrected SHA-256 is recorded against revision numbering: "
                    "record it against the existing Revision 8 row/audits only by an explicit "
                    "owner decision, or assign a new revision number."
                ),
                "detail": (
                    "The live Revision 8 row and audits 0021-0026 belong to the old rejected SHA "
                    "58982c82... and are historical. No live revision row has been inserted for "
                    "the corrected SHA."
                ),
            },
        ],
        "note": (
            "Prepared pending record. This is not authorization: it grants zero paid calls. "
            "No new revision row, audit entry, approval, publication or external write is made."
        ),
    }
    _write_json(DOCS / "phase5.19-correction-authorization-pending.json", authorization_pending)

    # 5. Historical invariants before/after and protected historical documents.
    baseline = _read(HISTORICAL_BASELINE)
    invariants = _historical_invariants(baseline)
    if not invariants["ok"]:
        raise SystemExit("historical invariants failed: " + "; ".join(invariants["errors"]))
    _write_json(DOCS / "phase5.19-correction-historical-invariants.json", invariants)

    # 6. Preflight: must block pending authorization while every other check is green.
    ledger_after = _read(BUDGET_LEDGER)
    preflight_result = preflight_mod.evaluate_preflight(
        config=pending_config,
        authorization=authorization_pending,
        ledger=ledger_after,
        candidate=candidate,
        candidate_document_sha256=corrected_sha,
        candidate_file_sha256=_sha(CORRECTED_CANDIDATE),
        corrected_evidence_sha256=_sha(CORRECTED_EVIDENCE),
        corrected_evidence_check=evidence_check,
        b28_check=b28_check,
        projected_worst_case_total_usd=estimate["worst_case_total_usd"],
        projected_worst_case_per_call_usd=estimate["worst_case_usd"],
        audit_group_id=audit_group_id,
        shown_digest=corrected_sha,
        historical_invariants_ok=invariants["ok"],
        expected_audit_group_id=audit_group_id,
    )
    if preflight_result["ready_for_live"] is not False:
        raise SystemExit("pending preflight unexpectedly became live-ready")
    if "AUTHORIZATION_PENDING" not in preflight_result["blocker_codes"]:
        raise SystemExit("pending preflight did not report AUTHORIZATION_PENDING")
    preflight_payload = {
        **preflight_result,
        "generated_at_utc": FIXED,
        "phase": PHASE,
        "audit_group_id": audit_group_id,
        "audit_plan": audit_plan,
        "projected_worst_case_per_call_usd": estimate["worst_case_usd"],
        "projected_worst_case_total_usd": estimate["worst_case_total_usd"],
        "config_binding": _binding(PENDING_CONFIG),
        "authorization_binding": _binding(
            DOCS / "phase5.19-correction-authorization-pending.json"
        ),
        "ledger_binding": _binding(BUDGET_LEDGER),
        "historical_invariants_binding": _binding(
            DOCS / "phase5.19-correction-historical-invariants.json"
        ),
        "b28_checks_binding": _binding(DOCS / "phase5.19-correction-b28-checks.json"),
        "budget": {
            "additional_cap_usd": 3.0,
            "projected_worst_case_total_usd": estimate["worst_case_total_usd"],
            "total_approved_spent_usd": 15.186967,
            "total_approved_remaining_usd": 8.813033,
            "old_phase_5_19_spent_usd": 0.087022,
            "fits_phase_cap": estimate["fits_phase_cap"],
            "fits_overall_budget": estimate["fits_overall_budget"],
            "no_budget_increase": True,
            "carry_over_assumptions": False,
            "pending_unspent": True,
        },
        "old_phase_5_19_preserved": {
            "audits": [
                "0021-freeze-audit-f2d51a2ab527fc2d",
                "0022-audit-f2d51a2ab527fc2d",
                "0023-freeze-audit-f2d51a2ab527fc2d",
                "0024-audit-f2d51a2ab527fc2d",
                "0025-freeze-audit-f2d51a2ab527fc2d",
                "0026-audit-f2d51a2ab527fc2d",
            ],
            "historical_document_sha256": BASE_CANDIDATE_SHA,
            "live_revision_8_status": "rejected",
            "workspace_revision_pinned": 7,
        },
        "readiness_checks": {
            "stale_phase_512c_config_effective": False,
            "authorization_present": True,
            "authorization_status": preflight_mod.PENDING_STATUS,
            "authorization_matches_corrected_sha": True,
            "authorization_matches_audit_group": True,
            "shown_digest_matches_corrected_candidate": True,
            "budget_cap_fits": True,
            "b28_check_passes": True,
            "corrected_evidence_check_passes": True,
            "historical_invariants_ok": True,
        },
    }
    _write_json(DOCS / "phase5.19-correction-preflight.json", preflight_payload)

    try:
        preflight_mod.assert_live_allowed(preflight_result)
        refused = False
        refusal_error = ""
    except preflight_mod.LiveCallRefused as exc:
        refused = True
        refusal_error = str(exc)
    if not refused:
        raise SystemExit("live path was not refused while authorization is pending")
    refusal = {
        "phase": PHASE,
        "generated_at_utc": FIXED,
        "live_path": "--live",
        "refused": True,
        "ready_for_live": False,
        "blocker_codes": preflight_result["blocker_codes"],
        "blockers": preflight_result["blockers"],
        "exception": refusal_error,
        "paid_calls_made": 0,
        "network_calls_made": 0,
        "audit_trail_entries_added": 0,
        "live_store_revision_rows_added": 0,
        "note": (
            "The --live path refuses while authorization is pending. This record is produced "
            "by the preflight gate; no paid or network call is attempted."
        ),
    }
    _write_json(DOCS / "phase5.19-correction-live-refusal.json", refusal)

    # 7. Owner decisions needed.
    owner_decisions = {
        "phase": PHASE,
        "generated_at_utc": FIXED,
        "corrected_candidate_document_sha256": corrected_sha,
        "corrected_candidate_file_sha256": _sha(CORRECTED_CANDIDATE),
        "old_candidate_document_sha256": BASE_CANDIDATE_SHA,
        "authorization_status": preflight_mod.PENDING_STATUS,
        "paid_authorization_granted": False,
        "decisions": authorization_pending["owner_decisions_required"],
        "open_questions": [
            "Does the owner accept Revision 5 as the unified user-facing first application for B10-B12?",
            "How should the corrected SHA be recorded given that live Revision 8 already belongs to the old rejected SHA?",
            "Should the corrected evidence overlay/fixtures be promoted to the active source set for the audit?",
        ],
        "no_agent_action": (
            "No authorization, approval, publication, provisioning, revision row, audit-trail "
            "entry, commit or external write was performed."
        ),
    }
    _write_json(DOCS / "phase5.19-correction-owner-decisions.json", owner_decisions)

    print(
        json.dumps(
            {
                "phase": PHASE,
                "corrected_document_sha256": corrected_sha,
                "audit_group_id": audit_group_id,
                "projected_worst_case_total_usd": estimate["worst_case_total_usd"],
                "preflight_ready": preflight_result["ready_for_live"],
                "blocker_codes": preflight_result["blocker_codes"],
                "pending_config": str(PENDING_CONFIG.relative_to(ROOT)),
                "archived_v160": str(ARCHIVED_V160.relative_to(ROOT)),
                "historical_invariants_ok": invariants["ok"],
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
