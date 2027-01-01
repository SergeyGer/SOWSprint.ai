"""Shared constants and deterministic helpers for Phase 5.20B (Revision 9 audits).

No function in this module makes a model or network call.  It only reads the frozen
Scenario B inputs and derives the exact request, snapshot and audit identifiers.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import sys
from datetime import UTC, datetime
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.agents.nodes import _snapshot  # noqa: E402
from sowsprint.agents.prompts import build_critic_messages  # noqa: E402
from sowsprint.config import LLMProvider, get_settings  # noqa: E402
from sowsprint.llm.factory import ModelRouter  # noqa: E402
from sowsprint.models import CritiqueReport  # noqa: E402
from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_audit_trail as trail  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review import scenario_b_revision9_a1 as a1  # noqa: E402
from sowsprint.review import scenario_b_upgrade as upgrade  # noqa: E402
from sowsprint.storage.store import RunStore  # noqa: E402
from sowsprint.telemetry.pricing import SHADOW_PRICE, lookup  # noqa: E402
from sowsprint.telemetry.tracker import estimate_tokens  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
SCENARIO_B = DOCS / "scenario-b"
ARCHIVE = SCENARIO_B / "archive"
AUDIT_ROOT = ROOT / "data" / "scenario_b_live" / "audit-trail"
RUNS_DB = ROOT / sb.LIVE_STORE_PATH
CLARIFICATION_DB = ROOT / sb.LIVE_CLARIFICATION_DB
BUDGET_LEDGER = DOCS / "phase5.12b-budget.json"
CONFIG_PATH = SCENARIO_B / "controlled-live-config-v1.9.0-pending.json"
EVIDENCE_PATH = DOCS / "phase5.20a1-evidence.txt"
REQUEST_PATH = DOCS / "phase5.20a1-critic-request.json"

CANDIDATE_JSON = DOCS / "phase5.20a1-revision-9-candidate.json"
FROZEN_DOCUMENT_SHA256 = (
    "6896fba83059bc202a3c32791977a00b76dab9ec65ecd3cc68d77783eae3c7dc"
)
FROZEN_SNAPSHOT_DIGEST = (
    "d61262794521a6cd3c266f4dbe693add299ec5638f2aec21c22f8f9d0bfb5e85"
)
FROZEN_BUILD_ID = "scenario-b-revision-9-build-5.20A1-d61262794521"
FROZEN_AUDIT_GROUP_ID = "audit-group-d61262794521a6cd"
FROZEN_REQUEST_SHA256 = (
    "1d455c9ea375cb29e8760bcbe48ae8a16cfe51466f2d4252e7bec949cbd7870e"
)
FROZEN_CONFIG_FILE_SHA256 = (
    "d777bd419736ac776d60ae6b7aafbffc74a6804ed6dd245b14987c1f5450817b"
)
CANDIDATE_DOCUMENT_SHA256 = (
    "6896fba83059bc202a3c32791977a00b76dab9ec65ecd3cc68d77783eae3c7dc"
)
PARENT_DOCUMENT_SHA256 = (
    "58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d"
)
PARENT_PRIMARY_ENTRY_ID = "0022-audit-f2d51a2ab527fc2d"
PARENT_TEXT_SOURCE_ENTRY_ID = "0022-audit-f2d51a2ab527fc2d"
PARENT_INPUT_DOCUMENT_SHA256 = (
    "55209d3757cb7e5a98dfd5ba207714544584429f11b1dbc6162f679344e0637d"
)
PARENT_AUDIT_ENTRY_IDS = (
    "0022-audit-f2d51a2ab527fc2d",
    "0024-audit-f2d51a2ab527fc2d",
    "0026-audit-f2d51a2ab527fc2d",
)
PARENT_SNAPSHOT_DIGEST = (
    "44cf6f11bc2ee5c4dd9132e02ae117f282eb7970d99b55a0983620fd4d268ff1"
)

PHASE = "5.20B"
PHASE_AUTHORISATION_ID = "SCENARIO-B-PHASE520B-REV9A1-THREE-CRITIC-AUDITS"
PHASE_CAP_USD = 3.0
APPROVED_BUDGET_USD = 24.0
PRIOR_TOTAL_SPENT_BEFORE_USD = 15.186967
OVERALL_REMAINING_BEFORE_USD = 8.813033
REVISION_NUMBER = 9
DOCUMENT_REVISION_FIELD = 8
PARENT_REVISION_NUMBER = 8
CRITIC_ATTEMPT = 9
CRITIC_MODEL = "gpt-6.1-terra"
CRITIC_PROVIDER = "openai"
CRITIC_SESSION_IDS = {
    1: "phase520b-live-1",
    2: "phase520b-live-2",
    3: "phase520b-live-3",
}
AUDIT_ROLES = {1: "primary", 2: "diagnostic", 3: "diagnostic"}
CRITIC_CALLS_AUTHORISED = 3
LEGAL_MODEL = "claude-opus-5-5"

PREFLIGHT_JSON = DOCS / "phase5.20b-preflight.json"
BASELINE_JSON = DOCS / "phase5.20b-protected-baseline.json"
AUTHORISATION_JSON = DOCS / "phase5.20b-owner-authorization.json"
AUDIT_REPORT_JSON = DOCS / "phase5.20b-audit-report.json"
CALL_CAPTURE = {
    ordinal: DOCS / f"phase5.20b-audit-call-{ordinal}.json"
    for ordinal in (1, 2, 3)
}
AUDIT_REPORT_ORDINAL = {
    ordinal: DOCS / f"phase5.20b-audit-{ordinal}-report.json"
    for ordinal in (1, 2, 3)
}
INPUT_FREEZE_SUMMARY = {
    ordinal: DOCS / f"phase5.20b-input-freeze-{ordinal}.json"
    for ordinal in (1, 2, 3)
}
AUDITED_INPUT_PDF = DOCS / "phase5.20a1-revision-9-candidate.pdf"
LIVE_RESULT_JSON = DOCS / "phase5.20b-live-result.json"
BUDGET_SUMMARY_JSON = DOCS / "phase5.20b-budget.json"
COMPARISON_JSON = DOCS / "phase5.20b-audit-comparison.json"
COMPARISON_MD = DOCS / "phase5.20b-audit-comparison.md"
FINDINGS_JSON = DOCS / "phase5.20b-findings-consolidated.json"
HISTORICAL_AFTER_JSON = DOCS / "phase5.20b-historical-invariants-after.json"
ACCEPTED_PDF = DOCS / "phase5.20b-revision-9-accepted.pdf"
REJECTED_PDF = DOCS / "phase5.20b-revision-9-rejected-candidate.pdf"
FINAL_WORD = DOCS / "phase5.20b-revision-9-word.docx"
REVIEW_REPORT_PDF = DOCS / "phase5.20b-review-report.pdf"
REVIEW_REPORT_DOCX = DOCS / "phase5.20b-review-report.docx"
DRY_RUN_PLAN_JSON = DOCS / "phase5.20b-jira-notion-dry-run-plan.json"
EVIDENCE_SUMMARY_JSON = DOCS / "phase5.20b-evidence-audit-summary.json"
MANDATE_JOURNAL = DOCS / "phase5.20b-call-journal.jsonl"
MANDATE_PREFLIGHT_JSON = DOCS / "phase5.20b-mandate-preflight.json"


def now() -> str:
    return datetime.now(UTC).isoformat()


def read_json(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: pathlib.Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def sha_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


def relative(path: pathlib.Path) -> str:
    return str(path.resolve().relative_to(ROOT.resolve()))


def file_binding(path: pathlib.Path) -> dict[str, Any]:
    return {"path": relative(path), "sha256": sha_file(path)}


def build_state(
    inputs: dict[str, Any],
    candidate: dict[str, Any],
    evidence_block: str,
    *,
    session_id: str = "phase520b-live-1",
) -> dict[str, Any]:
    return {
        "session_id": session_id,
        "run_id": sb.LIVE_RUN_ID,
        "scope": inputs["scope"],
        "blueprint": inputs["blueprint"],
        "jurisdiction": "EU",
        "evidence": evidence_block,
        "critique": None,
        "draft_sow": candidate,
        "tool_calls": inputs["test_plan"]["plan"]["calls"],
        "publication_mode": "dry_run",
        "auto_deploy": False,
        "status": "running",
        "stage": "critic",
        "critique_attempts": CRITIC_ATTEMPT,
        "repair_target": "",
        "repair_history": [],
    }


def required_headings(inputs: dict[str, Any]) -> list[str]:
    return [str(entry["heading"]) for entry in inputs["semantic_matrix"].get("clauses") or []]


def critic_messages(
    inputs: dict[str, Any], candidate: dict[str, Any], evidence_block: str
) -> list[Any]:
    wrapper = sbl.make_critic_wrapper(inputs, build_critic_messages, required_headings(inputs))
    return wrapper(
        candidate,
        evidence_block,
        "EU",
        blueprint=inputs["blueprint"],
        attempt=CRITIC_ATTEMPT,
        required_clauses=required_headings(inputs),
    )


def critic_request(messages: list[Any]) -> dict[str, Any]:
    return {
        "schema": "CritiqueReport",
        "node": "critic",
        "model_requested": None,
        "max_tokens_requested": sbl.LIVE_CRITIC_MAX_TOKENS,
        "messages": [
            {"role": str(message.role), "content": str(message.content)}
            for message in messages
        ],
    }


def settings_for(*, session_budget_usd: float, max_retries: int = 1) -> Any:
    base = get_settings()
    return base.model_copy(
        update={
            "llm_provider": LLMProvider.ANTHROPIC,
            "critic_provider": LLMProvider.OPENAI,
            "reasoning_model": "claude-sonnet-5-5",
            "fast_model": "claude-haiku-5-5",
            "legal_model": LEGAL_MODEL,
            "critic_model": CRITIC_MODEL,
            "dry_run_integrations": True,
            "session_budget_usd": session_budget_usd,
            "max_retries": max_retries,
            "max_critic_retries": 1,
            "state_store_url": f"sqlite:///{RUNS_DB}",
            "log_json": False,
        }
    )


def template_rules(inputs: dict[str, Any]) -> dict[str, Any]:
    from sowsprint.models import SEVERITY_RULES_VERSION
    from sowsprint.review.audit_status import QUALITY_PASS_THRESHOLD

    return {
        "critic_model": CRITIC_MODEL,
        "critic_provider": CRITIC_PROVIDER,
        "critic_max_output_tokens": sbl.LIVE_CRITIC_MAX_TOKENS,
        "max_retries": 1,
        "max_critic_retries": 1,
        "temperature": get_settings().temperature,
        "rules_version": sbl.SCENARIO_B_RULES_VERSION,
        "live_config_id": inputs["config"].get("live_config_id"),
        "live_config_version": inputs["config"].get("live_config_version"),
        "semantic_verification_version": inputs["semantic_matrix"].get(
            "semantic_verification_version"
        ),
        "grounding_formula": "compute_grounding (unchanged)",
        "quality_pass_threshold": QUALITY_PASS_THRESHOLD,
        "grounding_pass_threshold": QUALITY_PASS_THRESHOLD,
        "severity_rules_version": SEVERITY_RULES_VERSION,
        "severity_calibration": "calibrate_severity_decision (unchanged)",
        "required_clause_headings": required_headings(inputs),
        "blueprint_version": inputs["blueprint_fixture"].get("version"),
        "blueprint_sha256": inputs["blueprint_fixture"].get("sha256"),
        "commercial_record_version": inputs["commercial"].get("commercial_record_version"),
        "scenario_b_consistency_checks": list(sb.SCENARIO_B_CONSISTENCY_CHECKS),
        "mandatory_deterministic_checks": [
            "blueprint_conformance",
            "schedule_completeness",
            "scenario_b_semantic_support",
            "scenario_b_commercial_consistency",
            "scenario_b_dependency_circularity",
            "scenario_b_payment_terms_consistency",
            "scenario_b_financial_deadlines",
            "scenario_b_resolved_defect_recurrence",
            "scenario_b_cross_surface_consistency",
            "phase516_mandatory_checks",
            "phase517_mandatory_checks",
            "phase518_cf01_cf02_checks",
            "pdf_consistency",
        ],
        "offline_mock_audit_excluded": True,
        "reference_sow_excluded": True,
        "expected_verdict_excluded": True,
        "phase": PHASE,
    }


def critic_estimate(
    messages: list[Any],
    *,
    phase_remaining: float,
    overall_remaining: float,
    calls: int = CRITIC_CALLS_AUTHORISED,
) -> dict[str, Any]:
    settings = settings_for(session_budget_usd=phase_remaining)
    prepared = sbl.prepare_with_schema(messages, CritiqueReport)
    prompt_text = "\n".join(str(message.content) for message in prepared)
    input_tokens = estimate_tokens(prompt_text) + 256
    max_output = ModelRouter(CRITIC_SESSION_IDS[1], settings).max_tokens_for("critic")
    price = lookup(CRITIC_MODEL)
    actual_worst = price.cost(input_tokens, max_output)
    shadow_worst = SHADOW_PRICE.cost(input_tokens, max_output)
    worst_case = round(max(actual_worst, shadow_worst), 6)
    worst_case_total = round(worst_case * calls, 6)
    return {
        "messages": len(prepared),
        "calls": calls,
        "input_chars": len(prompt_text),
        "input_tokens_estimate": input_tokens,
        "model": CRITIC_MODEL,
        "provider": CRITIC_PROVIDER,
        "price_per_million": {
            "input_usd": price.input_per_mtok,
            "output_usd": price.output_per_mtok,
            "cached_input_usd": price.cached_input_per_mtok,
        },
        "max_output_tokens": max_output,
        "actual_price_worst_case_usd": round(actual_worst, 6),
        "shadow_price_worst_case_usd": round(shadow_worst, 6),
        "worst_case_usd": worst_case,
        "worst_case_total_usd": worst_case_total,
        "fits_phase_cap": worst_case_total <= phase_remaining + 1e-9,
        "fits_overall_budget": worst_case_total <= overall_remaining + 1e-9,
    }


def open_clarification_ids() -> list[str]:
    """Open clarifications in the private Scenario B clarification database (read-only)."""
    import sqlite3

    if not CLARIFICATION_DB.is_file():
        return []
    uri = CLARIFICATION_DB.resolve().as_uri() + "?mode=ro&immutable=1"
    with sqlite3.connect(uri, uri=True) as connection:
        rows = connection.execute(
            "SELECT request_id FROM clarification_requests WHERE run_id = ? "
            "AND status IN ('open', 'partially_answered') ORDER BY request_id",
            (sb.LIVE_RUN_ID,),
        ).fetchall()
    return [str(row[0]) for row in rows]


def parent_separation() -> dict[str, Any]:
    """Record the Revision 7 primary verdict / text-source separation explicitly."""
    records = {
        str(record["audit_entry_id"]): record for record in trail.list_audit_records(AUDIT_ROOT)
    }
    entries: dict[str, Any] = {}
    for entry_id in PARENT_AUDIT_ENTRY_IDS:
        record = records.get(entry_id)
        if record is None:
            raise RuntimeError(f"parent audit entry {entry_id} is missing")
        verdict_path = pathlib.Path(str(record["directory"])) / "final-verdict.json"
        verdict = read_json(verdict_path)
        entries[entry_id] = {
            "audit_entry_id": entry_id,
            "audit_role": (record.get("identifiers") or {}).get("audit_role"),
            "audit_id": record.get("audit_id"),
            "audit_group_id": (record.get("identifiers") or {}).get("audit_group_id"),
            "input_document_sha256": record.get("input_document_sha256"),
            "input_document_file_sha256": (record.get("files") or {}).get(
                "input-document.json"
            ),
            "document_sha256": sb.canonical_digest(
                read_json(pathlib.Path(str(record["directory"])) / "input-document.json")
            ),
            "audit_execution_status": verdict.get("audit_execution_status"),
            "document_quality_status": verdict.get("document_quality_status"),
            "candidate_acceptance_status": verdict.get("candidate_acceptance_status"),
            "audit_status": verdict.get("audit_status"),
            "quality_score": verdict.get("quality_score"),
            "grounding_ratio": verdict.get("grounding_ratio"),
            "findings_count": len(verdict.get("findings") or []),
        }
    input_hashes = {item["input_document_file_sha256"] for item in entries.values()}
    input_document_sha_hashes = {item["input_document_sha256"] for item in entries.values()}
    document_hashes = {item["document_sha256"] for item in entries.values()}
    primary = entries[PARENT_PRIMARY_ENTRY_ID]
    source = entries[PARENT_TEXT_SOURCE_ENTRY_ID]
    return {
        "parent_revision": PARENT_REVISION_NUMBER,
        "parent_document_sha256": PARENT_DOCUMENT_SHA256,
        "primary_verdict": {
            "audit_entry_id": PARENT_PRIMARY_ENTRY_ID,
            "audit_id": primary["audit_id"],
            "audit_role": primary["audit_role"],
            "audit_status": primary["audit_status"],
            "audit_execution_status": primary["audit_execution_status"],
            "document_quality_status": primary["document_quality_status"],
            "candidate_acceptance_status": primary["candidate_acceptance_status"],
            "findings_count": primary["findings_count"],
        },
        "document_text_source": {
            "audit_entry_id": PARENT_TEXT_SOURCE_ENTRY_ID,
            "audit_id": source["audit_id"],
            "audit_role": source["audit_role"],
            "note": (
                "Used exclusively as the source of the byte-identical Revision 8 document text; "
                "its diagnostic verdict is not the parent verdict."
            ),
        },
        "entries": entries,
        "parent_audit_inputs_byte_identical": len(input_hashes) == 1,
        "parent_audit_input_hashes_equal": len(input_document_sha_hashes) == 1,
        "parent_audit_documents_equal": len(document_hashes) == 1,
        "common_input_document_sha256": sorted(input_hashes)[0],
        "common_document_sha256": sorted(document_hashes)[0],
        "matches_declared_parent_input": input_hashes
        == {PARENT_INPUT_DOCUMENT_SHA256},
        "matches_declared_parent_document": document_hashes == {PARENT_DOCUMENT_SHA256},
        "primary_verdict_is_0022": primary["audit_role"] == "primary" and PARENT_PRIMARY_ENTRY_ID.startswith("0022-"),
        "text_source_is_0022": source["audit_entry_id"] == PARENT_TEXT_SOURCE_ENTRY_ID and PARENT_TEXT_SOURCE_ENTRY_ID.startswith("0022-"),
    }


def load_primary_parent_verdict() -> dict[str, Any]:
    record = trail.load_audit_record(AUDIT_ROOT, PARENT_PRIMARY_ENTRY_ID)
    verdict = read_json(pathlib.Path(str(record["directory"])) / "final-verdict.json")
    store = RunStore.from_url(f"sqlite:///{RUNS_DB}")
    row = store.get_revision(sb.LIVE_RUN_ID, PARENT_REVISION_NUMBER)
    if row is None:
        raise RuntimeError("Scenario B store has no Revision 8 row")
    group = (row.audit_report or {}).get("audit_group")
    if group:
        verdict = {**verdict, "audit_group": group}
    return verdict


def load_context() -> dict[str, Any]:
    inputs = a1.build_inputs(config_path=CONFIG_PATH)
    artifact = upgrade.load_candidate_artifact(CANDIDATE_JSON)
    candidate = artifact["document"]
    candidate_sha = sb.canonical_digest(candidate)
    if candidate_sha != CANDIDATE_DOCUMENT_SHA256:
        raise RuntimeError("Revision 9 candidate document does not match the frozen SHA")
    parent_saved = upgrade.load_saved_revision_document(
        revision_number=PARENT_REVISION_NUMBER, audit_root=AUDIT_ROOT
    )
    parent_document = parent_saved["document"]
    if sb.canonical_digest(parent_document) != PARENT_DOCUMENT_SHA256:
        raise RuntimeError("saved parent Revision 8 document does not match the frozen SHA")
    store = RunStore.from_url(f"sqlite:///{RUNS_DB}")
    parent_store = store.get_revision(sb.LIVE_RUN_ID, PARENT_REVISION_NUMBER)
    run = store.get_run(sb.LIVE_RUN_ID)
    if parent_store is None:
        raise RuntimeError("Scenario B store has no Revision 8 row")
    if run is None:
        raise RuntimeError("Scenario B run record is missing")
    evidence_block = EVIDENCE_PATH.read_text(encoding="utf-8")
    _built, evidence_result, chunks = sbl.build_evidence(inputs)
    deep_inputs = a1.deep_sorted(inputs)
    deep_candidate = a1.deep_sorted(candidate)
    state = build_state(
        deep_inputs,
        deep_candidate,
        evidence_block,
        session_id=CRITIC_SESSION_IDS[1],
    )
    snapshot = _snapshot(state)
    if snapshot.digest != a1.snapshot_for_current(
        inputs, candidate, evidence_block
    )["digest"]:
        raise RuntimeError("snapshot digest does not match the frozen Revision 9 snapshot")
    return {
        "inputs": inputs,
        "deep_inputs": deep_inputs,
        "artifact": artifact,
        "candidate": candidate,
        "deep_candidate": deep_candidate,
        "candidate_sha256": candidate_sha,
        "parent_saved": parent_saved,
        "parent_document": parent_document,
        "parent_audit": load_primary_parent_verdict(),
        "parent_store": parent_store,
        "run": run,
        "evidence_block": evidence_block,
        "evidence_result": evidence_result,
        "chunks": chunks,
        "state": state,
        "snapshot": snapshot,
        "parent_separation": parent_separation(),
    }


def audit_group_id(context: dict[str, Any]) -> str:
    return "audit-group-" + str(context["snapshot"].digest)[:16]


def prepare_with_schema_and_request(
    inputs: dict[str, Any], candidate: dict[str, Any], evidence_block: str
) -> tuple[list[Any], dict[str, Any]]:
    # The canonical Critic request renders deep-sorted inputs/document.  The
    # run state must use the same ordering or the paid request would not match
    # the frozen request SHA.
    canonical_inputs = a1.deep_sorted(inputs)
    canonical_candidate = a1.deep_sorted(candidate)
    messages = critic_messages(canonical_inputs, canonical_candidate, evidence_block)
    prepared = sbl.prepare_with_schema(messages, CritiqueReport)
    return prepared, critic_request(prepared)


# --------------------------------------------------------------------------------------
# Historical invariants (shared by prepare and post-run verification)
# --------------------------------------------------------------------------------------

EXCLUDED_HISTORICAL_DOC_PREFIXES = (
    "docs/fin-509/workspace-",
)


def _historical_doc_paths(root: pathlib.Path) -> list[pathlib.Path]:
    """Prior Phase 5 reports and Scenario B fixtures; excludes other agents' workspace docs."""
    paths: set[pathlib.Path] = set()
    for path in sorted((DOCS).glob("phase5.*")):
        if path.name.startswith("phase5.20b"):
            continue
        if path.is_file():
            paths.add(path)
        else:
            paths.update(item for item in path.rglob("*") if item.is_file())
    for name in ("scenario-b",):
        base = DOCS / name
        paths.update(item for item in base.rglob("*") if item.is_file())
    for item in sorted((ROOT / "tests" / "fixtures" / "phase518_rev7").rglob("*")):
        if item.is_file():
            paths.add(item)
    return sorted(paths)


