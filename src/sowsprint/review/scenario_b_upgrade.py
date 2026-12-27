"""Deterministic Scenario B Revision 3/4 assembly from the saved parents.

Revision 4 (Phase 5.14B) is the single-field correction of the Revision 3
``intellectual_property`` contradiction, rendered from the commercial record together with
every other derived liability text field.

Phase 5.13A records synthetic owner decisions B7 to B9.  Phase 5.13C may repair the saved
Revision 2 only through a targeted structured repair or, when deterministic assembly is
enough, go straight to a fresh audit.  This module provides that deterministic assembly:

* it reads the exact saved Revision 2 input from the immutable audit trail (read-only);
* it applies only the clauses and commercial fields affected by B7-B9 from the approved
  fixture templates and the structured commercial parameters;
* it attaches the approved payment schedule, Schedule 1, Schedule 2 and evidence list through
  the existing deterministic live normaliser;
* it leaves every other clause and narrative field from the parent untouched; and
* it returns the exact expected-change sets needed by Candidate Acceptance.

It makes no model, network or database call, and it does not write any historical audit or
status record.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

from .scenario_b import sow_change_summary
from .scenario_b_audit_trail import artifact_path, list_audit_records, load_audit_record
from .scenario_b_commercial_sync import synchronise_scenario_b_commercial_text
from .scenario_b_fixtures import canonical_digest
from .scenario_b_live import (
    load_live_inputs,
    normalize_generated_document,
    validate_live_document,
)
from .scenario_b_rules import APPROVED_IP_LIABILITY_STATEMENT

REVISION_3_CHANGED_CLAUSES = frozenset({"6", "7", "9", "10", "15", "17"})
REVISION_3_CHANGED_FIELDS = frozenset(
    {
        "payment_schedule",
        "schedules",
        "retrieved_evidence_ids",
        "change_control",
        "data_protection",
        "termination",
        "compliance_notes",
        "executive_summary",
        "assumptions_and_dependencies",
    }
)
REVISION_3_DOCUMENT_REVISION = 2
REVISION_3_RECORD_REVISION = 3
REVISION_4_CHANGED_CLAUSES = frozenset()
REVISION_4_CHANGED_FIELDS = frozenset({"intellectual_property"})
REVISION_4_DOCUMENT_REVISION = 3
REVISION_4_RECORD_REVISION = 4
REVISION_4_GENERATED_AT = "2026-12-26T09:30:00Z"
#: Phase 5.15B Revision 5.  The expected sets are bound by the builder and Candidate
#: Acceptance; any other change is a material regression.
REVISION_5_CHANGED_CLAUSES = frozenset({"3", "4", "5", "6", "7", "8", "15"})
REVISION_5_CHANGED_FIELDS = frozenset(
    {
        "blueprint_version",
        "blueprint_sha256",
        "payment_schedule",
        "schedules",
        "schedule_basis",
        "assumptions_and_dependencies",
        "executive_summary",
        "compliance_notes",
        "acceptance_process",
        "termination",
        "change_control",
    }
)
REVISION_5_DOCUMENT_REVISION = 4
REVISION_5_RECORD_REVISION = 5
REVISION_5_GENERATED_AT = "2026-12-26T13:10:00Z"
#: Phase 5.16B Revision 6.  The expected sets are bound by the builder and Candidate
#: Acceptance; any other change is a material regression.
REVISION_6_CHANGED_CLAUSES = frozenset({"2", "3", "4", "5", "7", "10", "15"})
REVISION_6_CHANGED_FIELDS = frozenset(
    {
        "acceptance_process",
        "assumptions_and_dependencies",
        "blueprint_sha256",
        "blueprint_version",
        "change_control",
        "compliance_notes",
        "data_protection",
        "executive_summary",
        "payment_schedule",
        "schedule_basis",
        "schedules",
        "termination",
    }
)
REVISION_6_DOCUMENT_REVISION = 5
REVISION_6_RECORD_REVISION = 6
REVISION_6_GENERATED_AT = "2026-12-26T14:30:00Z"
#: Phase 5.17C Revision 7.  The expected sets are bound by the builder and Candidate
#: Acceptance; any other change is a material regression.
REVISION_7_CHANGED_CLAUSES = frozenset({"1", "2", "3", "4", "5", "6", "7", "10", "15"})
REVISION_7_CHANGED_FIELDS = frozenset(
    {
        "acceptance_pack_statement",
        "acceptance_process",
        "assumptions_and_dependencies",
        "blueprint_sha256",
        "blueprint_version",
        "change_control",
        "compliance_notes",
        "data_protection",
        "executive_summary",
        "payment_schedule",
        "revision_index",
        "revision_label",
        "revision_number",
        "schedule_basis",
        "schedules",
        "termination",
    }
)
REVISION_7_DOCUMENT_REVISION = 6
REVISION_7_RECORD_REVISION = 7
REVISION_7_GENERATED_AT = "2026-12-26T22:00:00Z"
#: Phase 5.18 Revision 8.  The expected sets are bound by the builder and Candidate
#: Acceptance; any other change is a material regression.
REVISION_8_CHANGED_CLAUSES = frozenset({"2", "3", "5", "7"})
REVISION_8_CHANGED_FIELDS = frozenset(
    {
        "acceptance_process",
        "assumptions_and_dependencies",
        "blueprint_sha256",
        "blueprint_version",
        "change_control",
        "compliance_notes",
        "executive_summary",
        "revision_index",
        "revision_label",
        "revision_number",
        "schedules",
    }
)
REVISION_8_DOCUMENT_REVISION = 7
REVISION_8_RECORD_REVISION = 8
REVISION_8_GENERATED_AT = "2026-12-28T09:00:00Z"
HISTORICAL_ARCHIVE_FILES = {
    "5.16A-1": "commercial-terms-v5.16A-1.json",
    "5.15A-1": "commercial-terms-v5.15A-1.json",
    "5.14B-1": "commercial-terms-v5.14B-1.json",
    "5.13A-2": "commercial-terms-v5.13A-2.json",
}
HISTORICAL_BLUEPRINT_FILE = "technical-blueprint-v1.0.0.json"
HISTORICAL_SEMANTIC_FILE = "semantic-support-matrix-v5.13B-1.json"
HISTORICAL_MANIFEST_FILE = "synthetic-evidence-sources-v5.14B-1.json"
HISTORICAL_CONFIRMATIONS_FILE = "synthetic-confirmations-v5.14B-1.json"
HISTORICAL_CONFIG_FILE = "controlled-live-config-v1.1.0.json"
HISTORICAL_TEMPLATE_FILE = "sow-revision-2-candidate-v5.14B-1.json"
LIVE_AUDIT_ROOT = Path("data") / "scenario_b_live" / "audit-trail"


def repository_root() -> Path:
    return Path(__file__).resolve().parents[3]


def live_audit_trail_root(root: str | Path | None = None) -> Path:
    if root is not None:
        return Path(root)
    return repository_root() / LIVE_AUDIT_ROOT


def load_saved_revision_document(
    *, revision_number: int = 2, audit_root: str | Path | None = None
) -> dict[str, Any]:
    """Load the exact saved input document for a live revision, without modifying history."""
    root = live_audit_trail_root(audit_root)
    records = list_audit_records(root)
    matching = [
        record
        for record in records
        if int((record.get("identifiers") or {}).get("revision") or 0) == revision_number
    ]
    if not matching:
        raise FileNotFoundError(f"no saved Scenario B live revision {revision_number} in {root}")
    record = sorted(
        matching, key=lambda item: str(item.get("audit_entry_id") or "")
    )[-1]
    entry_id = str(record["audit_entry_id"])
    loaded = load_audit_record(root, entry_id)
    path = artifact_path(root, entry_id, "input_document")
    document = json.loads(path.read_text(encoding="utf-8"))
    return {
        "document": document,
        "audit_entry_id": entry_id,
        "audit_id": loaded.get("audit_id") or "",
        "snapshot_digest": (loaded.get("identifiers") or {}).get("snapshot_hash") or "",
        "input_document_sha256": loaded.get("input_document_sha256") or "",
        "document_sha256": canonical_digest(document),
        "source_path": str(path),
    }


def _replace_summary_lines(executive_summary: str) -> str:
    """Update the liability and termination bullets while preserving the rest of the summary."""
    text = str(executive_summary or "")
    liability = (
        "- Liability: a fixed general aggregate cap of USD 480,000 and one combined increased "
        "aggregate cap of USD 960,000 for data-protection, IP and confidentiality breaches; "
        "total limited liability across all categories does not exceed USD 960,000, the same "
        "damage is counted once and the caps are not additive."
    )
    termination = (
        "- Termination: pro-rata termination for convenience, with P1 earned only after "
        "kick-off and initial Blueprint recording and a final reconciliation that produces an "
        "additional invoice, no invoice or a Credit Note; maximum aggregate earned USD 480,000."
    )
    text = re.sub(r"(?m)^- Liability:.*$", lambda _match: liability, text)
    text = re.sub(r"(?m)^- Termination:.*$", lambda _match: termination, text)
    return text


def _archive_dir() -> Path:
    return repository_root() / "docs" / "fin-509" / "scenario-b" / "archive"


def _read_archive_json(name: str) -> dict[str, Any]:
    path = _archive_dir() / name
    if not path.is_file():
        raise FileNotFoundError(f"historical Scenario B archive file is missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _approval_template() -> dict[str, Any]:
    """Historical template clauses for deterministic Revision 3 rebuilds.

    The active offline candidate advances with the owner decisions, but the Revision 3 hash
    must remain stable.  The pre-5.15 candidate is therefore archived byte-for-byte.
    """
    return _read_archive_json(HISTORICAL_TEMPLATE_FILE)["document"]


def _revision_3_historical_inputs(live_inputs: dict[str, Any] | None) -> dict[str, Any]:
    """Use the archived Revision 3 commercial record and fixed inputs for a rebuild."""
    inputs = live_inputs or load_live_inputs()
    if (inputs.get("commercial") or {}).get("commercial_record_version") == "5.13A-2":
        return inputs
    historical = copy.deepcopy(inputs)
    historical["commercial"] = _read_archive_json(HISTORICAL_ARCHIVE_FILES["5.13A-2"])
    blueprint_fixture = _read_archive_json(HISTORICAL_BLUEPRINT_FILE)
    historical["blueprint_fixture"] = blueprint_fixture
    historical["blueprint"] = blueprint_fixture["blueprint"]
    historical["manifest"] = _read_archive_json(HISTORICAL_MANIFEST_FILE)
    historical["semantic_matrix"] = _read_archive_json(HISTORICAL_SEMANTIC_FILE)
    historical["confirmations"] = _read_archive_json(HISTORICAL_CONFIRMATIONS_FILE)
    historical["config"] = _read_archive_json(HISTORICAL_CONFIG_FILE)
    return historical


def _revision_4_historical_inputs(live_inputs: dict[str, Any] | None) -> dict[str, Any]:
    """Use the archived Revision 4 commercial record and fixed inputs for a rebuild."""
    inputs = live_inputs or load_live_inputs()
    if (inputs.get("commercial") or {}).get("commercial_record_version") == "5.14B-1":
        return inputs
    historical = copy.deepcopy(inputs)
    historical["commercial"] = _read_archive_json(HISTORICAL_ARCHIVE_FILES["5.14B-1"])
    blueprint_fixture = _read_archive_json(HISTORICAL_BLUEPRINT_FILE)
    historical["blueprint_fixture"] = blueprint_fixture
    historical["blueprint"] = blueprint_fixture["blueprint"]
    historical["manifest"] = _read_archive_json(HISTORICAL_MANIFEST_FILE)
    historical["semantic_matrix"] = _read_archive_json(HISTORICAL_SEMANTIC_FILE)
    historical["confirmations"] = _read_archive_json(HISTORICAL_CONFIRMATIONS_FILE)
    historical["config"] = _read_archive_json(HISTORICAL_CONFIG_FILE)
    return historical


def _revision_5_historical_inputs(live_inputs: dict[str, Any] | None) -> dict[str, Any]:
    """Use the archived Revision 5 inputs so rebuilding Revision 5 stays byte-stable."""
    inputs = live_inputs or load_live_inputs()
    if (inputs.get("commercial") or {}).get("commercial_record_version") == "5.15A-1":
        return inputs
    historical = copy.deepcopy(inputs)
    historical["commercial"] = _read_archive_json(HISTORICAL_ARCHIVE_FILES["5.15A-1"])
    blueprint_fixture = _read_archive_json("technical-blueprint-v1.1.0.json")
    historical["blueprint_fixture"] = blueprint_fixture
    historical["blueprint"] = blueprint_fixture["blueprint"]
    historical["manifest"] = _read_archive_json(
        "synthetic-evidence-sources-v5.15A-1.json"
    )
    historical["semantic_matrix"] = _read_archive_json(
        "semantic-support-matrix-v5.15A-1.json"
    )
    historical["confirmations"] = _read_archive_json(
        "synthetic-confirmations-v5.15A-1.json"
    )
    historical["config"] = _read_archive_json("controlled-live-config-v1.2.0.json")
    return historical



def _revision_6_historical_inputs(live_inputs: dict[str, Any] | None) -> dict[str, Any]:
    """Use the archived Revision 6 inputs so rebuilding Revision 6 stays byte-stable."""
    inputs = live_inputs or load_live_inputs()
    if (inputs.get("commercial") or {}).get("commercial_record_version") == "5.16A-1":
        return inputs
    historical = copy.deepcopy(inputs)
    historical["commercial"] = _read_archive_json(HISTORICAL_ARCHIVE_FILES.get("5.16A-1", "commercial-terms-v5.16A-1.json"))
    blueprint_fixture = _read_archive_json("technical-blueprint-v1.2.0.json")
    historical["blueprint_fixture"] = blueprint_fixture
    historical["blueprint"] = blueprint_fixture["blueprint"]
    historical["manifest"] = _read_archive_json("synthetic-evidence-sources-v5.16A-1.json")
    historical["semantic_matrix"] = _read_archive_json("semantic-support-matrix-v5.16A-1.json")
    historical["confirmations"] = _read_archive_json("synthetic-confirmations-v5.16A-1.json")
    historical["config"] = _read_archive_json("controlled-live-config-v1.3.0.json")
    return historical

def build_scenario_b_revision_3_candidate(
    parent_document: dict[str, Any],
    *,
    live_inputs: dict[str, Any] | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Deterministically build the Revision 3 candidate from the saved Revision 2.

    Only clauses 6, 7, 9, 10, 15 and 17 (the B7-B9 subject matter), the B8 P1 payment trigger,
    Schedule 2, the evidence list, the narrative termination/change-control/data-protection
    fields, compliance notes, the executive summary and one variation assumption are changed.
    All other clauses and narrative content remain from the parent.
    """
    inputs = _revision_3_historical_inputs(live_inputs)
    template = _approval_template()
    template_clauses = {str(clause["number"]): clause for clause in template["clauses"]}
    candidate = copy.deepcopy(parent_document)

    for clause in candidate.get("clauses") or []:
        number = str(clause.get("number"))
        if number not in REVISION_3_CHANGED_CLAUSES:
            continue
        approved = template_clauses[number]
        clause["heading"] = approved["heading"]
        clause["body"] = approved["body"]
        clause["citations"] = list(approved["citations"])
        clause["jurisdiction_tags"] = list(approved.get("jurisdiction_tags") or [])

    candidate["change_control"] = template["change_control"]
    candidate["data_protection"] = template["data_protection"]
    candidate["termination"] = template["termination"]
    candidate["compliance_notes"] = copy.deepcopy(template["compliance_notes"])
    candidate["executive_summary"] = _replace_summary_lines(
        str(candidate.get("executive_summary") or "")
    )
    assumptions = list(candidate.get("assumptions_and_dependencies") or [])
    variation_assumption = (
        "Synthetic owner commercial decisions B7 to B9 are recorded as a synthetic written "
        "variation under Clause 7 in SYN-COMMERCIAL-VARIATION-01; they contain no real "
        "signature, approval or legal opinion."
    )
    if variation_assumption not in assumptions:
        assumptions.append(variation_assumption)
    candidate["assumptions_and_dependencies"] = assumptions

    revision = int(parent_document.get("revision") or 0) + 1
    timestamp = generated_at or str(parent_document.get("generated_at") or "")
    candidate = normalize_generated_document(
        candidate,
        inputs,
        revision=revision,
        generated_at=timestamp,
    )
    change_summary = sow_change_summary(
        parent_document,
        candidate,
        expected_changed_clauses=set(REVISION_3_CHANGED_CLAUSES),
        expected_changed_fields=set(REVISION_3_CHANGED_FIELDS),
    )
    if change_summary["unexpected_changed_clause_numbers"]:
        raise ValueError(
            "unexpected Revision 3 clause changes: "
            + ", ".join(change_summary["unexpected_changed_clause_numbers"])
        )
    if change_summary["unexpected_changed_fields"]:
        raise ValueError(
            "unexpected Revision 3 field changes: "
            + ", ".join(change_summary["unexpected_changed_fields"])
        )
    validation = validate_live_document(candidate, inputs)
    if not validation["ok"]:
        raise ValueError(
            "deterministic Revision 3 candidate failed live validation: "
            + "; ".join(validation["errors"])
        )
    return {
        "document": candidate,
        "document_revision_field": revision,
        "record_revision": REVISION_3_RECORD_REVISION,
        "expected_changed_clauses": sorted(REVISION_3_CHANGED_CLAUSES),
        "expected_changed_fields": sorted(REVISION_3_CHANGED_FIELDS),
        "change_summary": change_summary,
        "validation": validation,
        "document_sha256": canonical_digest(candidate),
    }


