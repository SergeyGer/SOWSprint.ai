"""Scenario B controlled-live helpers for Phase 5.12B-E.

This module keeps the live path separate from the offline fixtures:

* the offline parent/candidate SOWs, the expected trail and the mock audit are never
  passed to the generator or the Critic;
* the Legal call receives only the approved business brief, fixed Blueprint, agreed
  commercial parameters, synthetic evidence, semantic support matrix and the exact clause
  outline;
* the Critic receives only the generated draft, the same approved inputs and the required
  clause headings — never an expected verdict or a prepared mock conclusion;
* the semantic-support verifier runs separately and never changes ``compute_grounding``.

The module makes no provider call itself. The runner wires real clients and records every
call; this file builds deterministic prompts, estimates pre-call worst cases, and merges the
Scenario B deterministic checks into the real Critic verdict.
"""

from __future__ import annotations

import contextlib
import copy
import json
import re
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from ..agents.prompts import (
    build_critic_messages,
    build_legal_messages,
    build_repair_messages,
)
from ..llm.base import Message, schema_hint, user
from ..models import (
    CriticFinding,
    CritiqueReport,
    FindingCategory,
    RepairProposal,
    Severity,
    SOWDocument,
    compute_grounding,
    score_from_findings,
)
from ..rag.retriever import RetrievalDiagnostics, RetrievalResult, RetrievedChunk
from ..review.acceptance import classify_finding_origin, evaluate_candidate
from ..review.audit_status import (
    QUALITY_PASS_THRESHOLD,
    AuditStatus,
    audit_execution_status_of,
    audit_report_is_complete,
    audit_report_passed,
    document_quality_status_of,
    unified_audit_status,
    verdict_layers_of,
)
from ..review.commercial_terms import commercial_contradictions
from ..review.completeness import missing_schedules, schedule_completeness_findings
from ..review.conformance import check_blueprint_conformance
from ..review.scenario_b import (
    SCENARIO_B_CONSISTENCY_CHECKS as _CONSISTENCY_CHECKS,
)
from ..review.scenario_b import (
    SCENARIO_B_RULES_VERSION as _SCENARIO_B_RULES_VERSION,
)
from ..review.scenario_b import (
    locked_terms_intact,
    scenario_b_consistency_findings,
    semantic_verification_report,
)
from ..review.scenario_b_fixtures import (
    SYNTHETIC_MARKER,
    canonical_digest,
)
from ..review.scenario_b_rules import (
    owner_decisions_5_15,
    owner_decisions_5_16,
    owner_decisions_5_17,
    owner_decisions_5_18,
)
from ..telemetry.pricing import SHADOW_PRICE, lookup
from ..telemetry.tracker import estimate_tokens

SCENARIO_B_RULES_VERSION = _SCENARIO_B_RULES_VERSION
LIVE_LEGAL_MAX_TOKENS = 24_000
LIVE_CRITIC_MAX_TOKENS = 12_000
LIVE_ESCALATED_MAX_TOKENS = 48_000



# --------------------------------------------------------------------------------------
# Approved inputs and synthetic evidence
# --------------------------------------------------------------------------------------


def _live_business_brief(brief: dict[str, Any]) -> dict[str, Any]:
    """Derive the controlled-live view of the approved brief.

    The offline fixture's execution-mode statements ("offline-only", "mock audit",
    "one specific defect") are not live criteria. Only those execution-mode items are
    replaced; the synthetic scope, requirements, commercial constraints and fixed Blueprint
    identity are preserved. The live configuration records this as a deterministic view.
    """
    live = copy.deepcopy(brief)
    live["synthetic_disclaimer"] = (
        f"{SYNTHETIC_MARKER}. This is a synthetic test fixture used under the separate "
        "controlled-live configuration. It is not a real customer requirement, not a real "
        "procurement, not legal advice, and not an approval."
    )
    scope = live["requirement_scope"]
    scope["constraints"] = [
        constraint
        for constraint in scope.get("constraints") or []
        if not str(constraint).startswith("Offline-only validation")
    ]
    scope["constraints"].append(
        "The controlled-live run uses real model providers for drafting and audit; the "
        "deliverable environment remains TEST ONLY with zero external calls (including any "
        "read-only external call) and zero external writes."
    )
    scope["out_of_scope"] = [
        item
        for item in scope.get("out_of_scope") or []
        if not str(item).startswith("Live LLM generation, paid provider calls")
    ]
    scope["out_of_scope"].append(
        "Real Jira/Notion object creation, any external call (including any read-only external "
        "call) and any external write against the deliverable environment."
    )
    live_metrics: list[str] = []
    for metric in scope.get("success_metrics") or []:
        lowered = metric.lower()
        if "mock audit" in lowered:
            live_metrics.append(
                "The final candidate passes blueprint conformance, schedule completeness, "
                "commercial consistency, PDF consistency, semantic evidence support, and a "
                "real full Critic audit."
            )
        elif "candidate acceptance" in lowered:
            live_metrics.append(
                "If a targeted repair candidate is created, the unchanged Candidate Acceptance "
                "rule must accept it; an initial generation may succeed standalone without an "
                "artificial defect."
            )
        else:
            live_metrics.append(metric)
    scope["success_metrics"] = live_metrics
    live_assumptions: list[str] = []
    for assumption in scope.get("assumptions") or []:
        lowered = assumption.lower()
        if "offline demonstration only" in lowered:
            live_assumptions.append(
                "The synthetic evidence and confirmations support both the offline "
                "demonstration and the separate controlled-live TEST ONLY run."
            )
        elif "live generation" in lowered or "live-generation" in lowered:
            live_assumptions.append(
                "The controlled-live generation/audit was authorised separately; a later owner "
                "decision is still required before any real Jira/Notion test-environment "
                "creation."
            )
        else:
            live_assumptions.append(assumption)
    scope["assumptions"] = live_assumptions
    live_risks: list[str] = []
    for risk in scope.get("risks") or []:
        if "mock audit" in str(risk).lower():
            live_risks.append(
                "A real Critic audit must not be mistaken for human approval; document quality "
                "and human approval are separate statuses."
            )
        else:
            live_risks.append(risk)
    scope["risks"] = live_risks
    for requirement in live.get("requirements") or []:
        if requirement.get("id") == "REQ-B-06":
            requirement["statement"] = requirement.get("statement", "").replace(
                "30-calendar-day hypercare plan, and 90-calendar-day warranty process",
                "30-calendar-day hypercare plan and 90-calendar-day warranty process, each "
                "starting only on Final Acceptance",
            ).replace(
                "30-day hypercare plan, and 90-day warranty process",
                "30-calendar-day hypercare plan and 90-calendar-day warranty process, each "
                "starting only on Final Acceptance",
            )
    return live


def load_live_inputs(root: str | Path | None = None) -> dict[str, Any]:
    """Load only the approved live inputs.

    The offline reference SOWs, expected trail and mock audit are deliberately excluded.
    Reading the fixture directory as a whole is avoided: only the named approved inputs are
    returned.
    """
    from .scenario_b import _read_json, scenario_b_dir

    base = scenario_b_dir(root)
    inputs: dict[str, Any] = {
        "root": base,
        "config": _read_json(base, "controlled-live-config.json"),
        "business_brief": _read_json(base, "business-brief.json"),
        "blueprint_fixture": _read_json(base, "technical-blueprint.json"),
        "commercial": _read_json(base, "commercial-terms.json"),
        "manifest": _read_json(base, "synthetic-evidence-sources.json"),
        "confirmations": _read_json(base, "synthetic-confirmations.json"),
        "semantic_matrix": _read_json(base, "semantic-support-matrix.json"),
        "test_plan": _read_json(base, "jira-notion-test-plan.json"),
    }
    inputs["blueprint"] = inputs["blueprint_fixture"]["blueprint"]
    inputs["live_business_brief"] = _live_business_brief(inputs["business_brief"])
    inputs["scope"] = inputs["live_business_brief"]["requirement_scope"]
    return inputs


def _chunk_texts(source_text: str) -> dict[str, str]:
    """Extract each ``## SYN-...-C<n>`` section and stop at the next level-2 heading."""
    headings = list(re.finditer(r"^## (.+?)\s*$", source_text, re.MULTILINE))
    texts: dict[str, str] = {}
    for index, match in enumerate(headings):
        heading = match.group(1).strip()
        if not re.fullmatch(r"SYN-[A-Z0-9-]+-C[0-9]+", heading):
            continue
        end = headings[index + 1].start() if index + 1 < len(headings) else len(source_text)
        texts[heading] = source_text[match.end() : end].strip()
    return texts


