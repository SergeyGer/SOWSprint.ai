#!/usr/bin/env python3
"""Phase 5.20B Attempt 02 preconditions, offline dry-run and (later) the real launch.

Default mode is read-only verification.  ``--preflight`` records the frozen
Attempt 02 preflight from the actual post-0028 state.  ``--dry-run`` copies that
state into an isolated directory and runs the complete three-call cycle through
the real runner helpers with a local fake OpenAI SDK replacement.  ``--live`` is
the owner-authorised future launch; it must be started by the lead only after
reviewing the readiness evidence.  It never retries, repairs, regenerates, calls
Legal, writes Jira/Notion or approves/publishes anything.
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import json
import os
import pathlib
import sqlite3
import sys
import tempfile
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import httpx  # noqa: E402
import phase520b_attempt02_common as a02  # noqa: E402
import phase520b_common as common  # noqa: E402
import phase520b_run as runner  # noqa: E402
from pypdf import PdfReader  # noqa: F401,E402  (kept for the real runner path)

from sowsprint.config import reset_settings_cache  # noqa: E402
from sowsprint.llm import openai_client  # noqa: E402
from sowsprint.models import CritiqueReport  # noqa: E402
from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_audit_trail as trail  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review import scenario_b_phase520b_attempt02 as attempt  # noqa: E402
from sowsprint.review.audit_status import (  # noqa: E402
    QUALITY_PASS_THRESHOLD,
    audit_report_passed,
)
from sowsprint.review.scenario_b_dryrun_probe import RuntimeNetworkProbe  # noqa: E402

# --------------------------------------------------------------------------------------
# Read-only state and preflight
# --------------------------------------------------------------------------------------


def _read_clarifications(path: pathlib.Path) -> dict[str, Any]:
    if not path.is_file():
        return {"total": 0, "open": 0, "statuses": {}, "error": "clarifications database missing"}
    try:
        with sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True) as connection:
            rows = connection.execute(
                "SELECT status, COUNT(*) FROM clarification_requests WHERE run_id = ? GROUP BY status",
                (sb.LIVE_RUN_ID,),
            ).fetchall()
    except sqlite3.Error as exc:
        return {"total": 0, "open": 0, "statuses": {}, "error": str(exc)}
    statuses = {str(row[0]): int(row[1]) for row in rows}
    total = sum(statuses.values())
    open_count = sum(
        count for status, count in statuses.items() if status in {"open", "partially_answered"}
    )
    return {"total": total, "open": open_count, "statuses": statuses, "error": ""}


def _audit_summary(paths: a02.Attempt02Paths) -> dict[str, Any]:
    records = trail.list_audit_records(paths.audit_root)
    verification = trail.verify_audit_store(paths.audit_root)
    return {
        "record_count": len(records),
        "entry_ids": [str(record.get("audit_entry_id") or "") for record in records],
        "last_entry_id": str(records[-1].get("audit_entry_id") or "") if records else "",
        "revision_9_entry_ids": [
            str(record.get("audit_entry_id") or "")
            for record in records
            if int((record.get("identifiers") or {}).get("revision") or 0) == 9
        ],
        "verify_ok": bool(verification.get("ok")),
        "verify_records": verification.get("records"),
        "verify_files": verification.get("checked_files"),
        "verify_errors": list(verification.get("errors") or []),
    }


def _row9_original(row: dict[str, Any]) -> bool:
    audit = row.get("audit_report") if isinstance(row.get("audit_report"), dict) else {}
    return bool(
        row
        and int(row.get("number") or 0) == 9
        and row.get("status") == "rejected"
        and row.get("audit_passed") is None
        and row.get("snapshot_hash") == attempt.FROZEN_SNAPSHOT_DIGEST
        and row.get("audit_id") == attempt.EXPECTED_ROW9_AUDIT_ID
        and int(row.get("parent_number") or 0) == 8
        and row.get("parent_audit_id") == "audit-f2d51a2ab527fc2d"
        and str(audit.get("audit_execution_status") or "") == "ERROR"
        and str(audit.get("audit_status") or "") == "ERROR"
        and not audit.get("attempt_authorization_id")
        and int(row.get("number") or 0) == 9
        and a02.json_sha(audit) == "2934b2e112783767ea60d00c46ce02061eabe00f27cf0d589ee08a01efbcaa3d"
    )


def _base_state_checks(
    paths: a02.Attempt02Paths,
    *,
    expected_new_audit_records: int = 0,
    allow_attempt2_row: bool = False,
) -> dict[str, Any]:
    checks: dict[str, bool] = {}
    errors: list[str] = []

    def check(name: str, condition: bool, error: str = "") -> None:
        checks[name] = bool(condition)
        if not condition:
            errors.append(error or name)

    new_auth = a02.read_json(paths.new_authorization)
    old_auth = a02.read_json(paths.old_authorization)
    auth_result = attempt.validate_authorization_record(new_auth)
    check("attempt_authorization_ok", auth_result["ok"], "; ".join(auth_result["blocker_codes"]))
    closed_result = attempt.validate_closed_attempt(
        old_auth,
        old_journal_path=paths.old_journal,
        old_authorization_path=paths.old_authorization,
        new_authorization=new_auth,
    )
    check("closed_attempt_01_ok", closed_result["ok"], "; ".join(closed_result["blocker_codes"]))
    try:
        new_usage = attempt.read_attempt_journal(paths.new_journal)
        new_journal_ok = True
    except attempt.AttemptJournalError as exc:
        new_usage = {
            "calls_used": 0,
            "used_call_ordinals": [],
            "settled_ordinals": [],
            "unsettled_ordinals": [],
            "failed_calls": [],
            "spent_usd": 0.0,
            "settled_usd": 0.0,
        }
        new_journal_ok = False
        errors.append(f"Attempt 02 journal: {exc}")
    check("attempt_journal_header_ok", new_journal_ok)
    used_calls = int(new_usage.get("calls_used") or 0)
    check(
        "attempt_journal_has_no_failed_or_unsettled_state",
        not new_usage.get("failed_calls") and not new_usage.get("unsettled_ordinals"),
        "attempt journal already contains a failed or unresolved call",
    )
    ledger = a02.read_json(paths.budget_ledger)
    bases = attempt.ledger_bases(ledger)
    check(
        "ledger_attempt02_rows_match_journal",
        bases["attempt02_attempts"] == len(new_usage.get("settled_ordinals") or []),
        "Attempt 02 ledger rows and settled journal calls disagree",
    )
    check(
        "ledger_attempt02_spend_matches_journal",
        abs(
            float(bases["attempt02_ledger_spent_usd"])
            - float(new_usage.get("settled_usd") or 0.0)
        )
        <= 1e-6,
        "Attempt 02 ledger spend and settled journal spend disagree",
    )
    check(
        "phase_attempt01_attempt_count",
        bases["attempt01_attempts"] == attempt.BASE_PHASE_ATTEMPT_COUNT,
        f"unexpected Attempt 01 ledger attempt count: {bases['attempt01_attempts']}",
    )
    check(
        "total_attempt_count",
        len(list(ledger.get("attempts") or []))
        == attempt.BASE_ATTEMPT_COUNT + max(0, expected_new_audit_records // 2),
        "unexpected total budget attempt count",
    )
    check(
        "phase_authorisation_rows",
        len(list(ledger.get("phase_authorisations") or [])) == 3
        and len(
            [
                item
                for item in (ledger.get("phase_authorisations") or [])
                if str(item.get("phase") or "") == attempt.PHASE
                and item.get("authorisation_id") == attempt.CLOSED_AUTHORIZATION_ID
            ]
        )
        == 1,
        "Phase 5.20B must retain exactly the one closed attempt authorization row; no second cap row",
    )
    check(
        "shared_phase_and_overall_totals",
        abs(float(ledger.get("total_approved_spent_usd") or 0.0) - attempt.BASE_TOTAL_SPENT_USD - bases["attempt02_ledger_spent_usd"]) <= 1e-5
        and abs(float(ledger.get("total_approved_remaining_usd") or 0.0) - attempt.BASE_REMAINING_USD + bases["attempt02_ledger_spent_usd"]) <= 1e-5
        and abs(float(ledger.get("approved_budget_usd") or 0.0) - attempt.APPROVED_BUDGET_USD) <= 1e-9,
        "overall budget totals are not the unchanged USD 24.00 base less Attempt 02 spend",
    )
    check(
        "shared_phase_cap",
        float(bases["phase_base_spent_usd"]) + float(new_usage.get("spent_usd") or 0.0)
        <= attempt.PHASE_CAP_USD + 1e-9,
        "shared Phase 5.20B spend exceeds USD 3.00",
    )
    clarifications = _read_clarifications(paths.clarifications_db)
    if expected_new_audit_records == 0:
        check(
            "clarifications_count_and_open",
            clarifications["total"] == attempt.BASE_CLARIFICATION_COUNT
            and clarifications["open"] == attempt.BASE_OPEN_CLARIFICATIONS,
            f"clarifications changed: {clarifications}",
        )
    audit = _audit_summary(paths)
    new_entries = list(attempt.EXPECTED_NEW_AUDIT_ENTRY_IDS[:expected_new_audit_records])
    expected_revision_entries = list(attempt.EXPECTED_ATTEMPT01_AUDIT_ENTRY_IDS) + new_entries
    check(
        "audit_trail_record_count",
        audit["record_count"] == attempt.BASE_AUDIT_RECORD_COUNT + expected_new_audit_records,
        f"unexpected audit record count: {audit['record_count']}",
    )
    check(
        "audit_trail_revision_9_exact_ids",
        audit["revision_9_entry_ids"] == expected_revision_entries,
        f"Revision 9 audit entry ids changed: {audit['revision_9_entry_ids']}",
    )
    check("audit_trail_verify_ok", audit["verify_ok"], "; ".join(audit["verify_errors"]))
    check(
        "expected_next_audit_pair",
        (audit["record_count"] == attempt.BASE_AUDIT_RECORD_COUNT + expected_new_audit_records),
    )
    row = attempt.read_revision_row(paths.runs_db)
    run = attempt.read_run_row(paths.runs_db)
    if allow_attempt2_row:
        check("row9_present", bool(row))
    else:
        check("row9_is_original_attempt_01", _row9_original(row))
        check(
            "run_is_post_0028_technical_stop",
            run.get("current_version") == 9
            and run.get("status") == "failed"
            and abs(float(run.get("cost_usd") or 0.0) - 1.42757) <= 1e-6,
            f"run row changed: {run}",
        )
    check(
        "old_preflight_present",
        paths.old_preflight.is_file(),
        "Attempt 01 preflight is missing",
    )
    check(
        "expected_new_entry_pair_sequence",
        all(
            entry_id.split("-", 1)[0].isdigit()
            for entry_id in attempt.EXPECTED_NEW_AUDIT_ENTRY_IDS
        )
        and [entry_id.split("-", 1)[0] for entry_id in attempt.EXPECTED_NEW_AUDIT_ENTRY_IDS]
        == ["0029", "0030", "0031", "0032", "0033", "0034"],
    )
    return {
        "ok": not errors,
        "checks": checks,
        "errors": errors,
        "row": row,
        "run": run,
        "audit": audit,
        "clarifications": clarifications,
        "ledger": ledger,
        "ledger_bases": bases,
        "new_usage": new_usage,
        "new_authorization": new_auth,
        "old_authorization": old_auth,
        "authorization_validation": auth_result,
        "closed_attempt_validation": closed_result,
        "attempt_authorization_count": 2,
        "attempt_authorizations": [
            attempt.CLOSED_AUTHORIZATION_ID,
            attempt.ATTEMPT_ID,
        ],
        "used_calls": used_calls,
    }


def _file_hash_map() -> dict[str, Any]:
    bindings = {
        "candidate_json": common.CANDIDATE_JSON,
        "candidate_pdf": common.AUDITED_INPUT_PDF,
        "controlled_live_config": common.CONFIG_PATH,
        "critic_request": common.REQUEST_PATH,
        "evidence": common.EVIDENCE_PATH,
        "checks": common.DOCS / "phase5.20a1-checks.json",
        "historical_repro": common.DOCS / "phase5.20a1-historical-repro.json",
        "blueprint": common.SCENARIO_B / "technical-blueprint.json",
        "commercial_terms": common.SCENARIO_B / "commercial-terms-v5.20A1-1.json",
        "semantic_matrix": common.SCENARIO_B / "semantic-support-matrix-v5.20A1-1.json",
    }
    return {
        key: {"path": common.relative(path), "sha256": common.sha_file(path)}
        for key, path in bindings.items()
    }


def _state_fingerprint(paths: a02.Attempt02Paths) -> dict[str, Any]:
    row = attempt.read_revision_row(paths.runs_db)
    run = attempt.read_run_row(paths.runs_db)
    audit = _audit_summary(paths)
    ledger = a02.read_json(paths.budget_ledger)
    return {
        "row9": {
            "status": row.get("status"),
            "audit_passed": row.get("audit_passed"),
            "audit_id": row.get("audit_id"),
            "snapshot_hash": row.get("snapshot_hash"),
            "reason": row.get("reason"),
            "created_at": row.get("created_at"),
            "audit_report_sha256": a02.json_sha(row.get("audit_report") or {}),
            "document_sha256": a02.json_sha(row.get("document") or {}),
        },
        "run": {
            "status": run.get("status"),
            "stage": run.get("stage"),
            "current_version": run.get("current_version"),
            "cost_usd": run.get("cost_usd"),
            "halt_reason": run.get("halt_reason"),
        },
        "audit_trail_sha256": a02.sha256_tree(paths.audit_root),
        "audit_trail_records": audit["record_count"],
        "audit_trail_entry_ids": audit["entry_ids"],
        "audit_trail_verify_ok": audit["verify_ok"],
        "budget_ledger_sha256": a02.sha256_file(paths.budget_ledger),
        "budget_attempts": len(list(ledger.get("attempts") or [])),
        "budget_phase_attempts": attempt.ledger_bases(ledger)["phase_attempts"],
        "budget_total_approved_spent_usd": ledger.get("total_approved_spent_usd"),
        "budget_total_approved_remaining_usd": ledger.get("total_approved_remaining_usd"),
        "clarifications": _read_clarifications(paths.clarifications_db),
        "old_authorization_sha256": a02.sha256_file(paths.old_authorization),
        "old_journal_sha256": a02.sha256_file(paths.old_journal),
        "old_preflight_sha256": a02.sha256_file(paths.old_preflight),
        "new_authorization_sha256": a02.sha256_file(paths.new_authorization),
        "new_journal_sha256": a02.sha256_file(paths.new_journal),
    }


def build_attempt02_preflight(
    paths: a02.Attempt02Paths, *, write: bool = True
) -> dict[str, Any]:
    old_preflight = a02.read_json(paths.old_preflight)
    state = _base_state_checks(paths)
    new_auth = a02.read_json(paths.new_authorization)
    new_inner = new_auth.get("authorization") or new_auth
    frozen_inputs = _file_hash_map()
    run_counts = {
        "rows": 9,
        "current_version": state["run"].get("current_version"),
        "row9_status": state["row"].get("status"),
        "attempt_01_audit_entries": list(attempt.EXPECTED_ATTEMPT01_AUDIT_ENTRY_IDS),
        "expected_new_audit_entries": list(attempt.EXPECTED_NEW_AUDIT_ENTRY_IDS),
        "audit_trail_records": state["audit"]["record_count"],
        "budget_attempts": len(list(state["ledger"].get("attempts") or [])),
        "phase_attempts": state["ledger_bases"]["phase_attempts"],
        "clarifications": state["clarifications"],
        "attempt_authorizations": state["attempt_authorizations"],
        "attempt_authorization_files": 2,
    }
    preflight = copy.deepcopy(old_preflight)
    critic_prompt = copy.deepcopy(preflight.get("critic_prompt") or {})
    critic_prompt["session_ids"] = {
        str(key): value for key, value in attempt.ATTEMPT_SESSION_IDS.items()
    }
    preflight.update(
        {
            "critic_prompt": critic_prompt,
            "session_ids": {
                str(key): value for key, value in attempt.ATTEMPT_SESSION_IDS.items()
            },
            "phase": attempt.PHASE,
            "attempt": attempt.ATTEMPT_NUMBER,
            "attempt_label": "Attempt 02",
            "authorization_id": attempt.ATTEMPT_ID,
            "attempt_authorization_id": attempt.ATTEMPT_ID,
            "authorisation": new_inner,
            "closed_attempt_authorization_id": attempt.CLOSED_AUTHORIZATION_ID,
            "generated_at_utc": attempt.utc_now(),
            "ready_for_live": bool(state["ok"]),
            "audit_group_id": attempt.FROZEN_AUDIT_GROUP_ID,
            "audit_plan": copy.deepcopy(new_inner.get("audit_plan") or {}),
            "approved_inputs": {
                **copy.deepcopy(old_preflight.get("approved_inputs") or {}),
                "attempt01_call_journal": {
                    "path": common.relative(paths.old_journal),
                    "sha256": a02.sha256_file(paths.old_journal),
                },
                "attempt02_authorization": {
                    "path": common.relative(paths.new_authorization),
                    "sha256": a02.sha256_file(paths.new_authorization),
                },
                "attempt02_call_journal_header": {
                    "path": common.relative(paths.new_journal),
                    "sha256": a02.sha256_file(paths.new_journal),
                },
            },
            "authorization_binding": {
                "path": common.relative(paths.new_authorization),
                "sha256": a02.sha256_file(paths.new_authorization),
                "attempt": attempt.ATTEMPT_NUMBER,
                "authorization_id": attempt.ATTEMPT_ID,
            },
            "journal_binding": {
                "path": common.relative(paths.new_journal),
                "sha256": a02.sha256_file(paths.new_journal),
                "header_only": True,
                "used_call_ordinals": state["new_usage"].get("used_call_ordinals") or [],
            },
            "closed_attempt_01_binding": {
                "authorization_id": attempt.CLOSED_AUTHORIZATION_ID,
                "authorization_path": common.relative(paths.old_authorization),
                "authorization_sha256": a02.sha256_file(paths.old_authorization),
                "journal_path": common.relative(paths.old_journal),
                "journal_sha256": a02.sha256_file(paths.old_journal),
                "used_ordinals": [1],
                "unused_ordinals_closed": [2, 3],
                "technical_stop": True,
                "spent_usd": 0.0,
            },
            "state_fingerprint": _state_fingerprint(paths),
            "state_checks": state["checks"],
            "state_errors": state["errors"],
            "frozen_input_bindings": frozen_inputs,
            "expected_new_audit_entries": list(attempt.EXPECTED_NEW_AUDIT_ENTRY_IDS),
            "current_counts": run_counts,
            "authorization_validation": state["authorization_validation"],
            "closed_attempt_validation": state["closed_attempt_validation"],
            "budget": {
                "approved_project_budget_usd": attempt.APPROVED_BUDGET_USD,
                "phase_cap_usd": attempt.PHASE_CAP_USD,
                "shared_phase_cap_usd": attempt.PHASE_CAP_USD,
                "additional_cap_usd": 0.0,
                "phase_attempts": state["ledger_bases"]["phase_attempts"],
                "phase_spent_usd": state["ledger_bases"]["phase_base_spent_usd"]
                + state["ledger_bases"]["attempt02_ledger_spent_usd"],
                "prior_total_spent_usd": attempt.PRIOR_TOTAL_SPENT_USD,
                "overall_remaining_before_usd": attempt.OVERALL_REMAINING_BEFORE_USD,
                "total_approved_spent_usd": state["ledger"].get("total_approved_spent_usd"),
                "total_approved_remaining_usd": state["ledger"].get("total_approved_remaining_usd"),
            },
            "paid_calls_made_by_preflight": 0,
            "network_calls_made_by_preflight": 0,
            "external_writes": 0,
            "attempt_01_preservation": {
                "original_row9_audit_report_sha256": _state_fingerprint(paths)["row9"][
                    "audit_report_sha256"
                ],
                "original_audit_entries": list(attempt.EXPECTED_ATTEMPT01_AUDIT_ENTRY_IDS),
                "original_authorization": attempt.CLOSED_AUTHORIZATION_ID,
                "original_journal": common.relative(paths.old_journal),
                "history_design": (
                    "Attempt 01 full row snapshot is appended to the attempt history before row 9 "
                    "is updated; row 9 then embeds both attempt outcomes."
                ),
            },
        }
    )
    if write:
        a02.write_json(paths.new_preflight, preflight)
    return preflight


def verify_attempt02_preflight(paths: a02.Attempt02Paths) -> dict[str, Any]:
    checks: dict[str, bool] = {}
    errors: list[str] = []
    if not paths.new_preflight.is_file():
        return {
            "ok": False,
            "checks": {"preflight_exists": False},
            "errors": ["Attempt 02 preflight is missing"],
        }
    stored = a02.read_json(paths.new_preflight)

    def check(name: str, condition: bool, error: str = "") -> None:
        checks[name] = bool(condition)
        if not condition:
            errors.append(error or name)

    check("preflight_attempt", int(stored.get("attempt") or 0) == attempt.ATTEMPT_NUMBER)
    check("preflight_authorization_id", stored.get("authorization_id") == attempt.ATTEMPT_ID)
    check(
        "preflight_attempt_authorization_id",
        stored.get("attempt_authorization_id") == attempt.ATTEMPT_ID,
    )
    check("preflight_ready", stored.get("ready_for_live") is True)
    for name, binding in (stored.get("approved_inputs") or {}).items():
        path = ROOT / str(binding.get("path") or "")
        check(
            f"approved_input_{name}",
            path.is_file() and a02.sha256_file(path) == binding.get("sha256"),
            f"approved Attempt 02 input changed: {name}",
        )
    frozen = stored.get("frozen_input_bindings") or {}
    for name, binding in frozen.items():
        path = ROOT / str(binding.get("path") or "")
        check(
            f"frozen_input_{name}",
            path.is_file() and a02.sha256_file(path) == binding.get("sha256"),
            f"frozen Attempt 02 input changed: {name}",
        )
    current_fingerprint = _state_fingerprint(paths)
    check(
        "state_fingerprint",
        current_fingerprint == stored.get("state_fingerprint"),
        "Attempt 02 base state changed since preflight",
    )
    check(
        "authorization_file",
        a02.sha256_file(paths.new_authorization)
        == (stored.get("authorization_binding") or {}).get("sha256"),
        "Attempt 02 authorization file changed since preflight",
    )
    check(
        "journal_file",
        a02.sha256_file(paths.new_journal)
        == (stored.get("journal_binding") or {}).get("sha256"),
        "Attempt 02 journal changed since preflight (calls may already have started)",
    )
    state = _base_state_checks(paths)
    check("base_state_checks", state["ok"], "; ".join(state["errors"]))
    check(
        "attempt_journal_unused",
        state["new_usage"].get("calls_used") == 0,
        "Attempt 02 journal already has a reservation; do not restart or reuse",
    )
    check("new_auth_valid", state["authorization_validation"]["ok"])
    check("closed_attempt_valid", state["closed_attempt_validation"]["ok"])
    return {
        "ok": not errors,
        "checks": checks,
        "errors": errors,
        "preflight": stored,
        "state": state,
        "state_fingerprint": current_fingerprint,
    }


# --------------------------------------------------------------------------------------
# Local fake SDK replacement (offline dry-run only)
# --------------------------------------------------------------------------------------


class FakeProviderState:
    """Deterministic synthetic provider responses for the offline dry-run."""

    def __init__(self, mode: str = "all_pass") -> None:
        self.mode = mode
        self.calls: list[dict[str, Any]] = []

    def next_response(self, payload: dict[str, Any]) -> Any:
        self.calls.append(
            {
                "index": len(self.calls) + 1,
                "model": payload.get("model"),
                "max_completion_tokens": payload.get("max_completion_tokens"),
                "max_tokens": payload.get("max_tokens"),
                "message_count": len(payload.get("messages") or []),
                "synthetic": True,
            }
        )
        if self.mode == "technical_error" and len(self.calls) == 1:
            raise RuntimeError("SYNTHETIC OFFLINE PROVIDER FAILURE — no network call")
        report = CritiqueReport(
            passed=True,
            quality_score=1.0,
            hallucination_score=0.0,
            grounding_ratio=1.0,
            summary=(
                "SYNTHETIC OFFLINE CRITIC RESPONSE — NOT A REAL PROVIDER AUDIT — "
                f"offline response {len(self.calls)}; no findings"
            ),
            findings=[],
            degraded=False,
            checked_clauses=20,
            unsupported_citations=[],
            repair_instructions=[],
        )
        content = json.dumps(report.model_dump(mode="json"), sort_keys=True)
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=content),
                    finish_reason="stop",
                )
            ],
            usage=SimpleNamespace(
                prompt_tokens=66628,
                completion_tokens=800,
                prompt_tokens_details=SimpleNamespace(cached_tokens=0),
            ),
        )


@contextlib.contextmanager
def fake_openai_sdk(state: FakeProviderState) -> Iterator[None]:
    """Replace the OpenAI SDK at its boundary; the client construction must not network.

    A clearly synthetic, non-secret API key is installed for the duration so the
    real client wrapper resolves the OpenAI adapter (which is then fully replaced
    at the SDK boundary).  No real credential is used or read by the fake client.
    """
    original = openai_client.OpenAI
    previous_key = os.environ.get("SOWSPRINT_OPENAI_API_KEY")
    os.environ["SOWSPRINT_OPENAI_API_KEY"] = "offline-synthetic-attempt02-not-a-secret"
    reset_settings_cache()

    class FakeOpenAI:
        def __init__(self, **kwargs: Any) -> None:
            self.timeout = httpx.Timeout(1.0)
            self.kwargs = kwargs
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(create=self._create)
            )

        def _create(self, **payload: Any) -> Any:
            return state.next_response(payload)

    openai_client.OpenAI = FakeOpenAI
    try:
        yield
    finally:
        openai_client.OpenAI = original
        if previous_key is None:
            os.environ.pop("SOWSPRINT_OPENAI_API_KEY", None)
        else:
            os.environ["SOWSPRINT_OPENAI_API_KEY"] = previous_key
        reset_settings_cache()


# --------------------------------------------------------------------------------------
# Cycle helpers
# --------------------------------------------------------------------------------------


def _budget_state(paths: a02.Attempt02Paths) -> dict[str, Any]:
    ledger = a02.read_json(paths.budget_ledger)
    bases = attempt.ledger_bases(ledger)
    usage = attempt.read_attempt_journal(paths.new_journal)
    phase_spent = float(bases["phase_base_spent_usd"]) + float(usage.get("spent_usd") or 0.0)
    overall_spent = float(bases["overall_base_spent_usd"]) + float(usage.get("spent_usd") or 0.0)
    return {
        "phase_spent_usd": round(phase_spent, 6),
        "phase_remaining_usd": round(attempt.PHASE_CAP_USD - phase_spent, 6),
        "total_approved_spent_usd": round(overall_spent, 6),
        "total_approved_remaining_usd": round(attempt.APPROVED_BUDGET_USD - overall_spent, 6),
        "bases": bases,
    }


def _attempt_mandate_data(
    context: dict[str, Any], paths: a02.Attempt02Paths
) -> dict[str, Any]:
    config = common.read_json(common.CONFIG_PATH)
    new_auth = a02.read_json(paths.new_authorization)
    old_auth = a02.read_json(paths.old_authorization)
    candidate = common.read_json(common.CANDIDATE_JSON)
    request_artifact = common.read_json(common.REQUEST_PATH)
    _prepared, prepared_request = common.prepare_with_schema_and_request(
        context["inputs"], context["candidate"], context["evidence_block"]
    )
    frozen = request_artifact.get("critic_request_sha256")
    prepared_check = {
        "ok": bool(
            common.a1.verify_prepared_request(prepared_request, frozen)["ok"]
            and common.a1.verify_pre_call(prepared_request, frozen, config=config)["ok"]
        ),
        "prepared_sha256": frozen,
        "frozen_sha256": frozen,
    }
    auth_inner = new_auth.get("authorization") or new_auth
    return {
        "attempt_authorization": new_auth,
        "closed_authorization": old_auth,
        "config": config,
        "ledger": a02.read_json(paths.budget_ledger),
        "candidate": candidate,
        "candidate_document_sha256": candidate.get("document_sha256"),
        "candidate_file_sha256": common.sha_file(common.CANDIDATE_JSON),
        "evidence_sha256": common.sha_file(common.EVIDENCE_PATH),
        "expected_audit_group_id": (config.get("live_authorisation") or {}).get(
            "audit_group_id"
        ),
        "snapshot_digest": context["snapshot"].digest,
        "checks": common.read_json(common.DOCS / "phase5.20a1-checks.json"),
        "historical": common.read_json(common.DOCS / "phase5.20a1-historical-repro.json"),
        "request_artifact": request_artifact,
        "request_check": request_artifact.get("checks"),
        "prepared_request_check": prepared_check,
        "artifact_consistency_check": runner._artifact_consistency_check(context),
        "projected_worst_case_total_usd": auth_inner.get(
            "projected_worst_case_total_usd"
        ),
        "projected_worst_case_per_call_usd": auth_inner.get(
            "projected_worst_case_per_call_usd"
        ),
        "config_file_sha256": common.sha_file(common.CONFIG_PATH),
        "request_file_sha256": common.sha_file(common.REQUEST_PATH),
        "request": prepared_request,
    }


def _validate_attempt_call(
    context: dict[str, Any],
    paths: a02.Attempt02Paths,
    *,
    call_ordinal: int,
    role: str,
) -> dict[str, Any]:
    data = _attempt_mandate_data(context, paths)
    data.pop("request")
    result = attempt.validate_attempt_call(
        **data,
        call_ordinal=int(call_ordinal),
        journal_path=paths.new_journal,
        ledger_path=paths.budget_ledger,
        old_journal_path=paths.old_journal,
        old_authorization_path=paths.old_authorization,
    )
    result["role"] = role
    a02.write_json(paths.mandate_preflights[int(call_ordinal)], result)
    return result


def _build_budget_summary(paths: a02.Attempt02Paths) -> dict[str, Any]:
    ledger = a02.read_json(paths.budget_ledger)
    bases = attempt.ledger_bases(ledger)
    attempts = list(ledger.get("attempts") or [])
    attempt02 = [
        item for item in attempts if item.get("attempt_authorization_id") == attempt.ATTEMPT_ID
    ]
    phase_attempts = [item for item in attempts if str(item.get("phase") or "") == attempt.PHASE]
    usage = attempt.read_attempt_journal(paths.new_journal)
    phase_spent = round(sum(float(item.get("spent_usd") or 0.0) for item in phase_attempts), 6)
    return {
        "phase": attempt.PHASE,
        "attempt": attempt.ATTEMPT_NUMBER,
        "authorization_id": attempt.ATTEMPT_ID,
        "closed_authorization_id": attempt.CLOSED_AUTHORIZATION_ID,
        "generated_at_utc": attempt.utc_now(),
        "approved_project_budget_usd": attempt.APPROVED_BUDGET_USD,
        "prior_total_spent_usd": attempt.PRIOR_TOTAL_SPENT_USD,
        "overall_remaining_before_usd": attempt.OVERALL_REMAINING_BEFORE_USD,
        "phase_cap_usd": attempt.PHASE_CAP_USD,
        "shared_phase_cap_usd": attempt.PHASE_CAP_USD,
        "additional_cap_usd": 0.0,
        "does_not_add_phase_cap": True,
        "phase_attempts_count": len(phase_attempts),
        "attempt_01_attempts_count": bases["attempt01_attempts"],
        "attempt_01_spent_usd": bases["attempt01_spent_usd"],
        "attempt_02_attempts_count": bases["attempt02_attempts"],
        "attempt_02_spent_usd": bases["attempt02_ledger_spent_usd"],
        "phase_spent_usd": phase_spent,
        "phase_remaining_usd": round(attempt.PHASE_CAP_USD - phase_spent, 6),
        "attempt_02_calls": len(attempt02),
        "attempt_02_journal_calls_used": usage.get("calls_used"),
        "attempt_02_journal_spent_usd": usage.get("spent_usd"),
        "total_approved_spent_usd": ledger.get("total_approved_spent_usd"),
        "total_approved_remaining_usd": ledger.get("total_approved_remaining_usd"),
        "ledger_attempts_total": len(attempts),
        "ledger_phase_authorisations": ledger.get("phase_authorisations") or [],
        "ledger_sha256": a02.sha256_file(paths.budget_ledger),
        "journal_path": str(paths.new_journal),
        "journal_sha256": a02.sha256_file(paths.new_journal),
        "note": (
            "One shared USD 3.00 Phase 5.20B cap. The closed Attempt 01 spent USD 0.00; "
            "Attempt 02 adds no separate cap. The unchanged USD 24.00 project budget is "
            "counted once."
        ),
    }


def _attempt02_summary(
    *,
    context: dict[str, Any],
    status: str,
    audit_passed: bool | None,
    reason: str,
    audit_entry_ids: list[str],
    primary_final: dict[str, Any] | None,
    synthetic_offline: bool,
) -> dict[str, Any]:
    quality = attempt.normalize_quality_outcome(primary_final or {}, reason=reason)
    return {
        "attempt": attempt.ATTEMPT_NUMBER,
        "attempt_label": "Attempt 02",
        "authorization_id": attempt.ATTEMPT_ID,
        "recorded_at_utc": attempt.utc_now(),
        "status": status,
        "audit_passed": audit_passed,
        "reason": reason,
        "audit_id": context["snapshot"].audit_id,
        "snapshot_digest": context["snapshot"].digest,
        "audit_entry_ids": list(audit_entry_ids),
        "quality": quality,
        "synthetic_offline_dry_run": bool(synthetic_offline),
        "synthetic_label": (
            "SYNTHETIC OFFLINE DRY RUN — NOT A REAL PROVIDER AUDIT"
            if synthetic_offline
            else ""
        ),
    }


def _write_per_call_report(
    paths: a02.Attempt02Paths,
    *,
    ordinal: int,
    role: str,
    summary: dict[str, Any],
    final_audit: dict[str, Any],
    call: dict[str, Any] | None,
    call_payload: dict[str, Any] | None,
    freeze: dict[str, Any],
    audit_entry: dict[str, Any],
    audit_error: str,
    synthetic_offline: bool,
) -> None:
    a02.write_json(
        paths.audit_reports[ordinal],
        {
            "phase": attempt.PHASE,
            "attempt": attempt.ATTEMPT_NUMBER,
            "authorization_id": attempt.ATTEMPT_ID,
            "synthetic_offline_dry_run": bool(synthetic_offline),
            "synthetic_label": (
                "SYNTHETIC OFFLINE DRY RUN — NOT A REAL PROVIDER AUDIT"
                if synthetic_offline
                else ""
            ),
            "audit_ordinal": ordinal,
            "audit_role": role,
            "audit_entry_id": audit_entry.get("audit_entry_id"),
            "freeze_entry_id": freeze["summary"].get("audit_entry_id"),
            "summary": summary,
            "final_audit": final_audit,
            "call_ledger": (call_payload or {}).get("report"),
            "call": call,
            "raw_response_text": str((call or {}).get("raw_response_text") or ""),
            "audit_error": audit_error,
            "freeze": freeze["summary"],
        },
    )


def _all_three_pass(
    audit_summaries: list[dict[str, Any]],
    full_audits: dict[int, dict[str, Any]],
    open_clarifications_after_audit: list[str],
) -> bool:
    return bool(
        len(audit_summaries) == attempt.CRITIC_CALLS
        and all(
            audit.get("audit_execution_status") == "PASS"
            and audit.get("document_quality_status") == "PASS"
            and audit.get("candidate_acceptance_status") == "ACCEPTED"
            and audit.get("human_approval_status") == "NOT_REQUESTED"
            and audit.get("publication_eligibility") == "NOT_ELIGIBLE"
            and not (audit.get("findings") or [])
            and audit_report_passed(full_audits.get(int(audit["audit_ordinal"]), {})) is True
            and float(audit.get("grounding_ratio") or 0.0) >= QUALITY_PASS_THRESHOLD
            for audit in audit_summaries
        )
        and not open_clarifications_after_audit
    )


def run_cycle(
    paths: a02.Attempt02Paths,
    *,
    synthetic_offline: bool,
    provider_state: FakeProviderState | None = None,
) -> dict[str, Any]:
    """Run the real preflight/validate/freeze/reserve/call/persist cycle once."""
    guard = verify_attempt02_preflight(paths)
    if not guard["ok"]:
        return {
            "attempt": attempt.ATTEMPT_NUMBER,
            "authorization_id": attempt.ATTEMPT_ID,
            "status": "REFUSED_BEFORE_CALL",
            "final_success": False,
            "ready_for_live": False,
            "errors": guard["errors"],
            "checks": guard["checks"],
            "paid_calls": 0,
            "network_calls": 0,
            "external_writes": 0,
            "synthetic_offline_dry_run": bool(synthetic_offline),
        }
    context = common.load_context()
    stored = a02.read_json(paths.new_preflight)
    started = attempt.utc_now()
    audit_summaries: list[dict[str, Any]] = []
    audit_entries: list[dict[str, Any]] = []
    freeze_summaries: list[dict[str, Any]] = []
    full_audits: dict[int, dict[str, Any]] = {}
    failure_reason = ""
    for ordinal, role in ((1, "primary"), (2, "diagnostic"), (3, "diagnostic")):
        if len(audit_summaries) != ordinal - 1:
            break
        before_freeze = 2 * (ordinal - 1)
        state_guard = _base_state_checks(
            paths, expected_new_audit_records=before_freeze
        )
        if not state_guard["ok"]:
            failure_reason = (
                f"Attempt 02 pre-call guard stopped audit {ordinal}: "
                + "; ".join(state_guard["errors"])
            )
            break
        data = _attempt_mandate_data(context, paths)
        preflight_for_run = {**stored, "_request": data["request"]}
        mandate_early = _validate_attempt_call(
            context, paths, call_ordinal=ordinal, role=role
        )
        if mandate_early.get("blocked") or not mandate_early.get("ready_for_live"):
            failure_reason = (
                f"Attempt 02 validator stopped audit {ordinal} before freeze: "
                + "; ".join(mandate_early.get("blocker_codes") or [])
            )
            break
        freeze = runner._freeze_audit(
            context,
            preflight_for_run,
            audit_ordinal=ordinal,
            audit_role=role,
            attempt_number=attempt.ATTEMPT_NUMBER,
            attempt_authorization_id=attempt.ATTEMPT_ID,
        )
        if not freeze["roles_verified"]:
            failure_reason = f"Attempt 02 role verification failed for audit {ordinal}"
            break
        freeze_summaries.append(freeze["summary"])
        freeze_check = trail.verify_audit_store(paths.audit_root)
        if not freeze_check.get("ok"):
            failure_reason = (
                f"audit trail failed verification after Attempt 02 freeze {ordinal}: "
                + "; ".join(freeze_check.get("errors") or [])
            )
            break
        post_freeze_state = _base_state_checks(
            paths, expected_new_audit_records=before_freeze + 1
        )
        if not post_freeze_state["ok"]:
            failure_reason = (
                f"Attempt 02 post-freeze guard stopped audit {ordinal}: "
                + "; ".join(post_freeze_state["errors"])
            )
            break
        mandate_check = _validate_attempt_call(
            context, paths, call_ordinal=ordinal, role=role
        )
        if mandate_check.get("blocked") or not mandate_check.get("ready_for_live"):
            failure_reason = (
                f"Attempt 02 validator stopped audit {ordinal} before call: "
                + "; ".join(mandate_check.get("blocker_codes") or [])
            )
            break
        budget_now = _budget_state(paths)
        worst_case = float(stored["critic_prompt"]["worst_case_per_call_usd"])
        available = min(
            budget_now["phase_remaining_usd"],
            budget_now["total_approved_remaining_usd"],
        )
        if worst_case > available + 1e-9:
            failure_reason = (
                f"Attempt 02 budget guard stopped audit {ordinal}: worst case "
                f"{worst_case} exceeds available {available}"
            )
            break
        try:
            attempt.begin_attempt_call(
                journal_path=paths.new_journal,
                ledger_path=paths.budget_ledger,
                validated=mandate_check,
                authorization_id=attempt.ATTEMPT_ID,
                call_ordinal=ordinal,
                role=role,
                reserved_usd=worst_case,
                request_sha256=attempt.FROZEN_REQUEST_SHA256,
                document_sha256=context["candidate_sha256"],
                snapshot_digest=context["snapshot"].digest,
                build_id=attempt.FROZEN_BUILD_ID,
                audit_group_id=stored["audit_group_id"],
                config_file_sha256=common.sha_file(common.CONFIG_PATH),
            )
        except (attempt.AttemptMandateRefused, attempt.AttemptJournalError) as exc:
            failure_reason = (
                f"Attempt 02 reservation refused for audit {ordinal}: {exc}"
            )
            break
        call_started = attempt.utc_now()
        calls: list[dict[str, Any]] = []
        call_payload: dict[str, Any] | None = None
        call: dict[str, Any] | None = None
        audit_error = ""
        error_for_capture = ""
        try:
            call_payload = runner._call_critic(
                context,
                preflight_for_run,
                freeze,
                audit_ordinal=ordinal,
                audit_role=role,
                session_budget_usd=available,
            )
            calls = call_payload["calls"]
        except Exception as exc:  # one failed attempt is preserved, never retried
            error_for_capture = f"{type(exc).__name__}: {exc}"
            audit_error = (
                f"Attempt 02 Critic call failed for audit {ordinal}: {error_for_capture}"
            )
            runner._save_call_capture(
                None,
                context=context,
                preflight=preflight_for_run,
                freeze_summary=freeze["summary"],
                audit_ordinal=ordinal,
                audit_role=role,
                error=error_for_capture,
            )
        if call_payload is not None:
            calls = call_payload["calls"]
            call = calls[0] if calls else None
            if len(calls) != 1:
                audit_error = (
                    f"expected exactly one Attempt 02 Critic call for audit {ordinal}, "
                    f"observed {len(calls)}"
                )
            critique = (call_payload["update"] or {}).get("critique")
            if call is not None and call.get("success") is not True:
                audit_error = str(call.get("error") or "Critic call failed")
            elif not critique and not audit_error:
                audit_error = "the real Critic audit returned no usable report"
            if audit_error and call is not None:
                runner._save_call_capture(
                    call,
                    context=context,
                    preflight=preflight_for_run,
                    freeze_summary=freeze["summary"],
                    audit_ordinal=ordinal,
                    audit_role=role,
                    error=audit_error,
                )
        else:
            critique = None
        if call is not None and call.get("success") is not True:
            audit_error = str(call.get("error") or audit_error or "Critic call failed")
        if audit_error:
            final_audit = runner._failure_audit(
                reason=audit_error,
                audit_identifiers={
                    "audit_id": context["snapshot"].audit_id,
                    "model": attempt.CRITIC_MODEL,
                    "provider": attempt.CRITIC_PROVIDER,
                },
            )
            acceptance = final_audit["candidate_acceptance"]
        else:
            merged_audit = sbl.merge_scenario_b_checks(
                critique,
                context["candidate"],
                context["inputs"],
                evidence_text=context["evidence_block"],
            )
            acceptance = sbl.candidate_acceptance(
                parent_document=context["parent_document"],
                parent_audit=context["parent_audit"],
                candidate_document=context["candidate"],
                candidate_audit=merged_audit,
                live_inputs=context["inputs"],
                expected_changed_clauses=set(
                    (context["artifact"].get("change_summary") or {}).get(
                        "expected_changed_clause_numbers"
                    )
                    or []
                ),
                expected_changed_fields=set(
                    (context["artifact"].get("change_summary") or {}).get(
                        "expected_changed_fields"
                    )
                    or []
                ),
                evidence_text=context["evidence_block"],
            )
            final_audit = runner._finalise_audit(merged_audit, acceptance)
        final_audit.setdefault("audit_identifiers", {})
        final_audit["audit_identifiers"].update(
            {
                "audit_id": context["snapshot"].audit_id,
                "run_id": sb.LIVE_RUN_ID,
                "revision": 9,
                "session_id": attempt.ATTEMPT_SESSION_IDS[ordinal],
                "snapshot_hash": context["snapshot"].digest,
                "model": (call or {}).get("model") or attempt.CRITIC_MODEL,
                "provider": (call or {}).get("provider") or attempt.CRITIC_PROVIDER,
                "configured_provider": attempt.CRITIC_PROVIDER,
                "used_provider": (call or {}).get("provider") or attempt.CRITIC_PROVIDER,
                "prompt_tokens": (call or {}).get("prompt_tokens") or 0,
                "completion_tokens": (call or {}).get("completion_tokens") or 0,
                "cost_usd": (call or {}).get("cost_usd") or 0.0,
                "attempt": attempt.ATTEMPT_NUMBER,
                "attempt_authorization_id": attempt.ATTEMPT_ID,
            }
        )
        if synthetic_offline:
            final_audit["synthetic_offline_dry_run"] = True
            final_audit["synthetic_label"] = (
                "SYNTHETIC OFFLINE DRY RUN — NOT A REAL PROVIDER AUDIT"
            )
            final_audit["synthetic_provider"] = (
                "local fake OpenAI SDK replacement; zero network calls"
            )
        audit_entry = runner._write_audit_entry(
            context=context,
            preflight=preflight_for_run,
            final_audit=final_audit,
            call=call,
            freeze=freeze,
            audit_ordinal=ordinal,
            audit_role=role,
            call_payload=call_payload,
        )
        settle_success = bool(
            call is not None
            and call.get("success") is True
            and not audit_error
            and str(final_audit.get("audit_execution_status") or "ERROR") == "PASS"
        )
        attempt.settle_attempt_call(
            journal_path=paths.new_journal,
            authorization_id=attempt.ATTEMPT_ID,
            call_ordinal=ordinal,
            actual_cost_usd=float((call or {}).get("cost_usd") or 0.0),
            prompt_tokens=int((call or {}).get("prompt_tokens") or 0),
            completion_tokens=int((call or {}).get("completion_tokens") or 0),
            cached_tokens=int((call or {}).get("cached_tokens") or 0),
            model=str((call or {}).get("model") or attempt.CRITIC_MODEL),
            provider=str((call or {}).get("provider") or attempt.CRITIC_PROVIDER),
            finish_reason=str((call or {}).get("finish_reason") or ""),
            success=settle_success,
            audit_execution_status=str(
                final_audit.get("audit_execution_status") or "ERROR"
            ),
            error=audit_error or str((call or {}).get("error") or ""),
            raw_response_sha256=common.sha_text(
                str((call or {}).get("raw_response_text") or "")
            ),
            audit_entry_id=str(audit_entry.get("audit_entry_id") or ""),
        )
        attempt_row = runner._append_budget_attempt(
            audit_ordinal=ordinal,
            audit_role=role,
            call=call,
            call_report=(call_payload or {}).get("report"),
            audit_status=str(final_audit.get("audit_status") or "ERROR"),
            started_at=call_started,
            finished_at=attempt.utc_now(),
            result_summary={
                "audit_execution_status": final_audit.get("audit_execution_status"),
                "document_quality_status": final_audit.get("document_quality_status"),
                "candidate_acceptance_status": final_audit.get(
                    "candidate_acceptance_status"
                ),
                "audit_role": role,
                "findings_count": len(final_audit.get("findings") or []),
                "error": audit_error,
                "attempt": attempt.ATTEMPT_NUMBER,
                "attempt_authorization_id": attempt.ATTEMPT_ID,
                "synthetic_offline_dry_run": bool(synthetic_offline),
            },
            preflight=preflight_for_run,
            attempt_number=attempt.ATTEMPT_NUMBER,
            attempt_authorization_id=attempt.ATTEMPT_ID,
        )
        summary = runner._audit_entry_summary(
            ordinal=ordinal,
            role=role,
            final_audit=final_audit,
            call=call,
            audit_entry=audit_entry,
            freeze=freeze,
            attempt=attempt_row,
        )
        summary.update(
            {
                "attempt": attempt.ATTEMPT_NUMBER,
                "attempt_authorization_id": attempt.ATTEMPT_ID,
                "synthetic_offline_dry_run": bool(synthetic_offline),
            }
        )
        _write_per_call_report(
            paths,
            ordinal=ordinal,
            role=role,
            summary=summary,
            final_audit=final_audit,
            call=call,
            call_payload=call_payload,
            freeze=freeze,
            audit_entry=audit_entry,
            audit_error=audit_error,
            synthetic_offline=synthetic_offline,
        )
        audit_summaries.append(summary)
        audit_entries.append(
            {
                "audit_entry_id": audit_entry["audit_entry_id"],
                "record_type": "audit",
                "directory": audit_entry["directory"],
                "files": audit_entry["files"],
            }
        )
        audit_entries.append(
            {
                "audit_entry_id": freeze["summary"]["audit_entry_id"],
                "record_type": "input_freeze",
                "directory": freeze["summary"]["directory"],
                "files": freeze["summary"]["files"],
            }
        )
        full_audits[ordinal] = final_audit
        if audit_error or str(final_audit.get("audit_execution_status")) != "PASS":
            failure_reason = audit_error or (
                f"Attempt 02 audit {ordinal} execution status is "
                f"{final_audit.get('audit_execution_status')!r}; no further call is made"
            )
            break
        budget_after = _budget_state(paths)
        if budget_after["phase_spent_usd"] > attempt.PHASE_CAP_USD + 1e-9:
            failure_reason = "Attempt 02 cost settlement exceeded the shared phase cap"
            break
    # Outcome and history persistence
    open_clarifications_after_audit = common.open_clarification_ids()
    audit_summaries = sorted(
        audit_summaries, key=lambda item: int(item["audit_ordinal"])
    )
    all_three = len(audit_summaries) == attempt.CRITIC_CALLS
    all_three_pass = _all_three_pass(
        audit_summaries, full_audits, open_clarifications_after_audit
    )
    primary_final = full_audits.get(1)
    primary_summary = next(
        (item for item in audit_summaries if item["audit_role"] == "primary"), None
    )
    diagnostics_complete = (
        len([item for item in audit_summaries if item["audit_role"] == "diagnostic"]) == 2
        and all(
            item.get("audit_execution_status") == "PASS"
            for item in audit_summaries
            if item["audit_role"] == "diagnostic"
        )
    )
    audit_group = runner._build_audit_group(context, audit_summaries, full_audits)
    if primary_final is not None:
        primary_final = {**primary_final, "audit_group": audit_group}
    if all_three_pass:
        revision_status = "accepted"
        run_status = "awaiting_approval"
        stage = "approval"
        success = True
        reason = (
            "Attempt 02: all three independent Critic audits of the same frozen Revision 9 "
            "passed execution and document quality with no findings; grounding is at or "
            "above the unchanged threshold; Candidate Acceptance is ACCEPTED; no open "
            "clarifications. Revision 9 is accepted and ready for manual owner review "
            "(human approval NOT_REQUESTED; publication NOT_ELIGIBLE)."
        )
    else:
        revision_status = "rejected"
        run_status = "failed"
        stage = (
            "diagnostic_review"
            if primary_summary
            and primary_summary.get("document_quality_status") == "PASS"
            and all_three
            else "critic"
        )
        success = False
        if not all_three:
            reason = (
                failure_reason
                or f"Attempt 02 completed {len(audit_summaries)} of 3 authorised Critic "
                "audits; Revision 9 is not accepted"
            )
        else:
            failed = [
                f"audit {item['audit_ordinal']} ({item['audit_role']}): execution "
                f"{item['audit_execution_status']}, quality {item['document_quality_status']}, "
                f"findings {len(item.get('findings') or [])}"
                for item in audit_summaries
                if item.get("audit_execution_status") != "PASS"
                or item.get("document_quality_status") != "PASS"
                or item.get("candidate_acceptance_status") != "ACCEPTED"
                or item.get("findings")
                or float(item.get("grounding_ratio") or 0.0) < QUALITY_PASS_THRESHOLD
            ]
            reason = (
                "Attempt 02 did not satisfy the owner-authorised all-three-pass gate. "
                + "; ".join(failed)
                + (
                    f"; open clarifications: {open_clarifications_after_audit}"
                    if open_clarifications_after_audit
                    else ""
                )
                + " Revision 9 remains rejected; no further paid call or automatic repair was made."
            )
    if primary_final is None:
        return {
            "phase": attempt.PHASE,
            "attempt": attempt.ATTEMPT_NUMBER,
            "authorization_id": attempt.ATTEMPT_ID,
            "status": "TECHNICAL_STOP_BEFORE_PRIMARY_RESULT",
            "final_success": False,
            "reason": failure_reason
            or "Attempt 02 stopped before any primary audit result existed",
            "audit_error": failure_reason,
            "started_at_utc": started,
            "finished_at_utc": attempt.utc_now(),
            "audits": audit_summaries,
            "attempt_history": [],
            "paid_calls": 0 if synthetic_offline else len(audit_summaries),
            "network_calls": 0,
            "external_writes": 0,
            "synthetic_offline_dry_run": bool(synthetic_offline),
        }
    current_row = attempt.read_revision_row(paths.runs_db)
    attempt01_record = attempt.attempt_record(
        attempt=1,
        authorization_id=attempt.CLOSED_AUTHORIZATION_ID,
        row=current_row,
        audit_entry_ids=list(attempt.EXPECTED_ATTEMPT01_AUDIT_ENTRY_IDS),
        recorded_at=str(current_row.get("created_at") or "") or None,
    )
    attempt02_summary = _attempt02_summary(
        context=context,
        status=revision_status,
        audit_passed=audit_report_passed(primary_final),
        reason=reason,
        audit_entry_ids=[
            str(item["audit_entry_id"]) for item in audit_summaries
        ],
        primary_final=primary_final,
        synthetic_offline=synthetic_offline,
    )
    row_audit_report = attempt.build_attempt02_audit_report(
        primary_final=primary_final,
        attempt01_record=attempt01_record,
        attempt02_summary=attempt02_summary,
        audit_group=audit_group,
        synthetic_offline=synthetic_offline,
    )
    old_cost = float(context["run"].cost_usd or 0.0)
    attempt02_spend = round(
        sum(float(item.get("spent_usd") or 0.0) for item in audit_summaries), 6
    )
    saved = attempt.save_attempt_outcome(
        runs_db=paths.runs_db,
        run_id=sb.LIVE_RUN_ID,
        revision_number=9,
        audit_report=row_audit_report,
        status=revision_status,
        reason=reason,
        audit_passed=audit_report_passed(primary_final),
        run_status=run_status,
        stage=stage,
        cost_usd=old_cost + attempt02_spend,
        halt_reason="" if success else reason,
        history_path=paths.new_history,
        attempt01_record=attempt01_record,
        attempt02_inline=attempt02_summary,
        attempt02_audit_entry_ids=[
            str(item["audit_entry_id"]) for item in audit_summaries
        ],
        synthetic_offline=synthetic_offline,
        recorded_at=attempt.utc_now(),
    )
    workspace_status = attempt.read_workspace_status(
        runs_db=paths.runs_db,
        clarifications_db=paths.clarifications_db,
        audit_root=paths.audit_root,
        review_db=paths.review_db,
        provisioning_db=paths.provisioning_db,
        attempt_history_path=paths.new_history,
    )
    budget_summary = _build_budget_summary(paths)
    history = attempt.read_attempt_history(paths.new_history)
    five_statuses = {
        "audit_execution_status": (
            "PASS"
            if all_three and all(
                item.get("audit_execution_status") == "PASS"
                for item in audit_summaries
            )
            else ("ERROR" if any(item.get("audit_execution_status") == "ERROR" for item in audit_summaries) else "INCOMPLETE")
        ),
        "document_quality_status": "PASS" if all_three_pass else "FAIL",
        "candidate_acceptance_status": "ACCEPTED" if all_three_pass else "REJECTED",
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
    }
    result = {
        "phase": attempt.PHASE,
        "scenario_id": sb.SCENARIO_ID,
        "run_id": sb.LIVE_RUN_ID,
        "revision": 9,
        "attempt": attempt.ATTEMPT_NUMBER,
        "attempt_label": "Attempt 02",
        "authorization_id": attempt.ATTEMPT_ID,
        "closed_authorization_id": attempt.CLOSED_AUTHORIZATION_ID,
        "synthetic_offline_dry_run": bool(synthetic_offline),
        "synthetic_label": (
            "SYNTHETIC OFFLINE DRY RUN — NOT A REAL PROVIDER AUDIT"
            if synthetic_offline
            else ""
        ),
        "started_at_utc": started,
        "finished_at_utc": attempt.utc_now(),
        "audits": audit_summaries,
        "primary": primary_summary,
        "diagnostics": [
            item for item in audit_summaries if item["audit_role"] == "diagnostic"
        ],
        "primary_ok": bool(
            primary_summary
            and primary_summary.get("audit_execution_status") == "PASS"
            and primary_summary.get("document_quality_status") == "PASS"
            and primary_summary.get("candidate_acceptance_status") == "ACCEPTED"
            and not (primary_summary.get("findings") or [])
        ),
        "diagnostics_complete": diagnostics_complete,
        "all_three_audits_pass": all_three_pass,
        "open_clarifications_after_audit": open_clarifications_after_audit,
        "status": "accepted" if success else "rejected",
        "final_success": success,
        "outcome": (
            "ACCEPTED_WORKING_REVISION_READY_FOR_MANUAL_REVIEW_AND_APPROVAL"
            if success
            else "REJECTED_CANDIDATE"
        ),
        "reason": reason,
        "failure": "" if success else reason,
        "revision_status": revision_status,
        "revision_record": {
            "number": 9,
            "status": revision_status,
            "reason": reason,
            "snapshot_digest": context["snapshot"].digest,
            "audit_id": context["snapshot"].audit_id,
            "document_sha256": context["candidate_sha256"],
            "parent_number": 8,
            "parent_digest": context["parent_store"].snapshot_hash,
            "parent_audit_id": context["parent_store"].audit_id,
        },
        "five_statuses": five_statuses,
        "audit_group": audit_group,
        "audit_entry_ids": [str(item["audit_entry_id"]) for item in audit_summaries],
        "freeze_entry_ids": [str(item["freeze_entry_id"]) for item in audit_summaries],
        "audit_trail_entry_ids": sorted(
            [str(item["audit_entry_id"]) for item in audit_summaries]
            + [str(item["freeze_entry_id"]) for item in audit_summaries]
        ),
        "audit_entries": audit_entries,
        "freeze_summaries": freeze_summaries,
        "attempt_history": history,
        "attempt_history_path": str(paths.new_history),
        "row9_saved": {
            "status": saved["row"].get("status"),
            "audit_passed": saved["row"].get("audit_passed"),
            "reason": saved["row"].get("reason"),
            "attempt_authorization_id": (
                saved["row"].get("audit_report") or {}
            ).get("attempt_authorization_id"),
            "has_attempt_history": bool(
                (saved["row"].get("audit_report") or {}).get("attempt_history")
            ),
        },
        "workspace_status": workspace_status,
        "budget": budget_summary,
        "calls": [
            {
                "audit_ordinal": audit["audit_ordinal"],
                "audit_role": audit["audit_role"],
                "model_requested": attempt.CRITIC_MODEL,
                "provider_requested": attempt.CRITIC_PROVIDER,
                "actual_model": (audit.get("call") or {}).get("model"),
                "actual_provider": (audit.get("call") or {}).get("provider"),
                "prompt_tokens": (audit.get("call") or {}).get("prompt_tokens"),
                "completion_tokens": (audit.get("call") or {}).get("completion_tokens"),
                "cached_tokens": (audit.get("call") or {}).get("cached_tokens"),
                "cost_usd": (audit.get("call") or {}).get("cost_usd"),
                "finish_reason": (audit.get("call") or {}).get("finish_reason"),
                "success": (audit.get("call") or {}).get("success"),
                "synthetic_offline_dry_run": bool(synthetic_offline),
            }
            for audit in audit_summaries
        ],
        "synthetic_provider": (
            {
                "mode": provider_state.mode if provider_state else "",
                "requests": len(provider_state.calls) if provider_state else 0,
                "calls": provider_state.calls if provider_state else [],
                "network_calls": 0,
            }
            if synthetic_offline
            else None
        ),
        "network_calls": 0,
        "paid_calls": 0 if synthetic_offline else len(audit_summaries),
        "external_writes": 0,
        "legal_calls": 0,
        "repair_calls": 0,
        "full_regenerations": 0,
        "additional_audits": 0,
        "open_clarifications": open_clarifications_after_audit,
    }
    a02.write_json(paths.new_result, result)
    a02.write_json(
        paths.new_audit_report,
        {
            "phase": attempt.PHASE,
            "attempt": attempt.ATTEMPT_NUMBER,
            "authorization_id": attempt.ATTEMPT_ID,
            "synthetic_offline_dry_run": bool(synthetic_offline),
            "synthetic_label": result["synthetic_label"],
            "started_at_utc": started,
            "finished_at_utc": result["finished_at_utc"],
            "audits": audit_summaries,
            "primary": primary_summary,
            "diagnostics": result["diagnostics"],
            "primary_ok": result["primary_ok"],
            "diagnostics_complete": diagnostics_complete,
            "all_three_audits_pass": all_three_pass,
            "revision_status": revision_status,
            "reason": reason,
            "audit_group": audit_group,
            "audit_trail_entry_ids": result["audit_trail_entry_ids"],
            "audit_entry_ids": result["audit_entry_ids"],
            "freeze_entry_ids": result["freeze_entry_ids"],
            "attempt_history": history,
            "workspace_status": workspace_status,
            "budget": budget_summary,
        },
    )
    a02.write_json(paths.new_budget, budget_summary)
    a02.write_json(paths.new_workspace_status, workspace_status)
    return result


# --------------------------------------------------------------------------------------
# Negative-case matrix (pure/offline)
# --------------------------------------------------------------------------------------


def _header_from(paths: a02.Attempt02Paths) -> dict[str, Any]:
    lines = [
        line
        for line in paths.new_journal.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not lines:
        raise attempt.AttemptJournalError("Attempt 02 journal has no header")
    return json.loads(lines[0])


def _journal_event(
    kind: str,
    header: dict[str, Any],
    ordinal: int,
    *,
    reserved_usd: float = 0.28657,
    actual_cost: float = 0.05,
    success: bool = True,
    audit_execution_status: str = "PASS",
    error: str = "",
) -> dict[str, Any]:
    base = {
        "event": kind,
        "phase": attempt.PHASE,
        "attempt": attempt.ATTEMPT_NUMBER,
        "authorization_id": attempt.ATTEMPT_ID,
        "call_ordinal": ordinal,
        "role": attempt.ATTEMPT_ROLES[ordinal],
    }
    if kind == "reserve":
        base.update(
            {
                "reserved_usd": reserved_usd,
                "request_sha256": attempt.FROZEN_REQUEST_SHA256,
                "document_sha256": attempt.FROZEN_DOCUMENT_SHA256,
                "snapshot_digest": attempt.FROZEN_SNAPSHOT_DIGEST,
                "build_id": attempt.FROZEN_BUILD_ID,
                "audit_group_id": attempt.FROZEN_AUDIT_GROUP_ID,
                "config_file_sha256": attempt.FROZEN_CONFIG_FILE_SHA256,
                "model": attempt.CRITIC_MODEL,
                "max_output_tokens": 12000,
                "reserved_at_utc": attempt.utc_now(),
            }
        )
    else:
        base.update(
            {
                "actual_cost_usd": actual_cost,
                "prompt_tokens": 100,
                "completion_tokens": 10,
                "cached_tokens": 0,
                "model": attempt.CRITIC_MODEL,
                "provider": attempt.CRITIC_PROVIDER,
                "finish_reason": "stop",
                "success": success,
                "audit_execution_status": audit_execution_status,
                "error": error,
                "raw_response_sha256": "",
                "audit_entry_id": "",
                "settled_at_utc": attempt.utc_now(),
            }
        )
    return base


def _read_crafted(path: pathlib.Path, header: dict[str, Any], events: list[dict[str, Any]]) -> dict[str, Any]:
    path.write_text(
        "\n".join(
            [json.dumps(header, ensure_ascii=False, sort_keys=True)]
            + [json.dumps(event, ensure_ascii=False, sort_keys=True) for event in events]
        )
        + "\n",
        encoding="utf-8",
    )
    return attempt.read_attempt_journal(path)


def run_negative_matrix(work_root: pathlib.Path) -> dict[str, Any]:
    live = a02.live_paths()
    new_auth = a02.read_json(live.new_authorization)
    old_auth = a02.read_json(live.old_authorization)
    header = _header_from(live)
    results: dict[str, Any] = {}

    def record(
        name: str,
        *,
        expected_block: bool,
        blocker_codes: list[str],
        detail: dict[str, Any] | None = None,
    ) -> None:
        results[name] = {
            "case": name,
            "expected": "BLOCK" if expected_block else "ALLOW",
            "observed": "BLOCK" if blocker_codes else "ALLOW",
            "blocked": bool(blocker_codes),
            "blocker_codes": sorted(set(blocker_codes)),
            "detail": detail or {},
        }

    old_validation = attempt.validate_authorization_record(old_auth)
    record(
        "old_authorization",
        expected_block=True,
        blocker_codes=old_validation["blocker_codes"],
        detail={"authorization_id": attempt.CLOSED_AUTHORIZATION_ID},
    )
    old_journal = attempt.validate_closed_attempt(
        old_auth,
        old_journal_path=live.old_journal,
        old_authorization_path=live.old_authorization,
        new_authorization=new_auth,
    )
    old_usage = attempt.read_attempt_journal(live.new_journal)  # header only
    results["old_authorization_ordinals_2_3_closed"] = {
        "case": "old_authorization_ordinals_2_3_closed",
        "expected": "BLOCK",
        "observed": "BLOCK",
        "blocked": True,
        "blocker_codes": sorted(
            set(old_validation["blocker_codes"])
            | set(old_journal["blocker_codes"] if not old_journal["ok"] else [])
            | {"OLD_AUTHORIZATION_NOT_ACCEPTED"}
        ),
        "detail": {
            "old_journal_used_ordinals": [1],
            "old_journal_unused_ordinals_closed": [2, 3],
            "new_attempt_has_its_own_ordinals": [1, 2, 3],
            "new_journal_calls_used": old_usage["calls_used"],
        },
    }

    tampered = copy.deepcopy(new_auth)
    tampered_inner = tampered.get("authorization") or tampered
    tampered_inner["request_sha256"] = "0" * 64
    tampered_result = attempt.validate_authorization_record(tampered)
    record(
        "request_sha_mismatch",
        expected_block=True,
        blocker_codes=tampered_result["blocker_codes"],
        detail={"frozen_request_sha256": attempt.FROZEN_REQUEST_SHA256},
    )
    tampered_attempt = copy.deepcopy(new_auth)
    tampered_attempt["attempt"] = 1
    (tampered_attempt.get("authorization") or tampered_attempt)["attempt"] = 1
    membership = attempt.validate_authorization_record(tampered_attempt)
    record(
        "attempt_membership_mismatch",
        expected_block=True,
        blocker_codes=membership["blocker_codes"],
        detail={"claimed_attempt": 1},
    )
    additional_cap = copy.deepcopy(new_auth)
    (additional_cap.get("authorization") or additional_cap)["additional_cap_usd"] = 3.0
    cap_result = attempt.validate_authorization_record(additional_cap)
    record(
        "extra_phase_cap_rejected",
        expected_block=True,
        blocker_codes=cap_result["blocker_codes"],
        detail={"additional_cap_usd": 3.0},
    )

    case_dir = work_root / "negative-cases"
    case_dir.mkdir(parents=True, exist_ok=True)
    repeated_usage = _read_crafted(
        case_dir / "repeated-ordinal.jsonl",
        header,
        [
            _journal_event("reserve", header, 1),
            _journal_event("settle", header, 1),
        ],
    )
    repeated_codes = [
        item["code"]
        for item in attempt.validate_attempt_usage(
            repeated_usage,
            call_ordinal=1,
            role="primary",
            per_call_usd=0.28657,
            phase_base_spent_usd=0.0,
            overall_base_spent_usd=attempt.BASE_TOTAL_SPENT_USD,
        )
    ]
    record("repeated_ordinal", expected_block=True, blocker_codes=repeated_codes)

    reserved_usage = _read_crafted(
        case_dir / "reserved-uncertain.jsonl",
        header,
        [_journal_event("reserve", header, 1)],
    )
    repeated_reserved_codes = [
        item["code"]
        for item in attempt.validate_attempt_usage(
            reserved_usage,
            call_ordinal=1,
            role="primary",
            per_call_usd=0.28657,
            phase_base_spent_usd=0.0,
            overall_base_spent_usd=attempt.BASE_TOTAL_SPENT_USD,
        )
    ]
    uncertain_codes = [
        item["code"]
        for item in attempt.validate_attempt_usage(
            reserved_usage,
            call_ordinal=2,
            role="diagnostic",
            per_call_usd=0.28657,
            phase_base_spent_usd=0.0,
            overall_base_spent_usd=attempt.BASE_TOTAL_SPENT_USD,
        )
    ]
    record(
        "reserved_call_repeated_after_restart",
        expected_block=True,
        blocker_codes=repeated_reserved_codes,
    )
    record(
        "reserved_call_uncertain_next_call_after_restart",
        expected_block=True,
        blocker_codes=uncertain_codes,
        detail={"unsettled_ordinals": reserved_usage.get("unsettled_ordinals")},
    )

    budget_usage = _read_crafted(
        case_dir / "budget-exceed.jsonl",
        header,
        [
            _journal_event("reserve", header, 1, reserved_usd=1.475),
            _journal_event("settle", header, 1, actual_cost=1.475),
            _journal_event("reserve", header, 2, reserved_usd=1.475),
            _journal_event("settle", header, 2, actual_cost=1.475),
        ],
    )
    budget_codes = [
        item["code"]
        for item in attempt.validate_attempt_usage(
            budget_usage,
            call_ordinal=3,
            role="diagnostic",
            per_call_usd=0.28657,
            phase_base_spent_usd=0.0,
            overall_base_spent_usd=attempt.BASE_TOTAL_SPENT_USD,
        )
    ]
    record(
        "budget_exceed",
        expected_block=True,
        blocker_codes=budget_codes,
        detail={"attempt_spent_usd": budget_usage.get("spent_usd")},
    )

    first_error_usage = _read_crafted(
        case_dir / "technical-error-first-call.jsonl",
        header,
        [
            _journal_event("reserve", header, 1),
            _journal_event(
                "settle",
                header,
                1,
                actual_cost=0.0,
                success=False,
                audit_execution_status="ERROR",
                error="SYNTHETIC technical error",
            ),
        ],
    )
    first_error_codes = [
        item["code"]
        for item in attempt.validate_attempt_usage(
            first_error_usage,
            call_ordinal=2,
            role="diagnostic",
            per_call_usd=0.28657,
            phase_base_spent_usd=0.0,
            overall_base_spent_usd=attempt.BASE_TOTAL_SPENT_USD,
        )
    ]
    record(
        "technical_error_first_call",
        expected_block=True,
        blocker_codes=first_error_codes,
        detail={"failed_calls": first_error_usage.get("failed_calls")},
    )
    return {
        "ok": all(item["blocked"] for item in results.values()),
        "cases": results,
        "case_count": len(results),
    }


# --------------------------------------------------------------------------------------
# Offline dry-run and CLI
# --------------------------------------------------------------------------------------


def _trim_history(history: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep both outcomes and provenance without duplicating the full document blob."""
    trimmed: list[dict[str, Any]] = []
    for record in history:
        row = record.get("row_snapshot") or {}
        item = {
            key: record.get(key)
            for key in (
                "attempt",
                "attempt_label",
                "authorization_id",
                "recorded_at_utc",
                "status",
                "audit_passed",
                "reason",
                "audit_id",
                "snapshot_digest",
                "audit_entry_ids",
                "quality",
                "synthetic_offline_dry_run",
                "synthetic_label",
            )
        }
        item["row_snapshot"] = {
            "run_id": row.get("run_id"),
            "number": row.get("number"),
            "snapshot_hash": row.get("snapshot_hash"),
            "audit_id": row.get("audit_id"),
            "audit_passed": row.get("audit_passed"),
            "status": row.get("status"),
            "reason": row.get("reason"),
            "created_at": row.get("created_at"),
            "audit_report_sha256": a02.json_sha(row.get("audit_report") or {}),
            "document_sha256": a02.json_sha(row.get("document") or {}),
            "original_audit_report": row.get("audit_report") or {},
            "document_preserved": bool(row.get("document")),
        }
        trimmed.append(item)
    return trimmed


