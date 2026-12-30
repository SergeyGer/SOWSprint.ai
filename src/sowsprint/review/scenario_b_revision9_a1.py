"""Phase 5.20A1 corrected Revision 9 build helpers.

Offline only.  The module builds the corrected 5.20A1 commercial record,
semantic matrix and evidence, applies the idempotent Revision 9 document
pipeline, and provides the single canonical Critic request serializer used by
the new candidate.  It never calls a model, network, store or audit trail.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

from . import scenario_b_live as sbl
from . import scenario_b_revision9 as r9
from .scenario_b_clause_uniqueness import (
    check_document_numbering,
    check_rendered_numbering,
)

ROOT = Path(__file__).resolve().parents[3]
DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"

PHASE = "5.20A1"
PLANNED_PHASE = "5.20B"
COMMERCIAL_RECORD_VERSION = "5.20A1-1"
PREVIOUS_COMMERCIAL_RECORD_VERSION = "5.20A-1"
OWNER_DECISION_RECORD_VERSION = "5.20A-1"
PREVIOUS_OWNER_DECISION_RECORD_VERSION = "5.18A-1"
REVISION_NUMBER = 9
REVISION_INDEX = 8
REVISION_LABEL = "Revision 9"
FIXED_GENERATED_AT = "2026-12-30T10:00:00Z"
PDF_SOURCE_DATE_EPOCH = 1798656000
COMMERCIAL_520A1 = FIXTURES / "commercial-terms-v5.20A1-1.json"
MATRIX_520A1 = FIXTURES / "semantic-support-matrix-v5.20A1-1.json"
EVIDENCE_520A1 = DOCS / "phase5.20a1-evidence.txt"
SESSION_IDS = {
    1: "phase520b-live-1",
    2: "phase520b-live-2",
    3: "phase520b-live-3",
}
AUTHORISATION_ID = "SCENARIO-B-PHASE520B-REV9A1-THREE-CRITIC-AUDITS"


def deep_sorted(value: Any) -> Any:
    """Return ``value`` with dict keys sorted recursively; list order is preserved."""
    if isinstance(value, dict):
        return {key: deep_sorted(value[key]) for key in sorted(value)}
    if isinstance(value, list):
        return [deep_sorted(item) for item in value]
    return value


def canonical_json(value: Any) -> str:
    """Single canonical serializer with fixed separators and sorted object keys."""
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(", ", ": "),
        default=str,
    )


def canonical_sha(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def build_commercial_terms_v520a1(commercial_520a: dict[str, Any]) -> dict[str, Any]:
    """Derive the corrected 5.20A1-1 commercial record from the frozen 5.20A-1 input."""
    commercial = copy.deepcopy(commercial_520a)
    if commercial.get("commercial_record_version") != "5.20A-1":
        raise ValueError("expected the frozen 5.20A-1 commercial record")
    commercial["commercial_record_version"] = COMMERCIAL_RECORD_VERSION
    commercial["previous_commercial_record_version"] = PREVIOUS_COMMERCIAL_RECORD_VERSION
    commercial["previous_commercial_record_file"] = "commercial-terms-v5.20A-1.json"
    commercial["owner_decision_record_version"] = OWNER_DECISION_RECORD_VERSION
    commercial["previous_owner_decision_record_version"] = (
        PREVIOUS_OWNER_DECISION_RECORD_VERSION
    )
    commercial["owner_decision_record"] = "docs/fin-509/phase5.20a-owner-decisions.json"
    commercial["owner_decision_record_history"] = {
        "current": OWNER_DECISION_RECORD_VERSION,
        "current_record_file": "docs/fin-509/phase5.20a-owner-decisions.json",
        "previous": PREVIOUS_OWNER_DECISION_RECORD_VERSION,
        "previous_record_file": "docs/fin-509/phase5.18-owner-decisions.json",
        "historical_records_preserved": True,
    }
    commercial["label"] = (
        "SYNTHETIC TEST FIXTURE — COMMERCIAL TERMS 5.20A1-1 — CORRECTED REVISION 9 "
        "BUILD — NOT A REAL AGREEMENT OR REAL PAYMENT"
    )
    revision_9 = dict(commercial.get("revision_9_owner_decisions") or {})
    revision_9["correction_build"] = "5.20A1"
    revision_9["corrected_owner_decision_record_version"] = OWNER_DECISION_RECORD_VERSION
    revision_9["intermediate_5_20a_document_sha256_preserved"] = (
        "8de7fb5722441cc7e0d31fa7f7adebe3e5dc8d3ffa07b26e60a31347fe9e8868"
    )
    revision_9["intermediate_5_20a_audit_group_id_preserved"] = (
        "audit-group-523da1b7d3364509"
    )
    commercial["revision_9_owner_decisions"] = revision_9
    history = dict(commercial.get("owner_decision_history") or {})
    history.setdefault("phase_5.20a1_correction", "docs/fin-509/phase5.20a1-report.md")
    commercial["owner_decision_history"] = history
    return commercial


def build_semantic_matrix_v520a1(matrix_520a: dict[str, Any]) -> dict[str, Any]:
    matrix = copy.deepcopy(matrix_520a)
    matrix["semantic_verification_version"] = "scenario-b-semantic-support-5.20A1-1"
    matrix["label"] = (
        "SYNTHETIC TEST FIXTURE — SEMANTIC SUPPORT MATRIX 5.20A1-1 — CORRECTED "
        "REVISION 9 — CITATION RELEVANCE, NOT REAL ADVICE"
    )
    return matrix


def build_evidence_v520a1(evidence_520a: str) -> str:
    """Keep the approved Revision 9 evidence text unchanged in a new versioned file."""
    return str(evidence_520a)


def build_inputs(
    *,
    config_path: Path | None = None,
    commercial_path: Path | None = None,
    matrix_path: Path | None = None,
) -> dict[str, Any]:
    inputs = sbl.load_live_inputs()
    commercial_file = commercial_path or COMMERCIAL_520A1
    matrix_file = matrix_path or MATRIX_520A1
    inputs["commercial"] = json.loads(commercial_file.read_text(encoding="utf-8"))
    inputs["semantic_matrix"] = json.loads(matrix_file.read_text(encoding="utf-8"))
    if config_path is not None and config_path.is_file():
        inputs["config"] = json.loads(config_path.read_text(encoding="utf-8"))
    else:
        provisional = copy.deepcopy(inputs["config"])
        provisional["live_config_version"] = "1.9.0-pending-provisional"
        provisional["approved_inputs"] = dict(provisional.get("approved_inputs") or {})
        provisional["approved_inputs"]["commercial_record"] = COMMERCIAL_RECORD_VERSION
        provisional["approved_inputs"]["commercial_terms_file"] = COMMERCIAL_520A1.name
        provisional["approved_inputs"]["commercial_terms_path"] = str(
            COMMERCIAL_520A1.relative_to(ROOT)
        )
        provisional["approved_inputs"]["evidence_block_path"] = str(
            EVIDENCE_520A1.relative_to(ROOT)
        )
        provisional["approved_inputs"]["semantic_support_matrix_file"] = MATRIX_520A1.name
        provisional["approved_inputs"]["semantic_support_matrix_path"] = str(
            MATRIX_520A1.relative_to(ROOT)
        )
        inputs["config"] = provisional
    inputs["root"] = FIXTURES
    return inputs


def apply_current_document(
    corrected_revision_8_document: dict[str, Any],
    commercial: dict[str, Any],
) -> dict[str, Any]:
    """Apply Revision 9 plus the idempotent current sync and verify numbering."""
    from .scenario_b_commercial_sync import synchronise_scenario_b_commercial_text

    document = r9.apply_revision_9_document(corrected_revision_8_document, commercial)
    document = synchronise_scenario_b_commercial_text(document, commercial)["document"]
    numbering = check_document_numbering(document)
    if not numbering["ok"]:
        raise ValueError("numbered clause uniqueness failed: " + json.dumps(numbering["errors"]))
    return document


def build_critic_request(
    inputs: dict[str, Any],
    document: dict[str, Any],
    evidence_block: str,
) -> tuple[list[Any], dict[str, Any]]:
    """Build the single canonical Critic request from a deep-sorted input snapshot."""
    from sowsprint.models import CritiqueReport

    canonical_document = deep_sorted(document)
    canonical_inputs = deep_sorted(inputs)
    messages = r9.critic_messages_revision9(
        canonical_inputs, canonical_document, evidence_block
    )
    prepared = sbl.prepare_with_schema(messages, CritiqueReport)
    request = {
        "schema": "CritiqueReport",
        "node": "critic",
        "model_requested": None,
        "max_tokens_requested": sbl.LIVE_CRITIC_MAX_TOKENS,
        "messages": [
            {"role": str(message.role), "content": str(message.content)}
            for message in prepared
        ],
    }
    return prepared, request


def request_sha(request: dict[str, Any]) -> str:
    return canonical_sha(request)


def verify_prepared_request(
    request: dict[str, Any], frozen_sha: str
) -> dict[str, Any]:
    """Compare a prepared request's canonical hash to the frozen reference."""
    actual = request_sha(request)
    return {
        "ok": actual == frozen_sha,
        "prepared_sha256": actual,
        "frozen_sha256": frozen_sha,
    }