def historical_state() -> dict[str, Any]:
    """Fingerprint every historical invariant this phase must preserve."""
    docs = {
        relative(path): sha_file(path) for path in _historical_doc_paths(ROOT)
    }
    audit_entries: dict[str, Any] = {}
    for record in trail.list_audit_records(AUDIT_ROOT):
        entry_id = str(record["audit_entry_id"])
        if entry_id[:4] > "0026":
            continue
        directory = pathlib.Path(str(record["directory"]))
        audit_entries[entry_id] = {
            "record_type": record.get("record_type", ""),
            "audit_role": (record.get("identifiers") or {}).get("audit_role"),
            "audit_id": record.get("audit_id"),
            "input_document_sha256": record.get("input_document_sha256"),
            "files": {
                name: sha_file(directory / name)
                for name in sorted(record.get("files") or {})
            },
            "provenance_sha256": sha_file(pathlib.Path(str(record["path"]))),
        }
    store = RunStore.from_url(f"sqlite:///{RUNS_DB}")
    revisions = {}
    for number in range(1, PARENT_REVISION_NUMBER + 1):
        row = store.get_revision(sb.LIVE_RUN_ID, number)
        revisions[str(number)] = (
            {
                "sha256": canonical(row.__dict__),
                "number": row.number,
                "status": row.status,
                "audit_id": row.audit_id,
                "snapshot_hash": row.snapshot_hash,
                "parent_number": row.parent_number,
                "parent_digest": row.parent_digest,
                "parent_audit_id": row.parent_audit_id,
            }
            if row is not None
            else None
        )
    run = store.get_run(sb.LIVE_RUN_ID)
    clarifications = {}
    if CLARIFICATION_DB.is_file():
        import sqlite3

        uri = CLARIFICATION_DB.resolve().as_uri() + "?mode=ro&immutable=1"
        with sqlite3.connect(uri, uri=True) as connection:
            connection.row_factory = sqlite3.Row
            rows = [
                dict(row)
                for row in connection.execute(
                    "SELECT * FROM clarification_requests WHERE run_id = ? ORDER BY request_id",
                    (sb.LIVE_RUN_ID,),
                )
            ]
        # ``applied_revision`` is a schema addition made by the existing clarification store.
        # The historical row values are compared without it, so an added default column cannot
        # masquerade as a change to an answered row.
        for row in rows:
            row.pop("applied_revision", None)
        clarifications = {
            "rows": {str(row["request_id"]): canonical(row) for row in rows},
            "open_count": sum(
                1 for row in rows if row["status"] in {"open", "partially_answered"}
            ),
        }
    ledger = read_json(BUDGET_LEDGER)
    return {
        "generated_at_utc": now(),
        "historical_documents": docs,
        "audit_trail_entries": audit_entries,
        "store_revisions": revisions,
        "run_immutable_fields": (
            {
                key: getattr(run, key)
                for key in (
                    "run_id",
                    "title",
                    "owner_id",
                    "reviewer_id",
                    "publication_mode",
                    "jurisdiction",
                    "customer_scope",
                    "created_at",
                )
            }
            if run is not None
            else {}
        ),
        "clarifications": clarifications,
        "scenario_a": {
            "data/runs.db": sha_file(ROOT / "data" / "runs.db"),
            "data/clarifications.db": sha_file(ROOT / "data" / "clarifications.db"),
        },
        "budget_prior": {
            "attempts": ledger.get("attempts") or [],
            "attempts_sha256": canonical(ledger.get("attempts") or []),
            "phase_authorisations": ledger.get("phase_authorisations") or [],
            "phase_authorisations_sha256": canonical(
                ledger.get("phase_authorisations") or []
            ),
            "cap_usd": ledger.get("cap_usd"),
            "prior_total_spent_before_phase519": PRIOR_TOTAL_SPENT_BEFORE_USD,
            "overall_remaining_before_phase519": OVERALL_REMAINING_BEFORE_USD,
        },
    }