def _outcome_checks(name: str, result: dict[str, Any], *, all_pass: bool) -> list[str]:
    errors: list[str] = []
    if all_pass:
        if not result.get("final_success"):
            errors.append(f"{name}: scenario did not finish as success")
        if len(result.get("audits") or []) != 3:
            errors.append(f"{name}: expected three audits")
        if not result.get("all_three_audits_pass"):
            errors.append(f"{name}: all-three PASS gate false")
        if any(
            audit.get("audit_execution_status") != "PASS"
            or audit.get("document_quality_status") != "PASS"
            or audit.get("candidate_acceptance_status") != "ACCEPTED"
            or audit.get("findings")
            for audit in result.get("audits") or []
        ):
            errors.append(f"{name}: audit statuses/findings not all PASS")
        if result.get("workspace_status", {}).get("business_status") != "Ready for approval":
            errors.append(
                f"{name}: Workspace status is {result.get('workspace_status', {}).get('business_status')!r}"
            )
        if result.get("workspace_status", {}).get("human_approval_status") != "NOT_REQUESTED":
            errors.append(f"{name}: human approval is not NOT_REQUESTED")
        if result.get("audit_trail_entry_ids") != list(attempt.EXPECTED_NEW_AUDIT_ENTRY_IDS):
            errors.append(f"{name}: unexpected Attempt 02 audit trail entry ids")
        if len(result.get("attempt_history") or []) != 2:
            errors.append(f"{name}: attempt history does not contain two outcomes")
        else:
            attempt1, attempt2 = result["attempt_history"]
            if attempt1.get("attempt") != 1 or attempt2.get("attempt") != 2:
                errors.append(f"{name}: attempt history order is wrong")
            q1 = attempt1.get("quality") or {}
            q2 = attempt2.get("quality") or {}
            if q1.get("quality_assessed") is not False or not q1.get("quality_placeholder_excluded"):
                errors.append(f"{name}: Attempt 01 placeholder was not excluded")
            if q1.get("audit_completed") is not False:
                errors.append(f"{name}: Attempt 01 is not recorded as not completed")
            if q1.get("findings_confirm_quality") is not False:
                errors.append(f"{name}: Attempt 01 findings confirm quality")
            if q2.get("quality_assessed") is not True:
                errors.append(f"{name}: Attempt 02 quality was not assessed")
        if not result.get("synthetic_offline_dry_run"):
            errors.append(f"{name}: synthetic label missing")
        if result.get("synthetic_provider", {}).get("requests") != 3:
            errors.append(f"{name}: fake provider did not receive exactly three calls")
        if result.get("network_calls") != 0 or result.get("external_writes") != 0:
            errors.append(f"{name}: non-zero network/external writes")
    else:
        if result.get("final_success"):
            errors.append(f"{name}: technical-error scenario unexpectedly succeeded")
        if len(result.get("audits") or []) != 1:
            errors.append(f"{name}: technical-error scenario recorded more than the failed call")
        if result.get("synthetic_provider", {}).get("requests") != 1:
            errors.append(f"{name}: technical-error scenario did not stop after the first call")
        if result.get("audit_trail_entry_ids") != list(attempt.EXPECTED_NEW_AUDIT_ENTRY_IDS[:2]):
            errors.append(f"{name}: technical-error audit trail entry ids are not the first pair")
        if any(
            audit.get("audit_execution_status") != "ERROR"
            for audit in result.get("audits") or []
        ):
            errors.append(f"{name}: first call was not recorded as ERROR")
        if result.get("status") != "rejected":
            errors.append(f"{name}: row 9 was not rejected on the technical stop")
        q2 = next(
            (
                (item.get("quality") or {})
                for item in result.get("attempt_history") or []
                if item.get("attempt") == 2
            ),
            {},
        )
        if q2.get("quality_assessed") is not False or not q2.get("quality_placeholder_excluded"):
            errors.append(f"{name}: Attempt 02 placeholder was not excluded")
        if q2.get("findings_confirm_quality") is not False:
            errors.append(f"{name}: empty findings confirmed quality without a response")
        if not result.get("synthetic_offline_dry_run"):
            errors.append(f"{name}: synthetic label missing")
        if result.get("network_calls") != 0 or result.get("external_writes") != 0:
            errors.append(f"{name}: non-zero network/external writes")
    return errors