def verify_pre_call(
    request: dict[str, Any],
    frozen_sha: str,
    *,
    config: dict[str, Any],
    expected_provider: str = "openai",
    expected_model: str = "gpt-6.1-terra",
    expected_max_tokens: int | None = None,
) -> dict[str, Any]:
    """Pre-call verifier: prepared request hash plus provider/model/limits separately."""
    expected_max = expected_max_tokens or sbl.LIVE_CRITIC_MAX_TOKENS
    critic = (config.get("models") or {}).get("critic") or {}
    checks = {
        "request_hash_matches_frozen": request_sha(request) == frozen_sha,
        "provider_matches": str(critic.get("provider") or "") == expected_provider,
        "model_matches": str(critic.get("model") or "") == expected_model,
        "max_tokens_matches": request.get("max_tokens_requested") == expected_max,
        "schema_matches": request.get("schema") == "CritiqueReport",
        "node_matches": request.get("node") == "critic",
        "three_messages": len(request.get("messages") or []) == 3,
        "session_id_not_in_request": not any(
            session in json.dumps(request, ensure_ascii=False)
            for session in SESSION_IDS.values()
        ),
    }
    return {
        "ok": all(checks.values()),
        "checks": checks,
        "prepared_sha256": request_sha(request),
        "frozen_sha256": frozen_sha,
        "provider": critic.get("provider"),
        "model": critic.get("model"),
        "max_tokens": request.get("max_tokens_requested"),
    }