def compare_historical(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    for path, digest in (before.get("historical_documents") or {}).items():
        if path == "docs/fin-509/phase5.12b-budget.json":
            # Append-only accounting: prior rows are checked separately below.
            continue
        if (after.get("historical_documents") or {}).get(path) != digest:
            errors.append(f"historical document changed or removed: {path}")
    for entry_id, expected in (before.get("audit_trail_entries") or {}).items():
        current = (after.get("audit_trail_entries") or {}).get(entry_id)
        if current is None:
            errors.append(f"historical audit-trail entry removed: {entry_id}")
        elif current != expected:
            errors.append(f"historical audit-trail entry changed: {entry_id}")
    for number, expected in (before.get("store_revisions") or {}).items():
        current = (after.get("store_revisions") or {}).get(number)
        if current != expected:
            errors.append(f"historical Scenario B revision row changed: {number}")
    if before.get("run_immutable_fields") != after.get("run_immutable_fields"):
        errors.append("Scenario B run immutable fields changed")
    for request_id, expected in (
        (before.get("clarifications") or {}).get("rows") or {}
    ).items():
        current = ((after.get("clarifications") or {}).get("rows") or {}).get(request_id)
        if current is None:
            errors.append(f"historical Scenario B clarification row removed: {request_id}")
        elif current != expected:
            errors.append(f"historical Scenario B clarification row changed: {request_id}")
    if before.get("scenario_a") != after.get("scenario_a"):
        errors.append("Scenario A or main database hash changed")
    prior = before.get("budget_prior") or {}
    current_prior = after.get("budget_prior") or {}
    if (current_prior.get("attempts") or [])[: len(prior.get("attempts") or [])] != (
        prior.get("attempts") or []
    ):
        errors.append("historical budget-ledger attempt rows changed")
    if (current_prior.get("phase_authorisations") or [])[: len(
        prior.get("phase_authorisations") or []
    )] != (prior.get("phase_authorisations") or []):
        errors.append("historical budget-ledger authorisation rows changed")
    if current_prior.get("cap_usd") != prior.get("cap_usd"):
        errors.append("budget-ledger continuation cap changed")
    return {
        "ok": not errors,
        "errors": errors,
        "historical_documents_checked": len(before.get("historical_documents") or {}),
        "audit_entries_checked": len(before.get("audit_trail_entries") or {}),
        "store_revisions_checked": len(before.get("store_revisions") or {}),
        "scenario_a_checked": before.get("scenario_a"),
        "append_only_budget_ledger_excluded": True,
    }