def revision_3_acceptance_expectations() -> dict[str, Any]:
    """Expose the exact change sets a later live audit must pass to Candidate Acceptance."""
    return {
        "expected_changed_clauses": set(REVISION_3_CHANGED_CLAUSES),
        "expected_changed_fields": set(REVISION_3_CHANGED_FIELDS),
        "document_revision_field": REVISION_3_DOCUMENT_REVISION,
        "record_revision": REVISION_3_RECORD_REVISION,
    }


def build_scenario_b_revision_4_candidate(
    parent_document: dict[str, Any],
    *,
    live_inputs: dict[str, Any] | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Deterministically build the Revision 4 candidate from the saved Revision 3.

    The commercial record is the single structured source.  The approved IP liability text,
    executive summary bullet, compliance note, Clause 9, Clause 14.5 and Schedule 2 are
    synchronised from it; only the structured ``intellectual_property`` field differs from
    Revision 3 when the record is the approved 5.14B-1 record.  No model, network or database
    call is made.
    """
    inputs = _revision_4_historical_inputs(live_inputs)
    commercial = inputs["commercial"]
    version = str(commercial.get("commercial_record_version") or "")
    if version != "5.14B-1":
        raise ValueError(
            "Revision 4 requires commercial record 5.14B-1 with the approved IP liability text; "
            f"got {version!r}"
        )
    synchronised = synchronise_scenario_b_commercial_text(parent_document, commercial)
    candidate = synchronised["document"]
    changed = list(synchronised["report"].get("changed") or [])
    if changed != ["intellectual_property"]:
        raise ValueError(
            "Revision 4 must change only the structured intellectual_property field; "
            f"derived changes were {changed}"
        )
    revision = int(parent_document.get("revision") or 0) + 1
    timestamp = (
        generated_at
        if generated_at is not None
        else REVISION_4_GENERATED_AT
    )
    candidate = normalize_generated_document(
        candidate,
        inputs,
        revision=revision,
        generated_at=timestamp,
    )
    change_summary = sow_change_summary(
        parent_document,
        candidate,
        expected_changed_clauses=set(REVISION_4_CHANGED_CLAUSES),
        expected_changed_fields=set(REVISION_4_CHANGED_FIELDS),
    )
    if change_summary["unexpected_changed_clause_numbers"]:
        raise ValueError(
            "unexpected Revision 4 clause changes: "
            + ", ".join(change_summary["unexpected_changed_clause_numbers"])
        )
    if change_summary["unexpected_changed_fields"]:
        raise ValueError(
            "unexpected Revision 4 field changes: "
            + ", ".join(change_summary["unexpected_changed_fields"])
        )
    if APPROVED_IP_LIABILITY_STATEMENT not in str(
        candidate.get("intellectual_property") or ""
    ):
        raise ValueError("Revision 4 does not carry the approved exact IP liability text")
    validation = validate_live_document(candidate, inputs)
    if not validation["ok"]:
        raise ValueError(
            "deterministic Revision 4 candidate failed live validation: "
            + "; ".join(validation["errors"])
        )
    return {
        "document": candidate,
        "document_revision_field": revision,
        "record_revision": REVISION_4_RECORD_REVISION,
        "expected_changed_clauses": sorted(REVISION_4_CHANGED_CLAUSES),
        "expected_changed_fields": sorted(REVISION_4_CHANGED_FIELDS),
        "change_summary": change_summary,
        "sync_report": synchronised["report"],
        "approved_ip_liability_statement": APPROVED_IP_LIABILITY_STATEMENT,
        "validation": validation,
        "document_sha256": canonical_digest(candidate),
    }


def revision_4_acceptance_expectations() -> dict[str, Any]:
    """Expose the exact change sets a later live audit must pass to Candidate Acceptance."""
    return {
        "expected_changed_clauses": set(REVISION_4_CHANGED_CLAUSES),
        "expected_changed_fields": set(REVISION_4_CHANGED_FIELDS),
        "document_revision_field": REVISION_4_DOCUMENT_REVISION,
        "record_revision": REVISION_4_RECORD_REVISION,
    }


def build_scenario_b_revision_5_candidate(
    parent_document: dict[str, Any],
    *,
    live_inputs: dict[str, Any] | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Deterministically build Revision 5 from the saved Revision 4.

    The Phase 5.15A owner decisions B10-B12, commercial sync, Blueprint v1.1.0 and the new
    deterministic checks are applied without any model or network call.
    """
    from .scenario_b_rules import (
        B10_P1_TRIGGER_STATEMENT,
        B11_FINAL_RECONCILIATION_STATEMENT,
        owner_decisions_5_15,
    )

    inputs = _revision_5_historical_inputs(live_inputs)
    commercial = inputs["commercial"]
    if not owner_decisions_5_15(commercial):
        raise ValueError(
            "Revision 5 requires the Phase 5.15A commercial record with owner decisions "
            f"B10-B12; got {commercial.get('commercial_record_version')!r}"
        )
    blueprint_fixture = inputs.get("blueprint_fixture") or {}
    if blueprint_fixture.get("version") != "1.1.0":
        raise ValueError(
            "Revision 5 requires Blueprint SOWB-BLUEPRINT-001 v1.1.0; got "
            f"{blueprint_fixture.get('version')!r}"
        )
    synchronised = synchronise_scenario_b_commercial_text(
        parent_document, commercial, blueprint_fixture=blueprint_fixture
    )
    candidate = synchronised["document"]
    revision = int(parent_document.get("revision") or 0) + 1
    timestamp = generated_at if generated_at is not None else REVISION_5_GENERATED_AT
    candidate = normalize_generated_document(
        candidate,
        inputs,
        revision=revision,
        generated_at=timestamp,
    )
    change_summary = sow_change_summary(
        parent_document,
        candidate,
        expected_changed_clauses=set(REVISION_5_CHANGED_CLAUSES),
        expected_changed_fields=set(REVISION_5_CHANGED_FIELDS),
    )
    if change_summary["unexpected_changed_clause_numbers"]:
        raise ValueError(
            "unexpected Revision 5 clause changes: "
            + ", ".join(change_summary["unexpected_changed_clause_numbers"])
        )
    if change_summary["unexpected_changed_fields"]:
        raise ValueError(
            "unexpected Revision 5 field changes: "
            + ", ".join(change_summary["unexpected_changed_fields"])
        )
    clauses = {
        str(clause.get("number")): str(clause.get("body") or "")
        for clause in candidate.get("clauses") or []
    }
    p1_trigger = str((candidate.get("payment_schedule") or [{}])[0].get("trigger") or "")
    if B10_P1_TRIGGER_STATEMENT not in " ".join(p1_trigger.split()):
        raise ValueError("Revision 5 does not carry the approved exact B10 P1 statement")
    if B11_FINAL_RECONCILIATION_STATEMENT not in " ".join(clauses.get("15", "").split()):
        raise ValueError("Revision 5 does not carry the approved exact B11 statement")
    validation = validate_live_document(candidate, inputs)
    if not validation["ok"]:
        raise ValueError(
            "deterministic Revision 5 candidate failed live validation: "
            + "; ".join(validation["errors"])
        )
    return {
        "document": candidate,
        "document_revision_field": revision,
        "record_revision": REVISION_5_RECORD_REVISION,
        "expected_changed_clauses": sorted(REVISION_5_CHANGED_CLAUSES),
        "expected_changed_fields": sorted(REVISION_5_CHANGED_FIELDS),
        "change_summary": change_summary,
        "sync_report": synchronised["report"],
        "validation": validation,
        "document_sha256": canonical_digest(candidate),
    }


def revision_5_acceptance_expectations() -> dict[str, Any]:
    """Expose the exact change sets a later live audit must pass to Candidate Acceptance."""
    return {
        "expected_changed_clauses": set(REVISION_5_CHANGED_CLAUSES),
        "expected_changed_fields": set(REVISION_5_CHANGED_FIELDS),
        "document_revision_field": REVISION_5_DOCUMENT_REVISION,
        "record_revision": REVISION_5_RECORD_REVISION,
    }


def build_scenario_b_revision_6_candidate(
    parent_document: dict[str, Any],
    *,
    live_inputs: dict[str, Any] | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Deterministically build Revision 6 from the saved Revision 5.

    The Phase 5.16A owner decisions B13-B18, the Blueprint v1.2.0 update and the new
    deterministic checks are applied without any model or network call.
    """
    from .scenario_b_rules import owner_decisions_5_16

    inputs = _revision_6_historical_inputs(live_inputs)
    commercial = inputs["commercial"]
    if not owner_decisions_5_16(commercial):
        raise ValueError(
            "Revision 6 requires the Phase 5.16A commercial record with owner decisions "
            f"B13-B18; got {commercial.get('commercial_record_version')!r}"
        )
    blueprint_fixture = inputs.get("blueprint_fixture") or {}
    if blueprint_fixture.get("version") != "1.2.0":
        raise ValueError(
            "Revision 6 requires Blueprint SOWB-BLUEPRINT-001 v1.2.0; got "
            f"{blueprint_fixture.get('version')!r}"
        )
    synchronised = synchronise_scenario_b_commercial_text(
        parent_document, commercial, blueprint_fixture=blueprint_fixture
    )
    candidate = synchronised["document"]
    revision = int(parent_document.get("revision") or 0) + 1
    timestamp = generated_at if generated_at is not None else REVISION_6_GENERATED_AT
    candidate = normalize_generated_document(
        candidate,
        inputs,
        revision=revision,
        generated_at=timestamp,
    )
    change_summary = sow_change_summary(
        parent_document,
        candidate,
        expected_changed_clauses=set(REVISION_6_CHANGED_CLAUSES),
        expected_changed_fields=set(REVISION_6_CHANGED_FIELDS),
    )
    if change_summary["unexpected_changed_clause_numbers"]:
        raise ValueError(
            "unexpected Revision 6 clause changes: "
            + ", ".join(change_summary["unexpected_changed_clause_numbers"])
        )
    if change_summary["unexpected_changed_fields"]:
        raise ValueError(
            "unexpected Revision 6 field changes: "
            + ", ".join(change_summary["unexpected_changed_fields"])
        )
    clauses = {
        str(clause.get("number")): str(clause.get("body") or "")
        for clause in candidate.get("clauses") or []
    }
    from .scenario_b_rules import (
        B14_THIRD_PARTY_COST_STATEMENT,
        B17_FINAL_ACCEPTANCE_REVIEW_STATEMENT,
    )

    if B14_THIRD_PARTY_COST_STATEMENT not in clauses.get("4", ""):
        raise ValueError("Revision 6 does not carry the approved exact B14 statement in Clause 4")
    if B17_FINAL_ACCEPTANCE_REVIEW_STATEMENT not in clauses.get("5", ""):
        raise ValueError("Revision 6 does not carry the approved exact B17 statement in Clause 5")
    if "SOWB-10, SOWB-11 and SOWB-12 are individually accepted" not in clauses.get("5", ""):
        raise ValueError("Revision 6 does not carry the B13 individual story acceptance procedure")
    if "10.3A Retention-period simulation" not in clauses.get("10", ""):
        raise ValueError("Revision 6 does not carry the B18 retention-period simulation")
    validation = validate_live_document(candidate, inputs)
    if not validation["ok"]:
        raise ValueError(
            "deterministic Revision 6 candidate failed live validation: "
            + "; ".join(validation["errors"])
        )
    return {
        "document": candidate,
        "document_revision_field": revision,
        "record_revision": REVISION_6_RECORD_REVISION,
        "expected_changed_clauses": sorted(REVISION_6_CHANGED_CLAUSES),
        "expected_changed_fields": sorted(REVISION_6_CHANGED_FIELDS),
        "change_summary": change_summary,
        "sync_report": synchronised["report"],
        "validation": validation,
        "document_sha256": canonical_digest(candidate),
    }


def revision_6_acceptance_expectations() -> dict[str, Any]:
    """Expose the exact change sets a later live audit must pass to Candidate Acceptance."""
    return {
        "expected_changed_clauses": set(REVISION_6_CHANGED_CLAUSES),
        "expected_changed_fields": set(REVISION_6_CHANGED_FIELDS),
        "document_revision_field": REVISION_6_DOCUMENT_REVISION,
        "record_revision": REVISION_6_RECORD_REVISION,
    }


def build_scenario_b_revision_7_candidate(
    parent_document: dict[str, Any],
    *,
    live_inputs: dict[str, Any] | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Deterministically build Revision 7 from the saved Revision 6.

    The Phase 5.17A owner decisions B19-B25, the Blueprint v1.3.0 update and the B22
    revision fields are applied without any model or network call.
    """
    from .scenario_b_rules import (
        B19_P6_FINAL_ACCEPTANCE_STATEMENT,
        B21_BUSINESS_DAY_DEFINITION,
        B22_OWNER_DECISION_HISTORY,
        B23_REPEATED_REJECTION_RULE,
        B24_ACCEPTANCE_PACK_STATEMENT,
        B25_GDPR_EVIDENCE_STATEMENT,
        owner_decisions_5_17,
    )

    inputs = live_inputs or load_live_inputs()
    commercial = inputs["commercial"]
    if not owner_decisions_5_17(commercial):
        raise ValueError(
            "Revision 7 requires the Phase 5.17A commercial record with owner decisions "
            f"B19-B25; got {commercial.get('commercial_record_version')!r}"
        )
    blueprint_fixture = inputs.get("blueprint_fixture") or {}
    if blueprint_fixture.get("version") != "1.3.0":
        raise ValueError(
            "Revision 7 requires Blueprint SOWB-BLUEPRINT-001 v1.3.0; got "
            f"{blueprint_fixture.get('version')!r}"
        )
    synchronised = synchronise_scenario_b_commercial_text(
        parent_document, commercial, blueprint_fixture=blueprint_fixture
    )
    candidate = synchronised["document"]
    revision = int(parent_document.get("revision") or 0) + 1
    timestamp = generated_at if generated_at is not None else REVISION_7_GENERATED_AT
    candidate = normalize_generated_document(
        candidate,
        inputs,
        revision=revision,
        generated_at=timestamp,
    )
    change_summary = sow_change_summary(
        parent_document,
        candidate,
        expected_changed_clauses=set(REVISION_7_CHANGED_CLAUSES),
        expected_changed_fields=set(REVISION_7_CHANGED_FIELDS),
    )
    if change_summary["unexpected_changed_clause_numbers"]:
        raise ValueError(
            "unexpected Revision 7 clause changes: "
            + ", ".join(change_summary["unexpected_changed_clause_numbers"])
        )
    if change_summary["unexpected_changed_fields"]:
        raise ValueError(
            "unexpected Revision 7 field changes: "
            + ", ".join(change_summary["unexpected_changed_fields"])
        )
    clauses = {
        str(clause.get("number")): str(clause.get("body") or "")
        for clause in candidate.get("clauses") or []
    }
    if B19_P6_FINAL_ACCEPTANCE_STATEMENT not in clauses.get("4", ""):
        raise ValueError("Revision 7 does not carry the approved B19 wording in Clause 4")
    if B19_P6_FINAL_ACCEPTANCE_STATEMENT not in clauses.get("5", ""):
        raise ValueError("Revision 7 does not carry the approved B19 wording in Clause 5")
    if B21_BUSINESS_DAY_DEFINITION not in clauses.get("1", ""):
        raise ValueError("Revision 7 does not carry the approved B21 Business Day definition")
    if B22_OWNER_DECISION_HISTORY not in clauses.get("7", ""):
        raise ValueError("Revision 7 does not carry the approved B22 decision history")
    if B23_REPEATED_REJECTION_RULE not in clauses.get("5", ""):
        raise ValueError("Revision 7 does not carry the approved B23 repeated-rejection rule")
    if B24_ACCEPTANCE_PACK_STATEMENT not in clauses.get("5", ""):
        raise ValueError("Revision 7 does not carry the approved B24 acceptance-pack statement")
    if B25_GDPR_EVIDENCE_STATEMENT not in clauses.get("10", ""):
        raise ValueError("Revision 7 does not carry the approved B25 GDPR evidence statement")
    if (
        candidate.get("revision_index") != 6
        or candidate.get("revision_number") != 7
        or candidate.get("revision_label") != "Revision 7"
        or candidate.get("acceptance_pack_statement") != B24_ACCEPTANCE_PACK_STATEMENT
    ):
        raise ValueError("Revision 7 does not carry the B22/B24 structured fields")
    validation = validate_live_document(candidate, inputs)
    if not validation["ok"]:
        raise ValueError(
            "deterministic Revision 7 candidate failed live validation: "
            + "; ".join(validation["errors"])
        )
    return {
        "document": candidate,
        "document_revision_field": revision,
        "record_revision": REVISION_7_RECORD_REVISION,
        "expected_changed_clauses": sorted(REVISION_7_CHANGED_CLAUSES),
        "expected_changed_fields": sorted(REVISION_7_CHANGED_FIELDS),
        "change_summary": change_summary,
        "sync_report": synchronised["report"],
        "validation": validation,
        "document_sha256": canonical_digest(candidate),
    }


def build_scenario_b_revision_8_candidate(
    parent_document: dict[str, Any],
    *,
    live_inputs: dict[str, Any] | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Deterministically build Revision 8 from the saved Revision 7.

    The Phase 5.18 owner decisions CF-01 (B23 four-ground consistency) and CF-02 (zero
    external calls, including read-only calls), Blueprint v1.4.0 and the Revision 8 fields are
    applied without any model or network call.
    """
    from .scenario_b_rules import (
        B19_P6_FINAL_ACCEPTANCE_STATEMENT,
        B21_BUSINESS_DAY_DEFINITION,
        B22_OWNER_DECISION_HISTORY,
        B23_REPEATED_REJECTION_RULE,
        B24_ACCEPTANCE_PACK_STATEMENT,
        B25_GDPR_EVIDENCE_STATEMENT,
        CF02_EXTERNAL_CALL_POLICY_STATEMENT,
        CF_OWNER_DECISION_HISTORY,
        owner_decisions_5_18,
    )

    inputs = live_inputs or load_live_inputs()
    commercial = inputs["commercial"]
    if not owner_decisions_5_18(commercial):
        raise ValueError(
            "Revision 8 requires the Phase 5.18 commercial record with owner decisions "
            f"CF-01/CF-02; got {commercial.get('commercial_record_version')!r}"
        )
    blueprint_fixture = inputs.get("blueprint_fixture") or {}
    if blueprint_fixture.get("version") != "1.4.0":
        raise ValueError(
            "Revision 8 requires Blueprint SOWB-BLUEPRINT-001 v1.4.0; got "
            f"{blueprint_fixture.get('version')!r}"
        )
    synchronised = synchronise_scenario_b_commercial_text(
        parent_document, commercial, blueprint_fixture=blueprint_fixture
    )
    candidate = synchronised["document"]
    revision = int(parent_document.get("revision") or 0) + 1
    timestamp = generated_at if generated_at is not None else REVISION_8_GENERATED_AT
    candidate = normalize_generated_document(
        candidate,
        inputs,
        revision=revision,
        generated_at=timestamp,
    )
    change_summary = sow_change_summary(
        parent_document,
        candidate,
        expected_changed_clauses=set(REVISION_8_CHANGED_CLAUSES),
        expected_changed_fields=set(REVISION_8_CHANGED_FIELDS),
    )
    if change_summary["unexpected_changed_clause_numbers"]:
        raise ValueError(
            "unexpected Revision 8 clause changes: "
            + ", ".join(change_summary["unexpected_changed_clause_numbers"])
        )
    if change_summary["unexpected_changed_fields"]:
        raise ValueError(
            "unexpected Revision 8 field changes: "
            + ", ".join(change_summary["unexpected_changed_fields"])
        )
    clauses = {
        str(clause.get("number")): str(clause.get("body") or "")
        for clause in candidate.get("clauses") or []
    }
    if CF02_EXTERNAL_CALL_POLICY_STATEMENT not in clauses.get("2", ""):
        raise ValueError("Revision 8 does not carry the CF-02 policy in Clause 2")
    if B21_BUSINESS_DAY_DEFINITION not in clauses.get("1", ""):
        raise ValueError("Revision 8 does not carry the approved B21 Business Day definition")
    if B19_P6_FINAL_ACCEPTANCE_STATEMENT not in clauses.get("4", ""):
        raise ValueError("Revision 8 does not carry the approved B19 wording in Clause 4")
    for statement in (
        B19_P6_FINAL_ACCEPTANCE_STATEMENT,
        B23_REPEATED_REJECTION_RULE,
        B24_ACCEPTANCE_PACK_STATEMENT,
        CF02_EXTERNAL_CALL_POLICY_STATEMENT,
    ):
        if statement not in clauses.get("5", ""):
            raise ValueError(
                "Revision 8 Clause 5 is missing an approved statement: "
                + statement[:80]
            )
    if B22_OWNER_DECISION_HISTORY not in clauses.get("7", ""):
        raise ValueError("Revision 8 does not carry the B22 decision history")
    if CF_OWNER_DECISION_HISTORY not in clauses.get("7", ""):
        raise ValueError("Revision 8 Clause 7 does not carry the CF-01/CF-02 history")
    if B25_GDPR_EVIDENCE_STATEMENT not in clauses.get("10", ""):
        raise ValueError("Revision 8 does not carry the B25 GDPR statement")
    if "stated non-conformities" in str(candidate.get("acceptance_process") or ""):
        raise ValueError("Revision 8 still contains the residual repeated-rejection limitation")
    if (
        candidate.get("revision_index") != 7
        or candidate.get("revision_number") != 8
        or candidate.get("revision_label") != "Revision 8"
        or candidate.get("acceptance_pack_statement") != B24_ACCEPTANCE_PACK_STATEMENT
        or candidate.get("blueprint_version") != "1.4.0"
    ):
        raise ValueError("Revision 8 does not carry the Revision 8/Blueprint v1.4.0 fields")
    validation = validate_live_document(candidate, inputs)
    if not validation["ok"]:
        raise ValueError(
            "deterministic Revision 8 candidate failed live validation: "
            + "; ".join(validation["errors"])
        )
    return {
        "document": candidate,
        "document_revision_field": revision,
        "record_revision": REVISION_8_RECORD_REVISION,
        "expected_changed_clauses": sorted(REVISION_8_CHANGED_CLAUSES),
        "expected_changed_fields": sorted(REVISION_8_CHANGED_FIELDS),
        "change_summary": change_summary,
        "sync_report": synchronised["report"],
        "validation": validation,
        "document_sha256": canonical_digest(candidate),
    }


def revision_8_acceptance_expectations() -> dict[str, Any]:
    """Expose the exact change sets a later live audit must pass to Candidate Acceptance."""
    return {
        "expected_changed_clauses": set(REVISION_8_CHANGED_CLAUSES),
        "expected_changed_fields": set(REVISION_8_CHANGED_FIELDS),
        "document_revision_field": REVISION_8_DOCUMENT_REVISION,
        "record_revision": REVISION_8_RECORD_REVISION,
    }


def revision_7_acceptance_expectations() -> dict[str, Any]:
    """Expose the exact change sets a later live audit must pass to Candidate Acceptance."""
    return {
        "expected_changed_clauses": set(REVISION_7_CHANGED_CLAUSES),
        "expected_changed_fields": set(REVISION_7_CHANGED_FIELDS),
        "document_revision_field": REVISION_7_DOCUMENT_REVISION,
        "record_revision": REVISION_7_RECORD_REVISION,
    }


def load_candidate_artifact(path: str | Path) -> dict[str, Any]:
    """Load a checked-in Revision 3 candidate bundle and verify its document hash."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    document = payload.get("document")
    if not isinstance(document, dict):
        raise ValueError("candidate artifact has no document")
    digest = canonical_digest(document)
    if digest != payload.get("document_sha256"):
        raise ValueError("candidate artifact document hash does not match")
    return payload


def candidate_acceptance_from_saved_parent(
    *,
    parent_document: dict[str, Any],
    parent_audit: dict[str, Any],
    candidate_document: dict[str, Any],
    candidate_audit: dict[str, Any],
    live_inputs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Apply the unchanged Candidate Acceptance rule for the deterministic Revision 3."""
    from .scenario_b_live import candidate_acceptance

    inputs = live_inputs or load_live_inputs()
    return candidate_acceptance(
        parent_document=parent_document,
        parent_audit=parent_audit,
        candidate_document=candidate_document,
        candidate_audit=candidate_audit,
        live_inputs=inputs,
        expected_changed_clauses=set(REVISION_3_CHANGED_CLAUSES),
        expected_changed_fields=set(REVISION_3_CHANGED_FIELDS),
    )