def check_request(
    document: dict[str, Any], request: dict[str, Any]
) -> dict[str, Any]:
    text = "\n".join(str(item.get("content") or "") for item in request.get("messages") or [])
    legacy = r9.check_request_content(request)
    numbering = check_rendered_numbering(document, text, label="critic_request")
    checks = dict(legacy["checks"])
    checks["rendered_numbering_unique"] = numbering["ok"]
    return {
        "ok": all(checks.values()) and not legacy["stale_findings"],
        "checks": checks,
        "stale_findings": legacy["stale_findings"],
        "message_count": legacy["message_count"],
        "chars": legacy["chars"],
        "numbering": numbering,
    }


def snapshot_for_current(
    inputs: dict[str, Any],
    document: dict[str, Any],
    evidence_block: str,
) -> dict[str, Any]:
    digests: dict[str, str] = {}
    plan_hashes: dict[str, str] = {}
    audit_ids: dict[str, str] = {}
    for ordinal, session_id in SESSION_IDS.items():
        snapshot = r9.snapshot_for_revision9(
            inputs, document, evidence_block, session_id=session_id
        )
        digests[str(ordinal)] = snapshot.digest
        plan_hashes[str(ordinal)] = snapshot.plan_hash
        audit_ids[str(ordinal)] = snapshot.audit_id
    unique = set(digests.values())
    return {
        "ok": len(unique) == 1,
        "digest": next(iter(unique)) if len(unique) == 1 else None,
        "audit_group_id": (
            "audit-group-" + next(iter(unique))[:16] if len(unique) == 1 else None
        ),
        "session_digests": digests,
        "plan_hashes": plan_hashes,
        "audit_ids": audit_ids,
        "session_ids": {str(key): value for key, value in SESSION_IDS.items()},
        "session_ids_in_shared_fingerprint": False,
        "version": r9.REVISION_NUMBER,
    }


def build_id_for(snapshot_digest: str) -> str:
    return f"scenario-b-revision-9-build-5.20A1-{snapshot_digest[:12]}"


__all__ = [
    "AUTHORISATION_ID",
    "COMMERCIAL_520A1",
    "COMMERCIAL_RECORD_VERSION",
    "EVIDENCE_520A1",
    "FIXED_GENERATED_AT",
    "MATRIX_520A1",
    "OWNER_DECISION_RECORD_VERSION",
    "PHASE",
    "PLANNED_PHASE",
    "apply_current_document",
    "build_commercial_terms_v520a1",
    "build_critic_request",
    "build_evidence_v520a1",
    "build_id_for",
    "build_inputs",
    "build_semantic_matrix_v520a1",
    "canonical_json",
    "canonical_sha",
    "check_request",
    "deep_sorted",
    "request_sha",
    "snapshot_for_current",
    "verify_pre_call",
    "verify_prepared_request",
]