def build_evidence(live_inputs: dict[str, Any]) -> tuple[str, RetrievalResult, list[dict[str, Any]]]:
    """Build the approved evidence block deterministically from the synthetic source files."""
    base = Path(live_inputs["root"])
    manifest = live_inputs["manifest"]
    chunks: list[RetrievedChunk] = []
    missing: list[str] = []
    for source in manifest["sources"]:
        path = base / source["file"]
        texts = _chunk_texts(path.read_text(encoding="utf-8"))
        for chunk_id in source["chunk_ids"]:
            if chunk_id not in texts:
                missing.append(chunk_id)
                continue
            chunks.append(
                RetrievedChunk(
                    chunk_id=chunk_id,
                    text=texts[chunk_id],
                    source=str(source["id"]),
                    citation=f"{source['id']} — {source['title']}",
                    jurisdiction="EU",
                    doc_type="synthetic_test_fixture",
                )
            )
    if missing:
        raise ValueError(f"evidence manifest references missing chunks: {missing}")
    diagnostics = RetrievalDiagnostics(
        query="scenario-b-approved-synthetic-evidence",
        jurisdiction="EU",
        dense_candidates=0,
        sparse_candidates=0,
        fused_candidates=len(chunks),
        returned=len(chunks),
        store_backend="deterministic_fixture_evidence",
        embedder="none-deterministic",
        reranker="none-deterministic",
        filter_applied=True,
        regimes=["EU"],
    )
    result = RetrievalResult(chunks=chunks, diagnostics=diagnostics)
    return result.render_evidence(), result, [chunk.model_dump(mode="json") for chunk in chunks]


class FixedEvidencePipeline:
    """A retrieval-pipeline adapter that returns the approved synthetic evidence exactly."""

    auto_ingest = False
    is_indexed = True

    def __init__(self, result: RetrievalResult) -> None:
        self.result = result

    def retrieve_for_scope(
        self,
        scope: Any,
        blueprint: Any = None,
        *,
        jurisdiction: Any = None,
        multi_topic: bool = True,
    ) -> RetrievalResult:
        return self.result


# --------------------------------------------------------------------------------------
# Prompt contexts
# --------------------------------------------------------------------------------------


def _json_block(payload: Any) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True, default=str)


def _claim_support_summary(matrix: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "claim_id": claim.get("claim_id"),
            "clause_number": claim.get("clause_number"),
            "material_claim": claim.get("claim"),
            "supporting_chunk_ids": list(claim.get("supporting_chunk_ids") or []),
            "supporting_requirement": claim.get("supporting_requirement"),
        }
        for claim in matrix.get("claims") or []
    ]


def _binding_rules() -> str:
    return "\n".join(
        [
            "## Binding Scenario B rules (approved inputs; not a reference answer)",
            "",
            "B2/B7 — Liability: the fixed general aggregate cap is USD 480,000. The increased",
            "  aggregate cap for data-protection, IP and confidentiality breaches is USD 960,000",
            "  as one combined aggregate; total limited liability across all categories does not",
            "  exceed USD 960,000, the caps do not add to USD 1,440,000, the same damage is counted",
            "  once and the fixed amounts are independent of payments made. Keep the exceptions for",
            "  gross negligence, wilful misconduct, death/personal injury and mandatory law.",
            "  Do not create or repeat any alternative formula based on fees paid or payable.",
            "B3 — Service credits: no monetary service credits apply during the synthetic hypercare",
            "  period because no separate monthly run fee is defined. Keep SLA, incident-response,",
            "  restoration and defect-remediation obligations.",
            "B4 — Single start point: Hypercare is 30 calendar days from Final Acceptance and the",
            "  Warranty is 90 calendar days from Final Acceptance. Intermediate milestone acceptance",
            "  starts neither. Define the acceptance pack, reasoned rejection, defect remediation",
            "  and final-payment conditions. Final Acceptance must not depend on warranty start or",
            "  payment, and final payment must not require a separate warranty-start event.",
            "B5 — Evidence integrity: every substantive clause must cite only synthetic evidence",
            "  chunk ids that substantively support its material claims. An id that exists in the",
            "  manifest but is irrelevant to the statement is a defect.",
            "B8 — Termination reconciliation: P1 is a standalone USD 48,000 mobilisation fee,",
            "  earned only once both kick-off has been held and the initial Blueprint version has",
            "  been recorded; after that it is non-refundable solely due to early termination. The",
            "  earned total includes P1 if earned, fully accepted milestones, the pro-rata in-flight",
            "  milestone value, P6 only on Final Acceptance and acceptance-pack transfer, and",
            "  documented non-refundable third-party costs at actual cost; maximum aggregate earned",
            "  is USD 480,000 with no double counting. Final reconciliation tracks earned, invoiced,",
            "  credited, paid and refunded separately; positive balance is additionally invoiced,",
            "  zero is not invoiced, negative produces a Credit Note, and overpayments actually",
            "  received above earned are refunded within 30 calendar days after final reconciliation",
            "  with no carry-forward.",
            "B9 — Retention, Severity 1 and precedence: delete synthetic test data 90 calendar days",
            "  after Final Acceptance or 30 calendar days after early termination, whichever is",
            "  earlier; archiving is only transitional before mandatory deletion and deletions are",
            "  logged. Define Severity 1 as total system unavailability, critical data loss or",
            "  corruption, or unavailability of a critical function with no acceptable workaround;",
            "  the responsible Service Manager classifies initially and the higher criticality",
            "  applies in dispute pending agreement; keep 4-hour response and 1-Business-Day",
            "  restoration from incident registration. Precedence is Signature Page, Schedule 2,",
            "  substantive SOW clauses, Schedule 1, then the fixed Blueprint. Keep 99.0%",
            "  availability, 30-day hypercare, 90-day warranty, no monetary service credits and one",
            "  Final Acceptance start point.",
            "B13 — Individual story acceptance (M4): before the SOWB-13 acceptance pack, SOWB-10,",
            "  SOWB-11 and SOWB-12 are individually accepted through a five-Business-Day review,",
            "  reasoned rejection, ten-Business-Day correction, five-Business-Day re-review and",
            "  two-Business-Day escalation to an authorised Customer representative; deemed",
            "  acceptance is solely for the SOWB-13 prerequisite and forming the M4 pack and is not",
            "  M4 acceptance, Final Acceptance, payment authorisation or financial confirmation of",
            "  story points. Pro-rata counts only story points accepted by the Customer in writing.",
            "  SOWB-13 is accepted with M4 and needs no preliminary acceptance; SOWB-1 to SOWB-9",
            "  are confirmed by prior milestone acceptance; record story ID and timestamp.",
            "B14 — Use exactly 'Documented non-refundable third-party costs at actual cost.' in",
            "  Clause 4.1, Clause 15.3, Schedule 2, structured fields, evidence and PDF; no double",
            "  recovery and no amount above USD 480,000.",
            "B15 — All current Blueprint references use SOWB-BLUEPRINT-001 version 1.2.0 from one",
            "  version source, including Clause 2.1, free text, appendices, executive summary, PDF,",
            "  Word and the Jira/Notion plan; historical documents are not overwritten.",
            "B16 — Delivery weeks 1-3, 4-7, 8-12 and 13-16 are sequential work weeks; M1 starts at",
            "  kick-off; each dependent milestone starts only after completion of work and",
            "  acceptance, including deemed acceptance, of the prior milestone; acceptance,",
            "  correction and re-review periods are automatically included and extend calendar",
            "  duration only beyond the work period; parallel activities are not double-counted;",
            "  other schedule changes use Clause 7.",
            "B17 — The ten-Business-Day Final Acceptance review period shall commence on the later",
            "  of the acceptance of Milestone M4, including deemed acceptance, and the delivery of",
            "  the complete Final Acceptance Pack; an earlier current complete pack remains valid;",
            "  without reasoned rejection or written acceptance, Final deemed acceptance occurs;",
            "  Final Acceptance is the sole trigger for Hypercare, Warranty and P6.",
            "B18 — An isolated time simulation may verify retention-period expiry, mandatory",
            "  deletion, temporary archiving and deletion-event logging before M4 acceptance; it",
            "  must not change actual retention periods, delete working data or create Final",
            "  Acceptance; keep 90/30 calendar days and mandatory final deletion.",
            "The synthetic confirmations are test fixtures, not real legal opinions or approvals.",
            "This is TEST ONLY: no external write, no real Jira/Notion object, no approval, no",
            "publication and no provisioning.",
        ]
    )


def build_generation_context(live_inputs: dict[str, Any]) -> str:
    config = live_inputs["config"]
    outline = (config.get("approved_inputs") or {}).get("clause_outline") or []
    commercial = live_inputs["commercial"]
    return "\n".join(
        [
            "## Scenario B controlled-live generation contract (TEST ONLY)",
            "",
            "Write the complete SOW from the approved inputs below. The fixed Blueprint is",
            "already supplied; do not regenerate it. Do not use any offline reference SOW;",
            "none is supplied. Do not assume an expected audit verdict. Do not introduce an",
            "artificial M5 defect: the only approved milestones are M1 to M4.",
            "",
            "Use exactly this clause outline, in this order, with these numbers and headings:",
            _json_block(outline),
            "",
            "Do not generate Schedule 1 or Schedule 2 bodies, and do not paste the Blueprint",
            "epics or stories into the SOW clauses: set schedules to [] — the runner attaches",
            "both approved schedules deterministically from the fixed Blueprint and the agreed",
            "commercial terms. Set retrieved_evidence_ids to the evidence chunk ids you rely on;",
            "the runner also records the full approved set.",
            "",
            "## Approved business brief",
            _json_block(live_inputs["live_business_brief"]),
            "",
            "## Agreed synthetic commercial parameters",
            _json_block(commercial),
            "",
            "## Approved semantic support expectations",
            _json_block(_claim_support_summary(live_inputs["semantic_matrix"])),
            "",
            _binding_rules(),
            "",
            "Return one SOWDocument matching the schema. Populate every required field,",
            "including payment_schedule, total_value_usd, acceptance_process, change_control,",
            "termination, data_protection, intellectual_property, compliance_notes,",
            "assumptions_and_dependencies, retrieved_evidence_ids, revision and generated_at.",
            "Leave schedules empty as instructed. Use the synthetic marker in compliance_notes.",
        ]
    )