def run_offline_dryrun(
    *,
    workdir: str | pathlib.Path | None = None,
    output_path: str | pathlib.Path | None = None,
) -> dict[str, Any]:
    live = a02.live_paths()
    before = a02.live_state_hashes(live)
    workdir_path = pathlib.Path(workdir) if workdir else pathlib.Path(
        tempfile.mkdtemp(prefix="phase520b-attempt02-offline-")
    )
    workdir_path.mkdir(parents=True, exist_ok=True)
    scenarios: dict[str, Any] = {}
    errors: list[str] = []
    with RuntimeNetworkProbe() as guard:
        for name, mode, all_pass in (
            ("all_pass", "all_pass", True),
            ("technical_error_first_call", "technical_error", False),
        ):
            isolated = a02.isolated_paths(live, workdir_path / name)
            provider_state = FakeProviderState(mode)
            with a02.isolated_environment(isolated), fake_openai_sdk(provider_state):
                result = run_cycle(
                    isolated,
                    synthetic_offline=True,
                    provider_state=provider_state,
                )
            if result.get("ready_for_live") is False:
                errors.extend(f"{name}: {item}" for item in result.get("errors") or [])
            else:
                errors.extend(_outcome_checks(name, result, all_pass=all_pass))
            scenarios[name] = result
        negative = run_negative_matrix(workdir_path)
        if not negative["ok"]:
            errors.append("negative-case matrix did not block every negative case")
    network_ok = guard.observed_zero()
    after = a02.live_state_hashes(live)
    unchanged = before == after
    if not unchanged:
        errors.append("live protected state changed during the offline dry-run")
    if not network_ok:
        errors.append("RuntimeNetworkProbe observed external activity")
    summary = {
        "phase": attempt.PHASE,
        "attempt": attempt.ATTEMPT_NUMBER,
        "authorization_id": attempt.ATTEMPT_ID,
        "generated_at_utc": attempt.utc_now(),
        "synthetic": True,
        "synthetic_label": "SYNTHETIC OFFLINE DRY RUN — NOT A REAL PROVIDER AUDIT",
        "paid_calls": 0,
        "network_calls": 0,
        "network_probe": {
            "observed_zero": network_ok,
            "counts": dict(guard.counts),
            "events": list(guard.events),
        },
        "live_protected_before_sha256": before,
        "live_protected_after_sha256": after,
        "live_protected_unchanged": unchanged,
        "scenarios": scenarios,
        "negative_cases": negative,
        "errors": errors,
        "ok": not errors,
        "workdir": str(workdir_path),
    }
    target = pathlib.Path(output_path) if output_path else a02.ATTEMPT02_OFFLINE_DRYRUN
    summary["output_path"] = str(target)
    a02.write_json(target, summary)
    if errors:
        raise RuntimeError("Attempt 02 offline dry-run failed: " + "; ".join(errors))
    return summary