def build_audit_context(live_inputs: dict[str, Any]) -> str:
    config = live_inputs["config"]
    outline = (config.get("approved_inputs") or {}).get("clause_outline") or []
    return "\n".join(
        [
            "## Scenario B controlled-live audit context (TEST ONLY)",
            "",
            "Audit the draft independently against the approved inputs below. No expected",
            "verdict, prior audit conclusion or mock Critic result is supplied; decide from the",
            "document, the evidence and the approved requirements. A PASS is appropriate only",
            "when every mandatory check completes and no active finding remains.",
            "",
            "The approved template headings are:",
            _json_block(outline),
            "",
            "## Approved business brief",
            _json_block(live_inputs["live_business_brief"]),
            "",
            "## Agreed synthetic commercial parameters",
            _json_block(live_inputs["commercial"]),
            "",
            "Audit these Scenario B constraints explicitly:",
            "- the general liability cap is fixed at USD 480,000 and the combined increased",
            "  aggregate cap for data-protection, IP and confidentiality is USD 960,000, with a",
            "  non-additive total ceiling of USD 960,000 and no fees-based alternative;",
            "- no monetary service credits and no undefined monthly run fee;",
            "- hypercare (30 calendar days) and warranty (90 calendar days) start only on Final",
            "  Acceptance, and intermediate milestone acceptance starts neither;",
            "- Final Acceptance, the acceptance pack, reasoned rejection, defect remediation and",
            "  final-payment conditions are defined without circularity;",
            "- P1 is earned only after kick-off and initial Blueprint recording, and termination",
            "  reconciliation applies the B8 positive/zero/negative balance rules;",
            "- retention, Severity 1 classification, precedence and the one-start-point position",
            "  follow the B9 structured parameters;",
            "- individual story acceptance for SOWB-10 to SOWB-12 follows B13, including its",
            "  limited deemed acceptance and written-only pro-rata confirmation;",
            "- third-party costs use the exact B14 'Documented non-refundable third-party costs at",
            "  actual cost.' wording with no double recovery and within USD 480,000;",
            "- every current Blueprint reference uses the one current version source (B15);",
            "- delivery weeks, calendar review-period arithmetic and schedule changes follow B16;",
            "- the Final Acceptance review starts on the later of M4 acceptance and delivery of",
            "  the complete Final Acceptance Pack, with final deemed acceptance (B17);",
            "- retention-period expiry uses the B18 isolated time simulation without changing",
            "  actual retention, deleting working data or creating Final Acceptance;",
            "- each citation substantively supports the statement in its clause; an existing but",
            "  irrelevant evidence id is not substantiation.",
            "The synthetic confirmations are test fixtures, not real legal opinions or approvals.",
            "Do not set the CritiqueReport `degraded` field because runtime checks are missing:",
            "the runner executes blueprint conformance, schedule completeness, semantic evidence",
            "support, commercial consistency and PDF consistency deterministically and records",
            "them separately. Set `degraded` only if the configured Critic provider is actually",
            "unavailable; a real provider call is in use here.",
        ]
    )


def build_repair_context(
    live_inputs: dict[str, Any],
    clarification_answers: list[dict[str, Any]] | None = None,
) -> str:
    config = live_inputs["config"]
    outline = (config.get("approved_inputs") or {}).get("clause_outline") or []
    lines = [
        "## Scenario B targeted repair context (TEST ONLY)",
        "",
        "Apply only the structured edits needed to address the audit findings. Do not",
        "regenerate the whole SOW. Do not add, remove, renumber or retitle clauses. Use",
        "only the allowed clause identifiers and the approved commercial parameters below.",
        "",
        "Approved clause outline:",
        _json_block(outline),
        "",
        "Agreed synthetic commercial parameters:",
        _json_block(live_inputs["commercial"]),
        "",
        _binding_rules(),
    ]
    if clarification_answers:
        lines += [
            "",
            "## Pre-agreed clarification answers (derived only from the approved parameters)",
            _json_block(clarification_answers),
        ]
    return "\n".join(lines)


def append_context(messages: list[Message], text: str) -> list[Message]:
    return [*messages, user(text)]


def make_legal_wrapper(live_inputs: dict[str, Any], original: Any) -> Any:
    def wrapper(
        scope: dict[str, Any],
        blueprint: dict[str, Any] | None,
        evidence: str,
        jurisdiction: str,
        critique: dict[str, Any] | None = None,
        previous_draft: dict[str, Any] | None = None,
    ) -> list[Message]:
        messages = original(
            scope,
            blueprint,
            evidence,
            jurisdiction,
            critique=critique,
            previous_draft=previous_draft,
        )
        return append_context(messages, build_generation_context(live_inputs))

    return wrapper


def make_critic_wrapper(
    live_inputs: dict[str, Any], original: Any, scenario_b_required_clauses: list[str]
) -> Any:
    def wrapper(
        draft_sow: dict[str, Any],
        evidence: str,
        jurisdiction: str,
        blueprint: dict[str, Any] | None = None,
        attempt: int = 0,
        required_clauses: list[str] | None = None,
    ) -> list[Message]:
        messages = original(
            draft_sow,
            evidence,
            jurisdiction,
            blueprint=blueprint,
            attempt=attempt,
            required_clauses=scenario_b_required_clauses,
        )
        context = build_audit_context(live_inputs)
        revision_label = str(draft_sow.get("revision_label") or "")
        revision_number = draft_sow.get("revision_number")
        revision_index = draft_sow.get("revision_index")
        if revision_label:
            context += (
                "\n\n## Revision traceability (B22)\n"
                f"The audited draft is user-facing {revision_label}. Its structured fields are "
                f"revision_index={revision_index}, revision_number={revision_number}, "
                f"revision_label={revision_label!r}. Owner-decision application history must be "
                "shown by revision; historical decisions and audit entries are not changed "
                "retroactively."
            )
        return append_context(messages, context)

    return wrapper


@contextlib.contextmanager
def scenario_b_prompt_patches(live_inputs: dict[str, Any]) -> Iterator[None]:
    """Route the real nodes through Scenario B prompt wrappers for the duration of the run.

    Only the prompt context is appended; the real nodes, schemas, calibration, deterministic
    checks and status rules are unchanged.
    """
    import sowsprint.agents.nodes as nodes_module

    required = [
        str(entry["heading"])
        for entry in (live_inputs["semantic_matrix"].get("clauses") or [])
    ]
    original_legal = nodes_module.build_legal_messages
    original_critic = nodes_module.build_critic_messages
    nodes_module.build_legal_messages = make_legal_wrapper(live_inputs, original_legal)
    nodes_module.build_critic_messages = make_critic_wrapper(
        live_inputs, original_critic, required
    )
    try:
        yield
    finally:
        nodes_module.build_legal_messages = original_legal
        nodes_module.build_critic_messages = original_critic


def scenario_b_repair_messages(
    live_inputs: dict[str, Any],
    *,
    critique: dict[str, Any],
    previous_draft: dict[str, Any],
    clarification_answers: list[dict[str, Any]] | None = None,
) -> list[Message]:
    messages = build_repair_messages(
        live_inputs["scope"],
        live_inputs["blueprint"],
        build_evidence(live_inputs)[0],
        "EU",
        critique,
        previous_draft,
    )
    return append_context(
        messages, build_repair_context(live_inputs, clarification_answers)
    )


# --------------------------------------------------------------------------------------
# Prompt sizing and conservative budget estimate
# --------------------------------------------------------------------------------------


def prepare_with_schema(messages: list[Message], schema: type | None) -> list[Message]:
    hint = schema_hint(schema)
    if not hint:
        return list(messages)
    prepared = list(messages)
    for index, message in enumerate(prepared):
        if message.role == "system":
            prepared[index] = Message(role="system", content=str(message.content) + hint)
            break
    return prepared


def prompt_tokens(messages: list[Message], schema: type | None) -> int:
    prepared = prepare_with_schema(messages, schema)
    text = "\n".join(str(message.content) for message in prepared)
    return estimate_tokens(text) + 256


def _placeholder_sow(live_inputs: dict[str, Any]) -> dict[str, Any]:
    headings = [
        str(entry["heading"])
        for entry in (live_inputs["semantic_matrix"].get("clauses") or [])
    ]
    per_clause = max(1, (4 * LIVE_LEGAL_MAX_TOKENS) // max(1, len(headings)))
    return {
        "title": "A" * 200,
        "client_name": "A" * 100,
        "vendor_name": "A" * 100,
        "effective_date": "2027-01-04",
        "jurisdiction": "EU",
        "governing_law": "A" * 300,
        "executive_summary": "A" * 800,
        "clauses": [
            {
                "number": str(index),
                "heading": heading,
                "body": "x" * per_clause,
                "citations": ["SYN-WARRANTY-01-C1"],
                "jurisdiction_tags": ["EU"],
                "locked": False,
            }
            for index, heading in enumerate(headings, start=1)
        ],
        "payment_schedule": [
            {"name": "P1", "trigger": "trigger", "percentage": 10.0, "amount_usd": 48000.0}
        ],
        "total_value_usd": 480000.0,
        "compliance_notes": ["A" * 400],
        "assumptions_and_dependencies": ["A" * 400],
        "acceptance_process": "A" * 800,
        "change_control": "A" * 500,
        "termination": "A" * 500,
        "data_protection": "A" * 500,
        "intellectual_property": "A" * 500,
        "schedules": [{"schedule": "1"}, {"schedule": "2"}],
        "retrieved_evidence_ids": ["SYN-WARRANTY-01-C1"],
        "revision": 0,
        "generated_at": "2027-01-04T09:00:00",
    }


def _placeholder_critique() -> dict[str, Any]:
    return {
        "passed": False,
        "quality_score": 0.5,
        "summary": "x" * (4 * LIVE_CRITIC_MAX_TOKENS),
        "findings": [
            {
                "category": "unsupported_claim",
                "severity": "high",
                "location": "8",
                "description": "x" * 400,
                "evidence": "x" * 200,
                "remediation": "x" * 200,
            }
        ],
    }


def _call_worst_case(
    model: str, prompt_token_count: int, max_tokens: int
) -> float:
    price = lookup(model)
    actual = price.cost(prompt_token_count, max_tokens)
    shadow = SHADOW_PRICE.cost(prompt_token_count, max_tokens)
    return round(max(actual, shadow), 6)


def build_budget_estimate(
    live_inputs: dict[str, Any],
    *,
    max_retries: int,
    phase_spent_usd: float,
    phase_cap_usd: float,
    approved_budget_usd: float,
    prior_total_spent_usd: float,
    generation_max_retries: int | None = None,
) -> dict[str, Any]:
    """Conservative pre-call estimate for the full authorised live sequence.

    Prompt sizes mirror the client's pre-call guard (schema hint included, chars/4 + 256).
    Each configured attempt is priced at the full node max-tokens budget; if retries are
    enabled, the worst case also allows the truncation-escalation ceiling. The generation
    call may be configured with one additional attempt; the Critic and targeted-repair calls
    keep their separate attempt limit. The authorised sequence is: one generation, one
    initial audit, up to two targeted repairs, and up to two additional full audits. No
    embedding or retrieval call is made.
    """
    generation_attempts = (
        generation_max_retries if generation_max_retries is not None else max_retries
    )
    evidence, result, _chunks = build_evidence(live_inputs)
    generation_messages = append_context(
        build_legal_messages(
            live_inputs["scope"],
            live_inputs["blueprint"],
            evidence,
            "EU",
        ),
        build_generation_context(live_inputs),
    )
    placeholder = _placeholder_sow(live_inputs)
    critic_messages = append_context(
        build_critic_messages(
            placeholder,
            evidence,
            "EU",
            blueprint=live_inputs["blueprint"],
            attempt=0,
            required_clauses=[
                str(entry["heading"])
                for entry in (live_inputs["semantic_matrix"].get("clauses") or [])
            ],
        ),
        build_audit_context(live_inputs),
    )
    repair_messages = append_context(
        build_repair_messages(
            live_inputs["scope"],
            live_inputs["blueprint"],
            evidence,
            "EU",
            _placeholder_critique(),
            placeholder,
        ),
        build_repair_context(live_inputs),
    )
    generation_prompt_tokens = prompt_tokens(generation_messages, SOWDocument)
    critic_prompt_tokens = prompt_tokens(critic_messages, CritiqueReport)
    repair_prompt_tokens = prompt_tokens(repair_messages, RepairProposal)

    legal_model = "claude-opus-5-5"
    critic_model = "gpt-6.1-terra"
    generation_output_max = (
        LIVE_ESCALATED_MAX_TOKENS
        if generation_attempts > 1
        else LIVE_LEGAL_MAX_TOKENS
    )
    repair_output_max = (
        LIVE_ESCALATED_MAX_TOKENS if max_retries > 1 else LIVE_LEGAL_MAX_TOKENS
    )
    critic_output_max = (
        LIVE_ESCALATED_MAX_TOKENS if max_retries > 1 else LIVE_CRITIC_MAX_TOKENS
    )
    generation_cost = round(
        generation_attempts
        * _call_worst_case(legal_model, generation_prompt_tokens, generation_output_max),
        6,
    )
    critic_cost = round(
        max_retries * _call_worst_case(critic_model, critic_prompt_tokens, critic_output_max),
        6,
    )
    repair_cost = round(
        max_retries
        * _call_worst_case(legal_model, repair_prompt_tokens, repair_output_max),
        6,
    )
    worst_case = round(generation_cost + 3 * critic_cost + 2 * repair_cost, 6)
    phase_remaining = round(phase_cap_usd - phase_spent_usd, 6)
    overall_remaining = round(
        approved_budget_usd - prior_total_spent_usd - phase_spent_usd, 6
    )
    fits_phase = worst_case <= phase_remaining + 1e-9
    fits_overall = worst_case <= overall_remaining + 1e-9
    return {
        "fits": bool(fits_phase and fits_overall),
        "fits_phase_cap": fits_phase,
        "fits_overall_budget": fits_overall,
        "phase_cap_usd": phase_cap_usd,
        "phase_spent_before_usd": phase_spent_usd,
        "phase_remaining_before_usd": phase_remaining,
        "approved_budget_usd": approved_budget_usd,
        "prior_total_spent_usd": prior_total_spent_usd,
        "overall_remaining_before_usd": overall_remaining,
        "worst_case_usd": worst_case,
        "generation_worst_case_usd": generation_cost,
        "initial_audit_worst_case_usd": critic_cost,
        "targeted_repairs_worst_case_usd": round(2 * repair_cost, 6),
        "additional_audits_worst_case_usd": round(2 * critic_cost, 6),
        "generation_max_retries": generation_attempts,
        "other_max_retries": max_retries,
        "legacy_token_escalation_ceiling": (
            LIVE_ESCALATED_MAX_TOKENS if max(max_retries, generation_attempts) > 1 else None
        ),
        "models": {
            "legal": legal_model,
            "critic": critic_model,
            "triage": "claude-haiku-5-5 (deterministic fixed scope; no call)",
            "architect": "claude-sonnet-5-5 (deterministic fixed Blueprint; no call)",
            "tools": "claude-sonnet-5-5 (deterministic fixed TEST ONLY plan; no call)",
        },
        "prompt_tokens": {
            "generation": generation_prompt_tokens,
            "critic_placeholder": critic_prompt_tokens,
            "repair_placeholder": repair_prompt_tokens,
        },
        "output_token_ceilings": {
            "generation": generation_output_max,
            "critic": critic_output_max,
            "repair": repair_output_max,
        },
        "embedding_cost_usd": 0.0,
        "embedding_note": (
            "The approved synthetic evidence is injected deterministically; no embedding or "
            "retrieval provider call is made by the live runner."
        ),
        "authorised_sequence": {
            "full_generations": 1,
            "initial_full_audits": 1,
            "targeted_repair_cycles": 2,
            "additional_full_audits": 2,
            "second_full_regeneration_allowed": False,
        },
        "evidence_chunks": len(result.chunks),
        "generation_prompt_sha256": canonical_digest(
            [{"role": m.role, "content": m.content} for m in generation_messages]
        ),
        "critic_placeholder_prompt_sha256": canonical_digest(
            [{"role": m.role, "content": m.content} for m in critic_messages]
        ),
        "repair_placeholder_prompt_sha256": canonical_digest(
            [{"role": m.role, "content": m.content} for m in repair_messages]
        ),
        "note": (
            "Prompt sizes for the critic and repair calls are conservative placeholders: they "
            "assume the full legal output ceiling. The live client's pre-call guard remains the "
            "hard stop for actual calls, retries and token-limit escalation."
        ),
    }


# --------------------------------------------------------------------------------------
# Call capture
# --------------------------------------------------------------------------------------


class CallRecorder:
    """Capture the exact provider requests/responses and usage without altering the call."""

    def __init__(self, on_call: Any | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self._originals: list[tuple[Any, str, Any]] = []
        self._on_call = on_call

    def install(self, label: str, client: Any) -> None:
        original = client.complete
        self._originals.append((client, "complete", original))

        def wrapped(messages: Any, *args: Any, _original: Any = original, _label: str = label, **kwargs: Any) -> Any:
            schema = kwargs.get("schema")
            prepared = prepare_with_schema(list(messages), schema)
            call: dict[str, Any] = {
                "label": _label,
                "messages": [
                    {"role": str(message.role), "content": str(message.content)}
                    for message in prepared
                ],
                "schema": getattr(schema, "__name__", str(schema) if schema else ""),
                "node": kwargs.get("node"),
                "tier": kwargs.get("tier"),
                "model_requested": kwargs.get("model"),
                "max_tokens_requested": kwargs.get("max_tokens"),
            }
            try:
                response = _original(messages, *args, **kwargs)
            except Exception as exc:
                call["success"] = False
                call["error"] = f"{type(exc).__name__}: {exc}"
                self.calls.append(call)
                if self._on_call is not None:
                    self._on_call(call)
                raise
            call.update(
                {
                    "success": True,
                    "model": str(getattr(response, "model", "") or ""),
                    "provider": str(getattr(response, "provider", "") or ""),
                    "prompt_tokens": int(getattr(response, "prompt_tokens", 0) or 0),
                    "completion_tokens": int(getattr(response, "completion_tokens", 0) or 0),
                    "cached_tokens": int(getattr(response, "cached_tokens", 0) or 0),
                    "cost_usd": float(getattr(response, "cost_usd", 0.0) or 0.0),
                    "finish_reason": str(getattr(response, "finish_reason", "") or ""),
                    "raw_response_text": str(getattr(response, "text", "") or ""),
                }
            )
            self.calls.append(call)
            if self._on_call is not None:
                self._on_call(call)
            return response

        client.complete = wrapped  # type: ignore[method-assign]

    def restore(self) -> None:
        for client, attribute, original in self._originals:
            setattr(client, attribute, original)
        self._originals.clear()


# --------------------------------------------------------------------------------------
# Deterministic live document validation and semantic check merging
# --------------------------------------------------------------------------------------


def prune_irrelevant_citations(
    document: dict[str, Any], semantic_matrix: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, list[str]]]:
    """Remove citations an approved clause is not allowed to rely on.

    This is the deterministic counterpart of the semantic verifier. It never adds a
    citation or invents evidence; it only removes ids that the approved support matrix
    does not allow for that clause. The semantic verifier must still pass afterwards.
    """
    allowed: dict[str, set[str]] = {}
    for entry in semantic_matrix.get("clauses") or []:
        number = str(entry.get("number"))
        allowed[number] = {
            str(chunk_id)
            for claim in entry.get("claims") or []
            for chunk_id in claim.get("supporting_chunk_ids") or []
        }
    candidate = copy.deepcopy(document)
    removed: dict[str, list[str]] = {}
    for clause in candidate.get("clauses") or []:
        number = str(clause.get("number"))
        if number not in allowed:
            continue
        citations = [str(item) for item in clause.get("citations") or []]
        kept = [item for item in citations if item in allowed[number]]
        if kept != citations:
            removed[number] = sorted(set(citations) - allowed[number])
            clause["citations"] = kept
    return candidate, removed


def _live_pdf_text(document: dict[str, Any]) -> str:
    """Render the candidate to a temporary PDF and extract its text deterministically."""
    from pypdf import PdfReader

    from ..export.sow_pdf import render_sow_pdf

    with tempfile.TemporaryDirectory(prefix="scenario-b-live-") as temporary:
        path = Path(temporary) / "scenario-b-live.pdf"
        render_sow_pdf(SOWDocument.model_validate(document), path)
        reader = PdfReader(str(path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)


def word_surface_text(document: dict[str, Any]) -> str:
    """Render the active SOW content to an in-memory Word document and return its text.

    This is the Word surface checked for Blueprint-version consistency. It does not create a
    published deliverable and makes no external call.
    """
    try:
        from docx import Document
    except ImportError:  # pragma: no cover - python-docx is a project dependency
        return "\n".join(str(item) for item in _all_document_strings(document))
    word = Document()
    word.add_heading(str(document.get("title") or "Scenario B SOW"), level=0)
    word.add_paragraph(f"Revision: {document.get('revision')}")
    if document.get("revision_label"):
        word.add_paragraph(f"User-facing revision: {document.get('revision_label')}")
    for key in (
        "revision_index",
        "revision_number",
        "revision_label",
        "acceptance_pack_statement",
        "client_name",
        "vendor_name",
        "effective_date",
        "governing_law",
        "blueprint_id",
        "blueprint_version",
        "blueprint_sha256",
    ):
        word.add_paragraph(f"{key}: {document.get(key)}")
    word.add_heading("Executive summary", level=1)
    word.add_paragraph(str(document.get("executive_summary") or ""))
    for heading, key in (
        ("Acceptance process", "acceptance_process"),
        ("Schedule basis", "schedule_basis"),
        ("Change control", "change_control"),
        ("Termination", "termination"),
        ("Data protection", "data_protection"),
        ("Intellectual property", "intellectual_property"),
    ):
        word.add_heading(heading, level=1)
        word.add_paragraph(str(document.get(key) or ""))
    word.add_heading("Assumptions and dependencies", level=1)
    for item in document.get("assumptions_and_dependencies") or []:
        word.add_paragraph(str(item), style="List Bullet")
    word.add_heading("Compliance notes", level=1)
    for item in document.get("compliance_notes") or []:
        word.add_paragraph(str(item), style="List Bullet")
    for clause in document.get("clauses") or []:
        word.add_heading(f"{clause.get('number')} {clause.get('heading')}", level=1)
        word.add_paragraph(str(clause.get("body") or ""))
    word.add_heading("Payment schedule", level=1)
    for payment in document.get("payment_schedule") or []:
        word.add_paragraph(
            f"{payment.get('name')} — {payment.get('percentage')}% — "
            f"USD {payment.get('amount_usd')} — {payment.get('trigger')}"
        )
    for schedule in document.get("schedules") or []:
        word.add_heading(f"Schedule {schedule.get('schedule')}", level=1)
        word.add_paragraph(_json_block(schedule))
    return "\n".join(paragraph.text for paragraph in word.paragraphs)


def _all_document_strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _all_document_strings(item)]
    if isinstance(value, list):
        return [text for item in value for text in _all_document_strings(item)]
    return []


def phase516_checks(
    document: dict[str, Any],
    live_inputs: dict[str, Any],
    *,
    pdf_text: str | None = None,
    word_text: str | None = None,
    plan_text: str | None = None,
    evidence_text: str | None = None,
) -> dict[str, Any]:
    """Run the Phase 5.16B deterministic checks against the approved live inputs."""
    from .scenario_b_rules import advanced_deterministic_checks_516

    commercial = live_inputs.get("commercial") or {}
    if not owner_decisions_5_16(commercial):
        return {"ok": True, "checks": {}, "applicable": False}
    if plan_text is None:
        plan_text = json.dumps(
            live_inputs.get("test_plan") or {}, sort_keys=True, ensure_ascii=False, default=str
        )
    if word_text is None:
        word_text = word_surface_text(document)
    if evidence_text is None:
        evidence_text = build_evidence(live_inputs)[0]
    result = advanced_deterministic_checks_516(
        document,
        commercial,
        blueprint_fixture=live_inputs.get("blueprint_fixture"),
        manifest=live_inputs.get("manifest"),
        evidence_text=evidence_text,
        pdf_text=pdf_text,
        word_text=word_text,
        plan_text=plan_text,
    )
    result["applicable"] = True
    return result


def phase517_checks(
    document: dict[str, Any],
    live_inputs: dict[str, Any],
    *,
    evidence_text: str | None = None,
) -> dict[str, Any]:
    """Run the Phase 5.17B deterministic checks against the approved live inputs."""
    from .scenario_b_rules import advanced_deterministic_checks_517

    commercial = live_inputs.get("commercial") or {}
    if not owner_decisions_5_17(commercial):
        return {"ok": True, "checks": {}, "applicable": False}
    if evidence_text is None:
        evidence_text = build_evidence(live_inputs)[0]
    result = advanced_deterministic_checks_517(
        document,
        commercial,
        blueprint_fixture=live_inputs.get("blueprint_fixture"),
        evidence_text=evidence_text,
    )
    result["applicable"] = True
    return result


def phase518_checks(
    document: dict[str, Any],
    live_inputs: dict[str, Any],
    *,
    evidence_text: str | None = None,
    pdf_text: str | None = None,
    word_text: str | None = None,
    plan_text: str | None = None,
) -> dict[str, Any]:
    """Run the Phase 5.18 CF-01/CF-02 deterministic checks against the approved inputs."""
    from .scenario_b_rules import advanced_deterministic_checks_518

    commercial = live_inputs.get("commercial") or {}
    if not owner_decisions_5_18(commercial):
        return {"ok": True, "checks": {}, "applicable": False}
    if evidence_text is None:
        evidence_text = build_evidence(live_inputs)[0]
    if plan_text is None:
        plan_text = json.dumps(
            live_inputs.get("test_plan") or {}, sort_keys=True, ensure_ascii=False, default=str
        )
    if word_text is None:
        word_text = word_surface_text(document)
    result = advanced_deterministic_checks_518(
        document,
        commercial,
        blueprint_fixture=live_inputs.get("blueprint_fixture"),
        brief=live_inputs.get("business_brief"),
        plan=live_inputs.get("test_plan"),
        config=live_inputs.get("config"),
        evidence_text=evidence_text,
        pdf_text=pdf_text,
        word_text=word_text,
    )
    result["applicable"] = True
    return result


def validate_live_document(
    document: dict[str, Any],
    live_inputs: dict[str, Any],
    *,
    evidence_text: str | None = None,
    word_text: str | None = None,
) -> dict[str, Any]:
    """Validate the generated document against the approved live inputs.

    This mirrors the offline SOW checks without treating the document as the offline parent
    or candidate. It is deterministic and makes no provider call. A later-revision runner
    may pass the versioned evidence block and Word text explicitly; when omitted the
    historical default reconstruction from the active fixtures is used.
    """
    errors: list[str] = []
    blueprint = live_inputs["blueprint"]
    commercial = live_inputs["commercial"]
    manifest = live_inputs["manifest"]
    matrix = live_inputs["semantic_matrix"]
    try:
        sow = SOWDocument.model_validate(document)
    except Exception as exc:
        return {
            "ok": False,
            "errors": [f"SOWDocument validation failed: {type(exc).__name__}: {exc}"],
            "semantic": None,
            "consistency": None,
        }
    data = sow.model_dump(mode="json")
    if abs(float(sow.total_value_usd or 0.0) - float(commercial["total_value_usd"])) > 0.01:
        errors.append("SOW total value does not match the agreed commercial terms")
    if sow.governing_law != commercial["governing_law"]:
        errors.append("SOW governing law does not match the agreed commercial terms")
    if sow.jurisdiction.value != "EU":
        errors.append("SOW jurisdiction must be EU")
    for field in (
        "acceptance_process",
        "change_control",
        "termination",
        "data_protection",
        "intellectual_property",
    ):
        if not str(getattr(sow, field) or "").strip():
            errors.append(f"SOW {field} must be populated")
    evidence_ids = {
        chunk_id
        for source in manifest.get("sources") or []
        for chunk_id in source.get("chunk_ids") or []
    }
    if set(sow.retrieved_evidence_ids) != evidence_ids:
        errors.append("retrieved_evidence_ids must be exactly the approved synthetic evidence")
    citations = {citation for clause in sow.clauses for citation in clause.citations}
    unknown = sorted(citations - evidence_ids)
    if unknown:
        errors.append(f"SOW cites unknown evidence ids: {unknown}")
    for clause in sow.clauses:
        if not clause.citations:
            errors.append(f"SOW clause {clause.number} must cite synthetic evidence")
    grounding = compute_grounding(sow)
    if grounding.ratio != 1.0 or grounding.unsupported:
        errors.append(
            "every substantive SOW clause must be grounded in synthetic evidence; "
            f"ratio={grounding.ratio}, unsupported={grounding.unsupported}"
        )
    for schedule in ("Schedule 1", "Schedule 2"):
        if schedule not in {
            f"Schedule {item.get('schedule') or item.get('id')}"
            for item in data.get("schedules") or []
        }:
            errors.append(f"SOW must attach {schedule}")
    missing = missing_schedules(data)
    if missing:
        errors.append(f"SOW references unattached schedules: {missing}")
    contradictions = commercial_contradictions(data)
    if contradictions:
        errors.append(f"SOW has commercial contradictions: {contradictions}")
    if SYNTHETIC_MARKER not in " ".join(sow.compliance_notes):
        errors.append("SOW compliance notes must carry the exact synthetic marker")
    if "SOWB-BLUEPRINT-001" not in sow.title and "SOWB-BLUEPRINT-001" not in " ".join(
        clause.body for clause in sow.clauses
    ):
        errors.append("SOW must reference the fixed Blueprint")
    blueprint_findings = check_blueprint_conformance(data, blueprint)
    if blueprint_findings:
        errors.append(
            f"SOW has {len(blueprint_findings)} blueprint-conformance finding(s)"
        )
    schedule_findings = schedule_completeness_findings(data)
    if schedule_findings:
        errors.append(f"SOW has {len(schedule_findings)} schedule-completeness finding(s)")
    semantic = semantic_verification_report(data, matrix, manifest)
    errors.extend(semantic.get("errors") or [])
    pdf_text = _live_pdf_text(data) if owner_decisions_5_15(commercial) else None
    consistency = scenario_b_consistency_findings(
        data,
        commercial,
        blueprint_fixture=live_inputs.get("blueprint_fixture"),
        manifest=manifest,
        pdf_text=pdf_text,
    )
    errors.extend(f"SOW consistency: {finding['description']}" for finding in consistency)
    phase516 = phase516_checks(
        data,
        live_inputs,
        pdf_text=pdf_text,
        word_text=word_text,
        evidence_text=evidence_text,
    )
    for check_name, check in (phase516.get("checks") or {}).items():
        for finding in check.get("findings") or []:
            errors.append(
                f"SOW {check_name}: {finding.get('description')}"
            )
    phase517 = phase517_checks(data, live_inputs, evidence_text=evidence_text)
    for check_name, check in (phase517.get("checks") or {}).items():
        for finding in check.get("findings") or []:
            errors.append(
                f"SOW {check_name}: {finding.get('description')}"
            )
    phase518 = phase518_checks(
        data,
        live_inputs,
        pdf_text=pdf_text,
        word_text=word_text,
        evidence_text=evidence_text,
    )
    for check_name, check in (phase518.get("checks") or {}).items():
        for finding in check.get("findings") or []:
            errors.append(
                f"SOW {check_name}: {finding.get('description')}"
            )
    headings = [
        {"number": str(entry["number"]), "heading": str(entry["heading"])}
        for entry in (matrix.get("clauses") or [])
    ]
    actual_outline = [
        {"number": str(clause.number), "heading": str(clause.heading)}
        for clause in sow.clauses
    ]
    if actual_outline != headings:
        errors.append("SOW clauses do not match the approved clause outline exactly")
    payment_expected = [
        {
            "name": payment["name"],
            "trigger": payment["trigger"],
            "percentage": payment["percentage"],
            "amount_usd": payment["amount_usd"],
        }
        for payment in commercial.get("payments") or []
    ]
    payment_actual = [
        {
            "name": payment.name,
            "trigger": payment.trigger,
            "percentage": payment.percentage,
            "amount_usd": payment.amount_usd,
        }
        for payment in sow.payment_schedule
    ]
    if payment_actual != payment_expected:
        errors.append("SOW payment schedule does not match the agreed commercial terms")
    return {
        "ok": not errors,
        "errors": errors,
        "semantic": semantic,
        "consistency": consistency,
        "phase516_checks": phase516,
        "phase517_checks": phase517,
        "blueprint_findings": blueprint_findings,
        "schedule_findings": schedule_findings,
    }


def live_schedule_1(blueprint: dict[str, Any]) -> dict[str, Any]:
    """The approved Schedule 1 projection plus the Blueprint's story dependency lists.

    The offline fixture's presentation-normalised projection omits dependency metadata
    because its older renderer did not emit it. The live renderer recursively emits every
    schedule leaf, so the live schedule can carry the fixed Blueprint dependencies without
    changing any dependency. This is deterministic and makes the SOW's sequencing
    verifiable from Schedule 1.
    """
    from .scenario_b_fixtures import _schedule_1

    schedule = _schedule_1(blueprint)
    dependencies = {
        str(story.get("key")): [str(item) for item in story.get("depends_on") or []]
        for milestone in blueprint.get("milestones") or []
        for epic in milestone.get("epics") or []
        for story in epic.get("stories") or []
    }
    for milestone in schedule.get("milestones") or []:
        for epic in milestone.get("epics") or []:
            for story in epic.get("stories") or []:
                key = str(story.get("title") or "").split(" - ", 1)[0]
                deps = dependencies.get(key) or []
                if deps:
                    story["dependencies"] = list(deps)
    return schedule


def normalize_generated_document(
    document: dict[str, Any],
    live_inputs: dict[str, Any],
    *,
    revision: int,
    generated_at: str,
) -> dict[str, Any]:
    """Apply deterministic approved-input components without rewriting generated clauses.

    The fixed payment schedule, total value, governing law, Schedule 1, Schedule 2 and
    retrieved evidence list are approved inputs. They are attached deterministically after
    generation; the generated clause bodies and narrative fields are left untouched.
    """
    from .scenario_b_fixtures import _schedule_2

    candidate = copy.deepcopy(document)
    commercial = live_inputs["commercial"]
    blueprint = live_inputs["blueprint"]
    manifest = live_inputs["manifest"]
    blueprint_fixture = live_inputs.get("blueprint_fixture") or {}
    candidate["blueprint_id"] = blueprint_fixture.get("id", candidate.get("blueprint_id"))
    candidate["blueprint_version"] = blueprint_fixture.get(
        "version", candidate.get("blueprint_version")
    )
    if candidate.get("blueprint_sha256") or owner_decisions_5_15(commercial):
        candidate["blueprint_sha256"] = blueprint_fixture.get(
            "sha256", candidate.get("blueprint_sha256")
        )
    candidate["jurisdiction"] = "EU"
    candidate["governing_law"] = commercial["governing_law"]
    candidate["total_value_usd"] = commercial["total_value_usd"]
    candidate["payment_schedule"] = [
        {
            "name": payment["name"],
            "trigger": payment["trigger"],
            "percentage": payment["percentage"],
            "amount_usd": payment["amount_usd"],
        }
        for payment in commercial["payments"]
    ]
    candidate["schedules"] = [
        live_schedule_1(blueprint),
        _schedule_2(commercial),
    ]
    candidate["retrieved_evidence_ids"] = [
        chunk_id
        for source in manifest["sources"]
        for chunk_id in source["chunk_ids"]
    ]
    candidate["revision"] = revision
    if owner_decisions_5_17(commercial):
        candidate["revision_index"] = revision
        candidate["revision_number"] = revision + 1
        candidate["revision_label"] = f"Revision {revision + 1}"
        statement = commercial.get("acceptance_pack_statement") or {}
        candidate["acceptance_pack_statement"] = str(statement.get("statement") or "")
    candidate["generated_at"] = generated_at
    result = SOWDocument.model_validate(candidate).model_dump(mode="json")
    # Historical rebuilds must stay byte-stable: the B22/B24 fields are only serialised when
    # they were actually set.  Older revisions never carried them.
    if candidate.get("revision_index") is None:
        result.pop("revision_index", None)
    if candidate.get("revision_number") is None:
        result.pop("revision_number", None)
    if not candidate.get("revision_label"):
        result.pop("revision_label", None)
    if not candidate.get("acceptance_pack_statement"):
        result.pop("acceptance_pack_statement", None)
    return result


def clear_model_reported_degradation(payload: dict[str, Any]) -> dict[str, Any]:
    """Distinguish a model's self-reported runtime-check limitation from provider degradation.

    The shared status rules use ``degraded`` for the case where the configured Critic was
    unreachable and an offline checker supplied the verdict. A real Critic sometimes sets the
    schema field itself because it could not execute runtime checks. The runner executes those
    mandatory checks deterministically, so a self-reported flag from a real, completed call is
    not system degradation. The raw response keeps the model's original flag; the final
    payload records the interpretation separately.
    """
    identifiers = payload.get("audit_identifiers") or {}
    used = str(identifiers.get("used_provider") or "").strip().lower()
    configured = str(identifiers.get("configured_provider") or "").strip().lower()
    if not payload.get("degraded"):
        return {"changed": False}
    if used and used not in {"offline", "mock", "unknown"} and used == configured:
        trace = payload.setdefault("audit_trace", {})
        trace["model_self_reported_degraded"] = True
        trace["model_degradation_reason"] = str(
            payload.get("degradation_reason") or ""
        )
        trace["system_degradation_interpretation"] = (
            "cleared: the configured real Critic provider was used and the mandatory "
            "deterministic checks completed"
        )
        payload["degraded"] = False
        payload["degradation_reason"] = ""
        return {"changed": True, "used_provider": used, "configured_provider": configured}
    return {"changed": False}


def merge_scenario_b_checks(
    audit_payload: dict[str, Any],
    document: dict[str, Any],
    live_inputs: dict[str, Any],
    *,
    candidate_acceptance_status: str = "NOT_EVALUATED",
    evidence_text: str | None = None,
) -> dict[str, Any]:
    """Run the Scenario B semantic and consistency checks and fold them into the real audit.

    The raw model response and the calibration record remain preserved; the final verdict
    reflects both the Critic findings and these deterministic mandatory checks. Grounding is
    still the unchanged ``compute_grounding`` ratio.  ``evidence_text`` must be the frozen
    evidence block the candidate was built and the Critic was shown; omitting it reconstructs
    the evidence from the live inputs, which can be stale for a versioned candidate.
    """
    payload = copy.deepcopy(audit_payload)
    degradation_interpretation = clear_model_reported_degradation(payload)
    report = CritiqueReport.model_validate(
        {
            key: value
            for key, value in payload.items()
            if key in CritiqueReport.model_fields
        }
    )
    trace = dict(payload.get("audit_trace") or {})
    calibration = dict(trace.get("calibration") or {})
    deterministic_checks = [
        item
        for item in (trace.get("deterministic_checks") or [])
        if item.get("name")
        not in {"scenario_b_semantic_support", "scenario_b_commercial_consistency"}
    ]
    mandatory_errors = list(trace.get("errors") or [])
    known = {
        (finding.category.value, str(finding.location), finding.description)
        for finding in report.findings
    }

    semantic = semantic_verification_report(
        document, live_inputs["semantic_matrix"], live_inputs["manifest"]
    )
    consistency = scenario_b_consistency_findings(document, live_inputs["commercial"])

    semantic_findings: list[dict[str, Any]] = []
    for error in semantic.get("errors") or []:
        match = re.search(r"clause\s+(\d+)", error, flags=re.IGNORECASE)
        location = match.group(1) if match else "global"
        key = (FindingCategory.UNSUPPORTED_CLAIM.value, location, error)
        if key in known:
            continue
        finding = CriticFinding(
            category=FindingCategory.UNSUPPORTED_CLAIM,
            severity=Severity.HIGH,
            location=location,
            description=error,
            evidence=(
                f"Scenario B semantic verifier {semantic.get('semantic_verification_version')}; "
                f"grounding ratio {semantic.get('grounding_ratio')}."
            ),
            remediation=(
                "Cite only evidence chunks that substantively support the material claim, as "
                "listed in the semantic support matrix; remove irrelevant existing citations."
            ),
        )
        report.findings.append(finding)
        known.add(key)
        semantic_findings.append(
            {
                "category": finding.category.value,
                "severity": finding.severity.value,
                "location": finding.location,
                "description": finding.description,
                "remediation": finding.remediation,
            }
        )

    consistency_findings: list[dict[str, Any]] = []
    for item in consistency:
        key = (
            str(item.get("category")),
            str(item.get("location")),
            str(item.get("description")),
        )
        if key in known:
            continue
        finding = CriticFinding(
            category=FindingCategory(item["category"]),
            severity=Severity(item["severity"]),
            location=str(item["location"]),
            description=str(item["description"]),
            evidence="Deterministic Scenario B commercial consistency check.",
            remediation=str(item["remediation"]),
        )
        report.findings.append(finding)
        known.add(key)
        consistency_findings.append(
            {
                "category": finding.category.value,
                "severity": finding.severity.value,
                "location": finding.location,
                "description": finding.description,
                "remediation": finding.remediation,
            }
        )

    phase516 = (
        phase516_checks(
            document,
            live_inputs,
            pdf_text=_live_pdf_text(document),
            evidence_text=evidence_text,
        )
        if owner_decisions_5_16(live_inputs.get("commercial") or {})
        else {"ok": True, "checks": {}, "applicable": False}
    )
    phase516_findings: list[dict[str, Any]] = []
    for check_name, check in (phase516.get("checks") or {}).items():
        for item in check.get("findings") or []:
            key = (
                FindingCategory.COMMERCIAL_RISK.value,
                str(item.get("location")),
                str(item.get("description")),
            )
            if key in known:
                continue
            finding = CriticFinding(
                category=FindingCategory.COMMERCIAL_RISK,
                severity=Severity.HIGH,
                location=str(item.get("location")),
                description=str(item.get("description")),
                evidence=f"Deterministic Scenario B Phase 5.16 check: {check_name}.",
                remediation=str(item.get("remediation")),
            )
            report.findings.append(finding)
            known.add(key)
            phase516_findings.append(
                {
                    "category": finding.category.value,
                    "severity": finding.severity.value,
                    "location": finding.location,
                    "description": finding.description,
                    "remediation": finding.remediation,
                    "check": check_name,
                }
            )

    deterministic_checks.append(
        {
            "name": "scenario_b_phase516_checks",
            "status": "completed",
            "findings": phase516_findings,
            "added": len(phase516_findings),
            "error": "",
            "checks": phase516.get("checks") or {},
            "applicable": bool(phase516.get("applicable")),
        }
    )

    phase517 = phase517_checks(document, live_inputs, evidence_text=evidence_text)
    phase517_findings: list[dict[str, Any]] = []
    for check_name, check in (phase517.get("checks") or {}).items():
        for item in check.get("findings") or []:
            key = (
                FindingCategory.COMMERCIAL_RISK.value,
                str(item.get("location")),
                str(item.get("description")),
            )
            if key in known:
                continue
            finding = CriticFinding(
                category=FindingCategory.COMMERCIAL_RISK,
                severity=Severity.HIGH,
                location=str(item.get("location")),
                description=str(item.get("description")),
                evidence=f"Deterministic Scenario B Phase 5.17 check: {check_name}.",
                remediation=str(item.get("remediation")),
            )
            report.findings.append(finding)
            known.add(key)
            phase517_findings.append(
                {
                    "category": finding.category.value,
                    "severity": finding.severity.value,
                    "location": finding.location,
                    "description": finding.description,
                    "remediation": finding.remediation,
                    "check": check_name,
                }
            )
    deterministic_checks.append(
        {
            "name": "scenario_b_phase517_checks",
            "status": "completed",
            "findings": phase517_findings,
            "added": len(phase517_findings),
            "error": "",
            "checks": phase517.get("checks") or {},
            "applicable": bool(phase517.get("applicable")),
        }
    )
    deterministic_checks.append(
        {
            "name": "scenario_b_semantic_support",
            "status": "completed",
            "findings": semantic_findings,
            "added": len(semantic_findings),
            "error": "",
            "semantic_verification_version": semantic.get(
                "semantic_verification_version"
            ),
            "grounding_formula": "compute_grounding (unchanged)",
            "grounding_ratio": semantic.get("grounding_ratio"),
            "claims": semantic.get("claims"),
            "claims_verified": semantic.get("claims_verified"),
        }
    )
    deterministic_checks.append(
        {
            "name": "scenario_b_commercial_consistency",
            "status": "completed",
            "findings": consistency_findings,
            "added": len(consistency_findings),
            "error": "",
            "checks": list(_CONSISTENCY_CHECKS),
        }
    )

    report.raw_quality_score = report.raw_quality_score or report.quality_score
    report.quality_score = score_from_findings(report)
    report.passed = (
        not report.findings
        and not report.blocking_findings
        and report.quality_score >= QUALITY_PASS_THRESHOLD
    )
    if mandatory_errors:
        status = AuditStatus.ERROR
        status_reason = (
            "mandatory deterministic audit check(s) failed: " + "; ".join(mandatory_errors)
        )
    elif report.degraded:
        status = AuditStatus.ERROR
        status_reason = report.degradation_reason or "the Critic verdict was degraded"
    elif report.passed and not str(report.summary or "").strip():
        status = AuditStatus.INCOMPLETE
        status_reason = "the Critic returned no summary; the report cannot support a PASS"
    elif report.passed:
        status = AuditStatus.PASS
        status_reason = (
            "all mandatory checks completed; agreed thresholds met; no active findings"
        )
    else:
        status = AuditStatus.FAIL
        status_reason = (
            "all mandatory checks completed but the document-quality verdict failed"
            if not report.findings
            else "all mandatory checks completed; active findings remain"
        )
    report.passed = status is AuditStatus.PASS

    calibration.update(
        {
            "final_findings": len(report.findings),
            "final_blocking": len(report.blocking_findings),
            "final_quality_score": report.quality_score,
            "verdict_before_status_gate": bool(report.passed),
            "scenario_b_semantic_verification_version": semantic.get(
                "semantic_verification_version"
            ),
            "scenario_b_semantic_ok": semantic.get("ok"),
            "scenario_b_commercial_consistency_ok": not consistency,
            "deterministic_checks_added": len(semantic_findings)
            + len(consistency_findings)
            + len(phase516_findings)
            + len(phase517_findings),
            "model_reported_degradation_interpretation": degradation_interpretation,
        }
    )
    trace.update(
        {
            "audit_status": status.value,
            "audit_status_reason": status_reason,
            "calibration": calibration,
            "deterministic_checks": deterministic_checks,
            "mandatory_checks_complete": not mandatory_errors,
            "errors": mandatory_errors,
            "scenario_b_semantic_verification": semantic,
            "scenario_b_consistency": {
                "ok": not consistency,
                "findings": consistency,
                "checks": list(_CONSISTENCY_CHECKS),
            },
        }
    )
    payload.update(
        {
            "passed": report.passed,
            "quality_score": report.quality_score,
            "raw_quality_score": report.raw_quality_score,
            "grounding_ratio": report.grounding_ratio,
            "hallucination_score": report.hallucination_score,
            "summary": report.summary,
            "findings": [finding.model_dump(mode="json") for finding in report.findings],
            "findings_complete": not mandatory_errors,
            "degraded": report.degraded,
            "audit_status": status.value,
            "audit_status_reason": status_reason,
            "audit_error": "; ".join(mandatory_errors),
            "audit_trace": trace,
            "calibration_record": calibration,
            "candidate_acceptance_status": candidate_acceptance_status,
            "human_approval_status": "NOT_REQUESTED",
            "publication_eligibility": "NOT_ELIGIBLE",
        }
    )
    layers = verdict_layers_of(payload)
    payload["raw_audit_verdict"] = layers["raw"]
    payload["final_audit_verdict"] = {
        "passed": report.passed,
        "quality_score": report.quality_score,
        "findings_count": len(report.findings),
        "audit_execution_status": audit_execution_status_of(payload).value,
        "document_quality_status": document_quality_status_of(payload).value,
    }
    payload.update(unified_audit_status(payload))
    return payload


# --------------------------------------------------------------------------------------
# Candidate Acceptance helpers
# --------------------------------------------------------------------------------------


def approved_commercial_terms_intact(
    document: dict[str, Any],
    live_inputs: dict[str, Any],
    *,
    evidence_text: str | None = None,
) -> bool:
    """The candidate still matches the approved commercial parameters and evidence rules."""
    validation = validate_live_document(document, live_inputs, evidence_text=evidence_text)
    return bool(validation["ok"])


def candidate_acceptance(
    *,
    parent_document: dict[str, Any],
    parent_audit: dict[str, Any],
    candidate_document: dict[str, Any],
    candidate_audit: dict[str, Any],
    live_inputs: dict[str, Any],
    expected_changed_clauses: set[str],
    expected_changed_fields: set[str] | None = None,
    earlier_findings: list[dict[str, Any]] | None = None,
    pre_existing: dict[str, bool] | None = None,
    evidence_text: str | None = None,
) -> dict[str, Any]:
    """Apply the unchanged Candidate Acceptance rule to a repaired live candidate.

    ``expected_changed_fields`` lets the caller bind an authorised commercial variation (for
    example the B8 P1 trigger and Schedule 2) to exact expected field changes.  It does not
    loosen the rule: any other changed field remains a material regression.
    """
    from dataclasses import asdict

    from .scenario_b import sow_change_summary

    protected_terms_intact = bool(
        approved_commercial_terms_intact(
            candidate_document, live_inputs, evidence_text=evidence_text
        )
        and locked_terms_intact(parent_document, candidate_document)
        and parent_document.get("total_value_usd") == candidate_document.get("total_value_usd")
    )
    from .scenario_b_fixtures import _schedule_2

    expected_schedules = [
        live_schedule_1(live_inputs["blueprint"]),
        _schedule_2(live_inputs["commercial"]),
    ]
    expected_fields = set(expected_changed_fields or ())
    if candidate_document.get("schedules") == expected_schedules:
        expected_fields.add("schedules")
    change_summary = sow_change_summary(
        parent_document,
        candidate_document,
        expected_changed_clauses=expected_changed_clauses,
        expected_changed_fields=expected_fields,
    )
    decision = evaluate_candidate(
        parent=list(parent_audit.get("findings") or []),
        candidate=list(candidate_audit.get("findings") or []),
        fresh_audit_complete=audit_report_is_complete(candidate_audit),
        audit_passed=audit_report_passed(candidate_audit) is True,
        protected_terms_intact=protected_terms_intact,
        material_regression=bool(change_summary.get("material_regression")),
        use_tracking=True,
    )
    return {
        "accepted": bool(decision.accepted),
        "reason": decision.reason,
        "removed": list(decision.removed),
        "persisting": list(decision.persisting),
        "new_findings": list(decision.new_findings),
        "new_blockers": list(decision.new_blockers),
        "fresh_audit_complete": audit_report_is_complete(candidate_audit),
        "audit_passed": audit_report_passed(candidate_audit) is True,
        "protected_terms_intact": protected_terms_intact,
        "material_regression": bool(change_summary.get("material_regression")),
        "commercial_terms_report": {
            "intact": bool(protected_terms_intact),
            "payment_schedule_identical_to_parent": (
                change_summary.get("payment_schedule_identical") is True
            ),
            "acceptance_process_identical": (
                change_summary.get("acceptance_process_identical") is True
            ),
        },
        "change_summary": change_summary,
        "finding_classification": [
            asdict(item)
            for item in classify_finding_origin(
                previous=list(parent_audit.get("findings") or []),
                current=list(candidate_audit.get("findings") or []),
                earlier=list(earlier_findings or []),
                pre_existing=pre_existing,
            )
        ],
        "candidate_acceptance_status": "ACCEPTED" if decision.accepted else "REJECTED",
    }


def standalone_acceptance(
    *,
    document: dict[str, Any],
    audit: dict[str, Any],
    live_inputs: dict[str, Any],
) -> dict[str, Any]:
    """The initial-generation gate: complete real audit, no findings and valid approved inputs."""
    validation = validate_live_document(document, live_inputs)
    passed = (
        audit_report_is_complete(audit)
        and audit_report_passed(audit) is True
        and validation["ok"]
    )
    return {
        "accepted": bool(passed),
        "reason": (
            "initial generation passed a complete real audit and all deterministic checks; "
            "no candidate-vs-parent defect comparison applies"
            if passed
            else "the initial generation did not pass the complete audit and deterministic checks"
        ),
        "fresh_audit_complete": audit_report_is_complete(audit),
        "audit_passed": audit_report_passed(audit) is True,
        "deterministic_validation_ok": validation["ok"],
        "candidate_acceptance_status": "NOT_EVALUATED",
        "note": (
            "Candidate Acceptance compares a repair candidate with its parent. The initial "
            "generation has no parent; its standalone gate is reported separately and does not "
            "weaken Candidate Acceptance for any later repair candidate."
        ),
    }