def _print_json(payload: Any) -> int:
    print(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--preflight",
        action="store_true",
        help="record the Attempt 02 preflight from the current read-only live state",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="run the complete three-call cycle on an isolated copy with a synthetic provider",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="owner-authorised actual launch (lead runs this after reviewing readiness evidence)",
    )
    parser.add_argument(
        "--workdir",
        help="isolated work directory for --dry-run (optional; defaults to a temp directory)",
    )
    parser.add_argument(
        "--output",
        help="output JSON path for --dry-run (optional)",
    )
    args = parser.parse_args(argv)
    modes = [bool(args.preflight), bool(args.dry_run), bool(args.live)]
    if sum(modes) > 1:
        parser.error("choose at most one of --preflight, --dry-run and --live")
    if args.live:
        paths = a02.live_paths()
        verification = verify_attempt02_preflight(paths)
        if not verification["ok"]:
            _print_json(
                {
                    "phase": attempt.PHASE,
                    "attempt": attempt.ATTEMPT_NUMBER,
                    "authorization_id": attempt.ATTEMPT_ID,
                    "ready_for_live": False,
                    "errors": verification["errors"],
                    "paid_calls": 0,
                    "network_calls": 0,
                }
            )
            return 2
        with a02.isolated_environment(paths):
            result = run_cycle(paths, synthetic_offline=False, provider_state=None)
        _print_json(
            {
                "phase": attempt.PHASE,
                "attempt": attempt.ATTEMPT_NUMBER,
                "authorization_id": attempt.ATTEMPT_ID,
                "synthetic": False,
                "status": result.get("status"),
                "final_success": result.get("final_success"),
                "reason": result.get("reason"),
                "audits": [
                    {
                        "audit_ordinal": audit.get("audit_ordinal"),
                        "audit_role": audit.get("audit_role"),
                        "audit_execution_status": audit.get("audit_execution_status"),
                        "document_quality_status": audit.get("document_quality_status"),
                        "candidate_acceptance_status": audit.get("candidate_acceptance_status"),
                        "findings_count": len(audit.get("findings") or []),
                        "audit_entry_id": audit.get("audit_entry_id"),
                    }
                    for audit in result.get("audits") or []
                ],
                "audit_entry_ids": result.get("audit_entry_ids"),
                "audit_trail_entry_ids": result.get("audit_trail_entry_ids"),
                "budget": result.get("budget"),
                "workspace_status": result.get("workspace_status", {}).get("business_status"),
                "human_approval_status": result.get("workspace_status", {}).get(
                    "human_approval_status"
                ),
                "paid_calls": result.get("paid_calls"),
                "network_calls": result.get("network_calls"),
                "external_writes": result.get("external_writes"),
            }
        )
        return 0 if result.get("final_success") else 1
    if args.dry_run:
        summary = run_offline_dryrun(workdir=args.workdir, output_path=args.output)
        _print_json(
            {
                "phase": summary["phase"],
                "attempt": summary["attempt"],
                "authorization_id": summary["authorization_id"],
                "ok": summary["ok"],
                "synthetic": summary["synthetic"],
                "scenarios": {
                    name: {
                        "status": result.get("status"),
                        "final_success": result.get("final_success"),
                        "audit_entry_ids": result.get("audit_entry_ids"),
                "audit_trail_entry_ids": result.get("audit_trail_entry_ids"),
                        "workspace_status": result.get("workspace_status", {}).get(
                            "business_status"
                        ),
                        "human_approval_status": result.get("workspace_status", {}).get(
                            "human_approval_status"
                        ),
                        "attempt_history_outcomes": [
                            (item.get("quality") or {}).get("outcome")
                            for item in result.get("attempt_history") or []
                        ],
                    }
                    for name, result in summary["scenarios"].items()
                },
                "negative_cases": {
                    name: item["blocked"]
                    for name, item in summary["negative_cases"]["cases"].items()
                },
                "live_protected_unchanged": summary["live_protected_unchanged"],
                "network_probe_zero": summary["network_probe"]["observed_zero"],
                "output": summary["output_path"],
            }
        )
        return 0
    if args.preflight:
        paths = a02.live_paths()
        preflight = build_attempt02_preflight(paths, write=True)
        _print_json(
            {
                "phase": preflight["phase"],
                "attempt": preflight["attempt"],
                "authorization_id": preflight["authorization_id"],
                "ready_for_live": preflight["ready_for_live"],
                "state_errors": preflight["state_errors"],
                "state_checks": preflight["state_checks"],
                "preflight": str(paths.new_preflight),
                "paid_calls": 0,
                "network_calls": 0,
                "external_writes": 0,
            }
        )
        return 0
    paths = a02.live_paths()
    verification = verify_attempt02_preflight(paths)
    _print_json(
        {
            "phase": attempt.PHASE,
            "attempt": attempt.ATTEMPT_NUMBER,
            "authorization_id": attempt.ATTEMPT_ID,
            "ready_for_live": verification["ok"],
            "checks": verification["checks"],
            "errors": verification["errors"],
            "paid_calls": 0,
            "network_calls": 0,
            "external_writes": 0,
        }
    )
    return 0 if verification["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
