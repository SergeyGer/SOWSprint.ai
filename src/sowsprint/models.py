"""Domain model for the SOWSprint pipeline.

These Pydantic models serve three roles simultaneously:

1. **Graph state contract** — the typed payload threaded through the LangGraph nodes.
2. **LLM structured-output schema** — each one is handed to the provider as a JSON
   schema, so agent output is validated before it can reach a downstream node.
3. **UI rendering model** — Chainlit steps and the final report render directly from
   these objects, so the presentation layer never parses free text.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import Enum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.json_schema import SkipJsonSchema

# --------------------------------------------------------------------------------------
# Enumerations
# --------------------------------------------------------------------------------------


class Jurisdiction(str, Enum):
    """Compliance regime driving retrieval-time metadata filtering.

    ``BOTH`` exists because the most common transatlantic engagement is neither purely
    European nor purely American: a US parent processing EU personal data is subject to
    GDPR *and* SEC disclosure duties at once, and a contract satisfying only one regime
    is not a partial success — it is unenforceable in the other.
    """

    EU = "EU"
    US = "US"
    BOTH = "BOTH"

    @property
    def label(self) -> str:
        return {
            Jurisdiction.EU: "European Union — GDPR & EU AI Act",
            Jurisdiction.US: "United States — SEC & Delaware corporate law",
            Jurisdiction.BOTH: (
                "Dual regime — EU (GDPR & EU AI Act) and US (SEC, Delaware, CCPA)"
            ),
        }[self]

    @property
    def short_label(self) -> str:
        return {
            Jurisdiction.EU: "EU",
            Jurisdiction.US: "US",
            Jurisdiction.BOTH: "EU + US",
        }[self]

    @property
    def regimes(self) -> tuple[Jurisdiction, ...]:
        """The concrete regimes this selection covers.

        ``BOTH`` expands to its two members and the single-regime values return
        themselves, so callers iterate uniformly without special-casing.
        """
        if self is Jurisdiction.BOTH:
            return (Jurisdiction.EU, Jurisdiction.US)
        return (self,)

    @classmethod
    def coerce(cls, value: object, default: Jurisdiction | None = None) -> Jurisdiction:
        """Parse a UI value, tolerating case, spacing and common aliases."""
        if isinstance(value, cls):
            return value
        fallback = default or cls.EU
        if value is None:
            return fallback
        text = str(value).strip().upper().replace(" ", "").replace("+", "")
        return {
            "EU": cls.EU,
            "EUROPE": cls.EU,
            "GERMANY": cls.EU,
            "DE": cls.EU,
            "US": cls.US,
            "USA": cls.US,
            "UNITEDSTATES": cls.US,
            "BOTH": cls.BOTH,
            "EUUS": cls.BOTH,
            "DUAL": cls.BOTH,
            "ALL": cls.BOTH,
        }.get(text, fallback)


class ScopeStatus(str, Enum):
    """Triage verdict; controls the human-in-the-loop branch of the state graph."""

    INCOMPLETE = "INCOMPLETE"
    COMPLETE = "COMPLETE"


class Severity(str, Enum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

    @property
    def weight(self) -> float:
        return {
            Severity.INFO: 0.0,
            Severity.LOW: 0.05,
            Severity.MEDIUM: 0.12,
            Severity.HIGH: 0.25,
            Severity.CRITICAL: 0.5,
        }[self]


class FindingCategory(str, Enum):
    HALLUCINATION = "hallucination"
    UNSUPPORTED_CLAIM = "unsupported_claim"
    COMPLIANCE_GAP = "compliance_gap"
    SCOPE_DRIFT = "scope_drift"
    COMMERCIAL_RISK = "commercial_risk"
    AMBIGUITY = "ambiguity"
    MISSING_CLAUSE = "missing_clause"
    TEMPLATE_DEVIATION = "template_deviation"


class AuditStatus(str, Enum):
    """Explicit outcome of a persisted audit report.

    PASS    all mandatory checks completed, thresholds respected and no active finding remains
    FAIL    all mandatory checks completed but findings remain or the quality threshold was not met
    INCOMPLETE mandatory audit content/checks were incomplete (including a summary-less report)
    ERROR   a technical failure prevented a trustworthy audit (e.g. a deterministic check raised)

    These are the legacy single-status projection of the Phase 5.8A execution/document-quality model.
    Only PASS qualifies as a document-quality pass; INCOMPLETE and ERROR leave the candidate unverified and are
    never equivalent to "no findings". A PASS verdict never grants human approval or publication by itself.
    """

    PASS = "PASS"
    FAIL = "FAIL"
    INCOMPLETE = "INCOMPLETE"
    ERROR = "ERROR"


class NodeName(str, Enum):
    TRIAGE = "triage"
    ARCHITECT = "architect"
    LEGAL = "legal"
    CRITIC = "critic"
    TOOLS = "tools"
    FINALIZE = "finalize"


# --------------------------------------------------------------------------------------
# Stage 1 — Triage output
# --------------------------------------------------------------------------------------


class ClarificationQuestion(BaseModel):
    """A single blocking scoping question posed to the human in the loop."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(description="Stable slug, e.g. 'integration_targets'.")
    question: str = Field(description="One crisp question, answerable in a sentence.")
    why_blocking: str = Field(description="Why the contract cannot be drafted without it.")
    variable: str = Field(description="Name of the scoping variable this resolves.")
    suggested_answers: list[str] = Field(
        default_factory=list,
        max_length=4,
        description="Optional quick-pick answers rendered as UI buttons.",
    )


class RequirementScope(BaseModel):
    """Normalised interpretation of the raw customer requirement."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(description="Short engagement title.")
    client_name: str = Field(default="Client", description="Buying organisation.")
    vendor_name: str = Field(default="SOWSprint Delivery Team")
    business_goal: str = Field(description="The outcome the client is buying.")
    problem_statement: str = Field(default="")
    deliverables: list[str] = Field(default_factory=list, min_length=0)
    out_of_scope: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    integrations: list[str] = Field(default_factory=list)
    target_users: list[str] = Field(default_factory=list)
    success_metrics: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    compliance_flags: list[str] = Field(
        default_factory=list,
        description="Regulatory triggers detected, e.g. 'personal data', 'PCI DSS'.",
    )
    jurisdiction: Jurisdiction = Jurisdiction.EU
    timeline_weeks: int | None = Field(default=None, ge=1, le=260)
    budget_range: str | None = None
    team_size: int | None = Field(default=None, ge=1, le=500)
    status: ScopeStatus = ScopeStatus.INCOMPLETE
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    clarifying_questions: list[ClarificationQuestion] = Field(default_factory=list)
    missing_variables: list[str] = Field(default_factory=list)
    detected_signals: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Explainability trail: which matched keywords drove which inference. Values are "
            "lists of matched signals, or nested maps (e.g. compliance/jurisdiction) when a "
            "single variable is supported by several distinct signal families."
        ),
    )
    revision: int = Field(default=0, ge=0, description="Incremented on each clarification round.")

    @field_validator("clarifying_questions")
    @classmethod
    def _at_most_three_questions(
        cls, v: list[ClarificationQuestion]
    ) -> list[ClarificationQuestion]:
        """The PRD mandates exactly three targeted questions, never a wall of them."""
        return v[:3]

    @property
    def is_actionable(self) -> bool:
        return self.status is ScopeStatus.COMPLETE and bool(self.deliverables)

    def question_texts(self) -> list[str]:
        return [q.question for q in self.clarifying_questions]

    def short_summary(self) -> str:
        parts = [self.title, f"{len(self.deliverables)} deliverables"]
        if self.timeline_weeks:
            parts.append(f"{self.timeline_weeks}w")
        if self.jurisdiction:
            parts.append(self.jurisdiction.value)
        return " · ".join(parts)


# --------------------------------------------------------------------------------------
# Stage 2 — Architect output
# --------------------------------------------------------------------------------------


class TechChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    layer: str = Field(description="e.g. 'frontend', 'data', 'infrastructure'.")
    technology: str
    rationale: str
    alternatives_considered: list[str] = Field(default_factory=list)


class AcceptanceCriterion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    given: str
    when: str
    then: str

    def render(self) -> str:
        return f"GIVEN {self.given} WHEN {self.when} THEN {self.then}"


class UserStory(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(description="Jira-style issue key fragment, e.g. 'AUTH-3'.")
    title: str
    as_a: str
    i_want: str
    so_that: str
    acceptance_criteria: list[AcceptanceCriterion] = Field(default_factory=list)
    story_points: int = Field(default=3, ge=1, le=21)
    priority: Literal["Highest", "High", "Medium", "Low", "Lowest"] = "Medium"
    labels: list[str] = Field(default_factory=list)
    depends_on: list[str] = Field(default_factory=list)

    def render_statement(self) -> str:
        return f"As a {self.as_a}, I want {self.i_want}, so that {self.so_that}."


class Epic(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str
    name: str
    objective: str
    stories: list[UserStory] = Field(default_factory=list)

    @property
    def total_points(self) -> int:
        return sum(s.story_points for s in self.stories)


class Milestone(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    objective: str
    duration_weeks: int = Field(default=2, ge=1, le=52)
    epics: list[Epic] = Field(default_factory=list)

    @property
    def total_points(self) -> int:
        return sum(e.total_points for e in self.epics)

    @property
    def story_count(self) -> int:
        return sum(len(e.stories) for e in self.epics)


class TechnicalBlueprint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    solution_overview: str
    architecture_style: str = Field(default="Modular monolith with event-driven workers")
    tech_stack: list[TechChoice] = Field(default_factory=list)
    milestones: list[Milestone] = Field(default_factory=list)
    non_functional_requirements: list[str] = Field(default_factory=list)
    definition_of_done: list[str] = Field(default_factory=list)
    estimated_total_points: int = Field(default=0, ge=0)
    estimated_duration_weeks: int = Field(default=0, ge=0)

    def all_stories(self) -> list[UserStory]:
        return [s for m in self.milestones for e in m.epics for s in e.stories]

    def recompute_totals(self) -> None:
        self.estimated_total_points = sum(m.total_points for m in self.milestones)
        self.estimated_duration_weeks = sum(m.duration_weeks for m in self.milestones)


# --------------------------------------------------------------------------------------
# Stage 3 — Legal / SOW output
# --------------------------------------------------------------------------------------


class PaymentMilestone(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    trigger: str = Field(description="Objective event releasing the payment.")
    percentage: float = Field(ge=0.0, le=100.0)
    amount_usd: float | None = Field(default=None, ge=0.0)


class SOWClause(BaseModel):
    model_config = ConfigDict(extra="forbid")

    number: str = Field(description="e.g. '4.2'.")
    heading: str
    body: str
    citations: list[str] = Field(
        default_factory=list,
        description="Chunk IDs retrieved from the compliance corpus supporting this clause.",
    )
    jurisdiction_tags: list[str] = Field(default_factory=list)
    locked: bool = Field(
        default=False,
        description=(
            "A clause the parties have already agreed. Revision must return it "
            "byte-identical; the guarantee is enforced in code, not requested of the "
            "model."
        ),
    )


class SOWDocument(BaseModel):
    """The generated Statement of Work."""

    model_config = ConfigDict(extra="forbid")

    title: str
    client_name: str
    vendor_name: str
    #: The date of the last signature.  An unsigned draft must not silently acquire today's date, so the
    #: default is ``None`` (not yet effective).  Historical documents that stored a concrete date still parse.
    effective_date: date | None = Field(
        default=None,
        description="Date of the last signature; null until the agreement is signed.",
    )
    #: How the Effective Date is determined.  Revision 6 uses ``date_of_last_signature``.
    effective_date_basis: str = ""
    #: A planned start date is a separate planning input and never becomes the Effective Date by itself.
    planned_project_start_date: date | None = None
    #: Whether milestone periods are relative weeks or fixed calendar dates.  Revision 6 uses relative weeks.
    schedule_basis: str = ""
    #: The approved Technical Blueprint identity attached as Schedule 6 (Phase 5.11).
    blueprint_id: str = ""
    blueprint_version: str = ""
    blueprint_sha256: str = ""
    jurisdiction: Jurisdiction = Jurisdiction.EU
    governing_law: str = ""
    executive_summary: str = ""
    clauses: list[SOWClause] = Field(default_factory=list)
    payment_schedule: list[PaymentMilestone] = Field(default_factory=list)
    total_value_usd: float | None = Field(default=None, ge=0.0)
    compliance_notes: list[str] = Field(default_factory=list)
    assumptions_and_dependencies: list[str] = Field(default_factory=list)
    acceptance_process: str = ""
    change_control: str = ""
    termination: str = ""
    data_protection: str = ""
    intellectual_property: str = ""
    #: Schedules/annexes attached to this SOW (Phase 5.3): the same set is given to Critic, Workspace and Export.
    schedules: list[dict[str, Any]] = Field(default_factory=list)
    retrieved_evidence_ids: list[str] = Field(default_factory=list)
    #: Legacy 0-based internal revision index.  Kept for backward compatibility with saved
    #: Scenario B revisions and rebuilds.
    revision: int = Field(default=0, ge=0, description="Incremented by each revision.")
    #: Phase 5.17A B22 explicit revision traceability.  ``revision_index`` is the 0-based
    #: internal index, ``revision_number`` the 1-based user-facing number and
    #: ``revision_label`` the single display label (for example ``Revision 7``).
    revision_index: int | None = Field(default=None, ge=0)
    revision_number: int | None = Field(default=None, ge=1)
    revision_label: str = ""
    #: Phase 5.17A B24 exact acceptance-pack statement at generation time.
    acceptance_pack_statement: str = ""
    generated_at: datetime = Field(default_factory=datetime.utcnow)

    def locked_numbers(self) -> list[str]:
        return [clause.number for clause in self.clauses if clause.locked]

    def word_count(self) -> int:
        return len(" ".join(c.body for c in self.clauses).split())

    def clause_index(self) -> dict[str, SOWClause]:
        return {c.number: c for c in self.clauses}


# --------------------------------------------------------------------------------------
# Stage 4 — Critic output
# --------------------------------------------------------------------------------------


class CriticFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: FindingCategory
    severity: Severity
    location: str = Field(description="Clause number, milestone key, or 'global'.")
    description: str
    evidence: str = Field(default="", description="Quote or retrieval id proving the finding.")
    remediation: str = Field(description="Concrete instruction for the upstream agent.")
    target_node: NodeName = NodeName.LEGAL

    @property
    def is_blocking(self) -> bool:
        return self.severity in (Severity.HIGH, Severity.CRITICAL)


class ClauseChange(BaseModel):
    """One clause's fate between two revisions of a contract."""

    model_config = ConfigDict(extra="forbid")

    number: str
    heading: str
    change: Literal["added", "removed", "modified", "unchanged", "locked"]
    old_body: str = ""
    new_body: str = ""
    old_citations: list[str] = Field(default_factory=list)
    new_citations: list[str] = Field(default_factory=list)

    @property
    def is_edit(self) -> bool:
        return self.change in ("added", "removed", "modified")


class SOWDiff(BaseModel):
    """Clause-level comparison of two contract revisions."""

    model_config = ConfigDict(extra="forbid")

    changes: list[ClauseChange] = Field(default_factory=list)
    from_revision: int = 0
    to_revision: int = 1

    @property
    def edited(self) -> list[ClauseChange]:
        return [c for c in self.changes if c.is_edit]

    @property
    def preserved(self) -> list[ClauseChange]:
        return [c for c in self.changes if c.change == "locked"]

    def summary(self) -> str:
        counts: dict[str, int] = {}
        for change in self.changes:
            counts[change.change] = counts.get(change.change, 0) + 1
        parts = [f"{count} {name}" for name, count in sorted(counts.items())]
        return ", ".join(parts) if parts else "no clauses"


def diff_sow(previous: SOWDocument, current: SOWDocument) -> SOWDiff:
    """Compare two contract revisions clause by clause.

    Matching is by clause number first (the stable identifier across a revision) and
    by heading as a fallback, so a renumbered clause is still recognised as an edit
    rather than as a delete plus an add.
    """
    diff = SOWDiff(
        from_revision=previous.revision,
        to_revision=current.revision,
    )
    by_number = {c.number: c for c in previous.clauses}
    by_heading = {c.heading.casefold(): c for c in previous.clauses}
    matched: set[str] = set()

    for clause in current.clauses:
        old = by_number.get(clause.number) or by_heading.get(clause.heading.casefold())
        if old is not None:
            matched.add(old.number)
        if clause.locked:
            change = "locked"
        elif old is None:
            change = "added"
        elif old.body.strip() == clause.body.strip():
            change = "unchanged"
        else:
            change = "modified"
        diff.changes.append(
            ClauseChange(
                number=clause.number,
                heading=clause.heading,
                change=change,  # type: ignore[arg-type]
                old_body=old.body if old else "",
                new_body=clause.body,
                old_citations=list(old.citations) if old else [],
                new_citations=list(clause.citations),
            )
        )

    for clause in previous.clauses:
        if clause.number not in matched:
            diff.changes.append(
                ClauseChange(
                    number=clause.number,
                    heading=clause.heading,
                    change="removed",
                    old_body=clause.body,
                    old_citations=list(clause.citations),
                )
            )
    return diff


class CritiqueReport(BaseModel):
    """LLM-as-a-Judge verdict gating progression to the deliverables stage."""

    model_config = ConfigDict(extra="forbid")

    passed: bool
    quality_score: float = Field(ge=0.0, le=1.0)
    hallucination_score: float = Field(
        default=0.0, ge=0.0, le=1.0, description="0 = fully grounded, 1 = fabricated."
    )
    grounding_ratio: float = Field(
        default=1.0, ge=0.0, le=1.0, description="Share of claims traceable to retrieved evidence."
    )
    summary: str = ""
    findings: list[CriticFinding] = Field(default_factory=list)
    #: True when the configured judge was unreachable and the verdict came from the
    #: deterministic offline checker instead. Such a verdict is not a judgement of the
    #: contract and must not be presented as one.
    degraded: bool = False
    degradation_reason: str = ""
    #: Claims the deterministic cross-check refuted. Kept for transparency — a judge
    #: that invented eleven missing clauses is worth knowing about — but deliberately
    #: OUTSIDE ``findings``, because a claim proven false is not a defect and must not
    #: weigh on the score.
    dismissed: list[str] = Field(default_factory=list)
    #: The judge's own score before verification, retained so the adjustment is visible
    #: rather than silent.
    raw_quality_score: float | None = None
    #: Grounding counted from the document's own citations. `grounding_ratio` is this
    #: value; `judge_grounding_estimate` is what the model said before it was replaced,
    #: kept so a judge that is consistently generous about grounding is visible.
    measured_grounding: float | None = None
    judge_grounding_estimate: float | None = None

    checked_clauses: int = Field(default=0, ge=0)
    unsupported_citations: list[str] = Field(default_factory=list)
    repair_instructions: list[str] = Field(
        default_factory=list, description="Ordered fix list handed back to the Legal node."
    )
    attempt: int = Field(default=0, ge=0)
    # Persistence-only audit metadata (Phase 5.7): excluded from the model's JSON Schema so the Critic is not
    # asked to produce it, but validated so a persisted report round-trips through state/checkpoint revalidation.
    audit_status: SkipJsonSchema[str] = ""
    audit_status_reason: SkipJsonSchema[str] = ""
    audit_error: SkipJsonSchema[str] = ""
    findings_complete: SkipJsonSchema[bool] = True
    audit_identifiers: SkipJsonSchema[dict[str, Any]] = Field(default_factory=dict)
    audit_trace: SkipJsonSchema[dict[str, Any]] = Field(default_factory=dict)
    candidate_acceptance: SkipJsonSchema[dict[str, Any] | None] = None
    # Phase 5.8A: the separate execution/document-quality/acceptance/approval/publication fields, plus the raw
    # model verdict, calibration record and final programmatic verdict kept in separate layers.
    audit_execution_status: SkipJsonSchema[str] = ""
    document_quality_status: SkipJsonSchema[str] = ""
    candidate_acceptance_status: SkipJsonSchema[str] = ""
    human_approval_status: SkipJsonSchema[str] = ""
    publication_eligibility: SkipJsonSchema[str] = ""
    raw_audit_verdict: SkipJsonSchema[dict[str, Any]] = Field(default_factory=dict)
    calibration_record: SkipJsonSchema[dict[str, Any]] = Field(default_factory=dict)
    final_audit_verdict: SkipJsonSchema[dict[str, Any]] = Field(default_factory=dict)

    @property
    def blocking_findings(self) -> list[CriticFinding]:
        return [f for f in self.findings if f.is_blocking]


# --------------------------------------------------------------------------------------
# Retrieval + telemetry value objects
# --------------------------------------------------------------------------------------


class RetrievedChunk(BaseModel):
    """One passage returned by the compliance-aware retriever."""

    model_config = ConfigDict(extra="forbid")

    chunk_id: str
    text: str
    source: str
    jurisdiction: str
    doc_type: str = "contract_clause"
    citation: str = ""
    dense_score: float = 0.0
    sparse_score: float = 0.0
    fused_score: float = 0.0
    rerank_score: float = 0.0
    rank: int = 0

    def to_context_block(self, index: int) -> str:
        """Render as an evidence block with an inline citation marker.

        The ``id=`` token is what the Legal agent copies into ``SOWClause.citations``
        and what the Critic later verifies against the corpus, so the two agents agree
        on citation identity without sharing any other state.
        """
        head = (
            f"[{index}] {self.citation or self.source} "
            f"(jurisdiction={self.jurisdiction}) id={self.chunk_id}"
        )
        return f"{head}\n{self.text.strip()}"


class TokenUsage(BaseModel):
    """Token + cost accounting for a single LLM call."""

    model_config = ConfigDict(extra="allow")

    model: str
    provider: str = "mock"
    node: str = "unknown"
    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    cached_tokens: int = Field(default=0, ge=0)
    cache_savings_usd: float = Field(default=0.0, ge=0.0)
    latency_ms: float = Field(default=0.0, ge=0.0)
    cost_usd: float = Field(default=0.0, ge=0.0)
    success: bool = True
    error: str | None = None

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class CostReport(BaseModel):
    """Aggregated session telemetry rendered by the sticky dashboard widget."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    cost_usd: float = 0.0
    #: Prompt-cache reads across the session, and what they avoided spending.
    cached_tokens: int = 0
    cache_savings_usd: float = 0.0
    budget_usd: float = 2.50
    by_node: dict[str, dict[str, float]] = Field(default_factory=dict)
    by_model: dict[str, dict[str, float]] = Field(default_factory=dict)
    #: Actual models per node (call counts), so a comparative experiment can prove which model each role used.
    models_by_node: dict[str, dict[str, int]] = Field(default_factory=dict)
    #: Actual providers per node (call counts), so a silent offline/mock fallback is visible.
    providers_by_node: dict[str, dict[str, int]] = Field(default_factory=dict)
    #: Calls per provider, including the offline engine as `offline`.
    #:
    #: This is what makes "engine: live or offline" answerable. The per-node and per-model
    #: aggregates say what ran and what it cost but not whether a model was called at all — and a
    #: run that silently degraded to the deterministic engine otherwise looks identical to one
    #: that did not.
    by_provider: dict[str, int] = Field(default_factory=dict)
    latency_ms_total: float = 0.0
    started_at: datetime = Field(default_factory=datetime.utcnow)
    last_call_at: datetime | None = None

    @property
    def budget_used_pct(self) -> float:
        if self.budget_usd <= 0:
            return 0.0
        return min(100.0, 100.0 * self.cost_usd / self.budget_usd)

    @property
    def budget_remaining_usd(self) -> float:
        return max(0.0, self.budget_usd - self.cost_usd)

    @property
    def avg_latency_ms(self) -> float:
        return self.latency_ms_total / self.calls if self.calls else 0.0


class JiraSyncResult(BaseModel):
    """Outcome of a downstream tool-calling integration."""

    model_config = ConfigDict(extra="forbid")

    target: Literal["jira", "notion"]
    dry_run: bool = True
    created: list[dict[str, Any]] = Field(default_factory=list)
    failed: list[dict[str, Any]] = Field(default_factory=list)
    summary: str = ""

    @property
    def created_count(self) -> int:
        return len(self.created)


class ArtifactRef(BaseModel):
    """A file produced for the user at the end of the run."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal[
        "sow_pdf",
        "sow_markdown",
        "backlog_markdown",
        "backlog_json",
        "jira_csv",
        "audit_markdown",
        "revision_markdown",
        "report_json",
        "playbook_json",
        "playbook_markdown",
    ]
    path: str
    label: str
    size_bytes: int = 0

    def exists(self) -> bool:
        from pathlib import Path

        return Path(self.path).is_file()


# --------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------


def stable_id(*parts: str, length: int = 12) -> str:
    """Deterministic short identifier derived from the given parts."""
    digest = hashlib.sha256("::".join(parts).encode("utf-8")).hexdigest()
    return digest[:length]


def default_signing_deadline(days: int = 14) -> date:
    return date.today() + timedelta(days=days)


AnnotatedGoal = Annotated[str, Field(min_length=3)]


# --------------------------------------------------------------------------------------
# Severity calibration policy
# --------------------------------------------------------------------------------------

#: Finding categories that may block a contract.
#:
#: Only defects that make an agreement unenforceable or expose a party to material
#: loss belong here. A judge model reliably identifies *what* is wrong but is
#: inconsistent about *how much it matters* — the same draft drew HIGH and CRITICAL
#: ratings on different runs for comparable issues. Deriving the blocking decision
#: from the category rather than from the model's severity label makes the gate
#: reproducible.
BLOCKING_CATEGORIES: frozenset[FindingCategory] = frozenset(
    {
        FindingCategory.HALLUCINATION,  # a fabricated citation
        FindingCategory.MISSING_CLAUSE,  # a mandatory clause absent
        FindingCategory.COMMERCIAL_RISK,  # payment arithmetic or unbounded liability
        FindingCategory.SCOPE_DRIFT,  # the contract contradicts the plan
    }
)

#: Severity ceiling applied to advisory categories when the model over-escalates.
ADVISORY_SEVERITY_CEILING = Severity.MEDIUM

#: Legacy deterministic severity rules.  Stored alongside historical calibration records so a
#: derived report names the rules it was produced under.  Phase 5.17B activates the prepared
#: ``5.16B-1`` rule set; the legacy rules remain selectable for offline historical
#: recalculation without rewriting any stored audit verdict.
LEGACY_SEVERITY_RULES_VERSION = "5.8B-1"

#: Version of the deterministic severity rules.  Phase 5.17B activates the previously prepared
#: ``5.16B-1`` rule set (including ``acceptance_payment_blocking_contradiction``).  Quality
#: thresholds, grounding and Candidate Acceptance are unchanged.
SEVERITY_RULES_VERSION = "5.16B-1"

#: Phase 5.16B prepared severity rule version, now active in Phase 5.17B.  The rule protects
#: contradictions that can block acceptance or payment from the automatic HIGH->MEDIUM
#: advisory-category ceiling.  Kept as a named constant for backward compatibility.
PREPARED_SEVERITY_RULES_VERSION = "5.16B-1"


@dataclass(frozen=True)
class MandatorySeverityRule:
    """A defect that must remain blocking until it is fixed or confirmed by a responsible specialist.

    Category alone is not a safe proxy for impact.  ``compliance_gap`` covers both a drafting ambiguity and a
    missing statutory return/deletion duty; the old policy capped every compliance gap at MEDIUM, which let a
    high-risk AI deployment gate and an unconfirmed liability cap pass as advisory.  These rules are deliberately
    narrow, evidence-anchored and deterministic; every other finding keeps the category-based policy.
    """

    rule_id: str
    label: str
    rationale: str
    required_patterns: tuple[str, ...]
    minimum_severity: Severity = Severity.HIGH

    def matches(self, finding: CriticFinding) -> bool:
        text = " ".join(
            part for part in (finding.description, finding.evidence, finding.remediation) if part
        )
        return all(re.search(pattern, text, re.IGNORECASE) for pattern in self.required_patterns)


#: The four mandatory topics agreed for this scenario (Phase 5.8B).  The patterns require every element of the
#: topic, not a single keyword, so an unrelated mention of a cap or a sub-processor is not escalated by accident.
MANDATORY_SEVERITY_RULES: tuple[MandatorySeverityRule, ...] = (
    MandatorySeverityRule(
        rule_id="high_risk_ai_production_gating",
        label="High-risk AI production gating",
        rationale=(
            "Production enablement of a high-risk AI feature must wait for all applicable mandatory conditions; "
            "limiting the gate to Customer-assigned gaps can permit unlawful deployment. A responsible specialist "
            "must confirm the determination before the feature is enabled."
        ),
        required_patterns=(
            r"\bhigh[- ]risk\b",
            r"\b(production|deploy\w*|enable\w*|gate\w*)\b",
            r"\b(gaps?|conditions?|obligations?|AI|predictions?|classification|mandatory)\b",
        ),
    ),
    MandatorySeverityRule(
        rule_id="personal_data_copy_return_deletion",
        label="Return/deletion of stored personal-data copies",
        rationale=(
            "Returning one copy while retaining others does not discharge the return-or-delete obligation. The "
            "contract must require deletion of existing personal-data copies, subject only to a legal retention "
            "exception, and a responsible specialist must confirm the drafting."
        ),
        required_patterns=(
            r"\b(return|delete|deletion|erase|erasure)\b",
            r"\b(copies|copy|personal[- ]data)\b",
            r"\b(existing|retained|remaining|stored|after)\b",
        ),
    ),
    MandatorySeverityRule(
        rule_id="subprocessor_data_processing_obligations",
        label="Sub-processor data-processing obligations",
        rationale=(
            "Personal data must not reach a sub-processor without an authorised list and equivalent Article 28 "
            "obligations. The list of names and authorities cannot be invented; a responsible specialist must "
            "confirm them before processing."
        ),
        required_patterns=(
            r"\bsub[- ]?processors?\b",
            r"\b(obligations?|flow[- ]?down|article 28|equivalent|authori[sz]ed|data[- ]protection|"
            r"data processing|list)\b",
        ),
    ),
    MandatorySeverityRule(
        rule_id="unconfirmed_liability_limits",
        label="Unconfirmed commercial liability limits presented as agreed",
        rationale=(
            "A liability cap that the customer has not confirmed must not be presented as an agreed operative "
            "term. Until written confirmation and qualified-counsel review, the caps remain proposals marked "
            "'TO BE CONFIRMED BY CLIENT'."
        ),
        required_patterns=(
            r"\bliability\b",
            r"\b(caps?|limits?|limitation|placeholder|amounts?)\b",
            r"\b(unconfirmed|to be confirmed|confirmation|confirm|placeholder|binding|agreed|operative|"
            r"client|customer)\b",
        ),
    ),
)


#: Phase 5.16B rule, activated in Phase 5.17B after the positive/negative regression tests and
#: the offline historical recalculation.  A contradiction or unresolvable condition that touches
#: an acceptance, Final Acceptance, payment, milestone, Hypercare or Warranty gate stays
#: blocking; it is not stylistic ambiguity.  The three required patterns are deliberately
#: narrow and evidence-anchored so ordinary drafting ambiguity still receives the advisory
#: ceiling.  Historical recalculation can still select ``LEGACY_SEVERITY_RULES_VERSION``.
ACCEPTANCE_PAYMENT_CONTRADICTION_RULE = MandatorySeverityRule(
    rule_id="acceptance_payment_blocking_contradiction",
    label="Contradiction capable of blocking acceptance or payment",
    rationale=(
        "A contradiction, circularity or unresolvable condition that can block a milestone "
        "acceptance, Final Acceptance, Hypercare, Warranty or payment trigger has the commercial "
        "effect of a missing clause. It must remain blocking until fixed or confirmed by a "
        "responsible specialist; genuine stylistic ambiguity stays advisory."
    ),
    required_patterns=(
        r"\b(contradict\w*|inconsisten\w*|conflict\w*|circular\w*|self[- ]referential|"
        r"unresolvable|deadlock|impossible|no\s+(?:timed\s+)?procedure|"
        r"without\s+(?:a\s+)?(?:timed\s+)?procedure)\b",
        r"\b(acceptance|final\s+acceptance|payment|P[1-6]|milestone|hypercare|warranty|"
        r"acceptance\s+pack)\b",
        r"\b(block\w*|prevent\w*|withhold\w*|cannot|can't|unable|never|impossible|"
        r"deadlock|depend\w*|requires?)\b",
    ),
)

#: The prepared rule set.  ``MANDATORY_SEVERITY_RULES`` remains the active 5.8B-1 set.
PREPARED_MANDATORY_SEVERITY_RULES = (
    *MANDATORY_SEVERITY_RULES,
    ACCEPTANCE_PAYMENT_CONTRADICTION_RULE,
)


@dataclass(frozen=True)
class SeverityCalibrationDecision:
    """One deterministic calibration decision, including the rule that produced it."""

    finding: CriticFinding
    action: str
    rule_id: str
    rationale: str
    before: Severity
    after: Severity

    def as_dict(self) -> dict[str, str]:
        return {
            "location": self.finding.location,
            "category": self.finding.category.value,
            "before": self.before.value,
            "after": self.after.value,
            "action": self.action,
            "rule_id": self.rule_id,
            "rationale": self.rationale,
        }


def mandatory_severity_rule(
    finding: CriticFinding, *, rules_version: str = SEVERITY_RULES_VERSION
) -> MandatorySeverityRule | None:
    """Return the first mandatory rule the finding matches, if any."""
    rules = (
        PREPARED_MANDATORY_SEVERITY_RULES
        if rules_version == PREPARED_SEVERITY_RULES_VERSION
        else MANDATORY_SEVERITY_RULES
    )
    return next((rule for rule in rules if rule.matches(finding)), None)


def is_mandatory_finding(
    finding: CriticFinding, *, rules_version: str = SEVERITY_RULES_VERSION
) -> bool:
    """True when the finding belongs to a mandatory topic that may not be downgraded by category."""
    return mandatory_severity_rule(finding, rules_version=rules_version) is not None


def calibrate_severity_decision(
    finding: CriticFinding, *, rules_version: str = SEVERITY_RULES_VERSION
) -> SeverityCalibrationDecision:
    """Apply the mandatory and advisory severity policy and record why.

    Mandatory topics are escalated to at least HIGH and are never capped.  Advisory categories keep the existing
    cap and blocking categories keep their model-assigned severity.  The rationale is part of the result so the
    persisted audit can explain every changed severity.
    """
    before = finding.severity
    mandatory = mandatory_severity_rule(finding, rules_version=rules_version)
    if mandatory is not None:
        if finding.severity.weight < mandatory.minimum_severity.weight:
            finding.severity = mandatory.minimum_severity
            return SeverityCalibrationDecision(
                finding, "escalated", mandatory.rule_id, mandatory.rationale, before, finding.severity
            )
        return SeverityCalibrationDecision(
            finding, "retained", mandatory.rule_id, mandatory.rationale, before, finding.severity
        )
    if finding.category in BLOCKING_CATEGORIES:
        return SeverityCalibrationDecision(
            finding,
            "retained",
            "blocking_category",
            "the finding category is blocking; the model's severity is retained",
            before,
            finding.severity,
        )
    if finding.severity.weight > ADVISORY_SEVERITY_CEILING.weight:
        finding.severity = ADVISORY_SEVERITY_CEILING
        return SeverityCalibrationDecision(
            finding,
            "downgraded",
            "advisory_category_ceiling",
            (
                f"the finding category ({finding.category.value}) is advisory and no mandatory topic matched; "
                f"severity capped at {ADVISORY_SEVERITY_CEILING.value}"
            ),
            before,
            finding.severity,
        )
    return SeverityCalibrationDecision(
        finding,
        "retained",
        "advisory_below_ceiling",
        "the finding category is advisory and the model's severity is already at or below the ceiling",
        before,
        finding.severity,
    )


def calibrate_severity(
    finding: CriticFinding, *, rules_version: str = SEVERITY_RULES_VERSION
) -> CriticFinding:
    """Backward-compatible wrapper returning the calibrated finding."""
    return calibrate_severity_decision(finding, rules_version=rules_version).finding


#: Words too generic to identify a clause topic.
_CLAUSE_TOPIC_STOPWORDS = frozenset(
    {
        "clause", "clauses", "section", "sections", "contract", "agreement", "sow",
        "missing", "absent", "include", "includes", "including", "require", "required",
        "requires", "address", "addresses", "addressing", "provide", "provides",
        "statement", "work", "document", "does", "not", "the", "and", "for", "with",
        "that", "this", "which", "from", "into", "under", "上述", "must", "should",
    }
)


def clause_topic_terms(text: str, *, limit: int = 6) -> list[str]:
    """Extract the significant topic words from a finding description."""
    import re

    words = re.findall(r"[a-z][a-z\-]{3,}", (text or "").casefold())
    return [w for w in dict.fromkeys(words) if w not in _CLAUSE_TOPIC_STOPWORDS][:limit]


def verify_missing_clause_findings(
    document: SOWDocument, findings: list[CriticFinding]
) -> tuple[list[CriticFinding], list[str]]:
    """Check ``missing_clause`` findings against the document before trusting them.

    A judge model occasionally reports a clause as absent when it is present — observed
    live: a CRITICAL "does not include a clause addressing governing law and dispute
    resolution" against a contract whose Clause 25 is titled exactly that, and which
    blocked the run.

    This is a deterministic cross-check, not a second opinion: the document either
    contains a clause about the topic or it does not. Confirmed-absent findings pass
    through untouched.

    Contradicted findings are **removed** and their descriptions returned separately,
    not downgraded. Downgrading was the earlier behaviour and it was wrong: the finding
    still counted toward the finding total, and the judge's score — computed when it
    believed eleven mandatory clauses were absent — was left standing. A contract was
    failed at 0.00 on eleven defects that did not exist, and the repair loop was set to
    chase them. A claim proven false is not a low-severity defect; it is not a defect.
    """
    if not findings:
        return findings, []

    haystack = " ".join(
        f"{clause.heading} {clause.body}" for clause in document.clauses
    ).casefold()
    headings = " ".join(clause.heading for clause in document.clauses).casefold()

    contradicted: list[str] = []
    dropped: list[CriticFinding] = []
    for finding in findings:
        if finding.category is not FindingCategory.MISSING_CLAUSE:
            continue

        terms = clause_topic_terms(f"{finding.description} {finding.remediation}")
        if not terms:
            continue

        # A heading match is decisive; a body match needs a stronger signal.
        heading_hits = [term for term in terms if term in headings]
        body_hits = [term for term in terms if term in haystack]
        confirmed_present = bool(heading_hits) or len(body_hits) >= max(2, len(terms) - 1)
        if not confirmed_present:
            continue

        contradicted.append(
            f"{finding.location}: judge reported '{terms[0]}' missing, but the document "
            f"covers it (matched: {', '.join(heading_hits or body_hits[:3])})"
        )
        dropped.append(finding)

    surviving = [f for f in findings if f not in dropped]
    return surviving, contradicted


#: Weight of a surviving blocking finding, and of an advisory one, in the recomputed
#: score. Chosen so a single blocking defect fails the 0.72 bar on its own while
#: advisory noise cannot fail a contract by accumulation alone.
BLOCKING_WEIGHT = 0.30
ADVISORY_WEIGHT = 0.05
MAX_ADVISORY_PENALTY = 0.20


#: Every artefact this bundle can produce.
#:
#: Declared once so the UI's selection list and the exporter cannot disagree about what
#: exists. A kind the UI offers but this table omits would silently produce nothing.
ARTIFACT_KINDS: dict[str, str] = {
    "sow_markdown": "Statement of Work (Markdown)",
    "sow_pdf": "Statement of Work (PDF)",
    "backlog_markdown": "Delivery backlog (Markdown)",
    "jira_csv": "Jira-importable backlog (CSV)",
    "backlog_json": "Backlog (JSON)",
    "audit_markdown": "Quality audit (Markdown)",
    "report_json": "Run report (JSON)",
    "playbook_json": "Negotiation playbook (JSON)",
    "playbook_markdown": "Negotiation playbook (Markdown)",
}


#: Headings whose clauses carry no compliance obligation of their own, so citing evidence
#: for them proves nothing. Matched as substrings of a normalised heading rather than by
#: equality: the first version compared against exact strings, and a real draft titled its
#: clauses "Definitions and Interpretation" and "Milestones and Delivery Schedule" — none of
#: which matched, so four framing clauses landed in the denominator and the reported
#: grounding was pessimistic by twenty points.
_NON_SUBSTANTIVE_MARKERS = (
    "definition",
    "interpretation",
    "scope of services",
    "scope of work",
    "deliverable",
    "milestone",
    "delivery schedule",
    "acceptance process",
    "change control",
    "payment schedule",
    "assumption",
    "governing law",
    "compliance note",
)


class Grounding(BaseModel):
    """How much of a contract is traceable to retrieved evidence, counted exactly."""

    model_config = ConfigDict(extra="forbid")

    ratio: float = Field(ge=0.0, le=1.0)
    considered: list[str] = Field(default_factory=list)
    grounded: list[str] = Field(default_factory=list)
    ungrounded: list[str] = Field(default_factory=list)
    unsupported: list[str] = Field(default_factory=list)

    @property
    def has_evidence(self) -> bool:
        return bool(self.considered)


def compute_grounding(sow: SOWDocument) -> Grounding:
    """Count the grounded clauses instead of asking a model to estimate them.

    ``grounding_ratio`` decides the verdict through the score cap, and it was a language
    model's estimate of a quantity that is exactly countable: the document records which
    evidence ids each clause cites, and which ids were retrieved, so the share whose
    citations all resolve is arithmetic.

    Two failures follow from estimating it. The estimate is noisy, so identical contracts
    score differently between runs. And it is used as a hard cap, so a number nobody can
    reproduce can fail a contract on its own — which is what happened: a live audit
    reported ``grounding 0.333, passed False`` beside a single medium finding, and the
    same document counted exactly came out lower still.

    A citation that names an id nobody retrieved is worse than no citation, because it
    reads as substantiation. Those are returned separately in ``unsupported``.
    """
    known = {str(i) for i in (sow.retrieved_evidence_ids or [])}
    considered, grounded, ungrounded, unsupported = [], [], [], []

    for clause in sow.clauses:
        heading = clause.heading.strip().casefold()
        if any(marker in heading for marker in _NON_SUBSTANTIVE_MARKERS):
            continue
        considered.append(clause.number)
        citations = [str(c) for c in (clause.citations or [])]
        missing = [c for c in citations if c not in known]
        unsupported.extend(missing)

        if citations and not missing:
            grounded.append(clause.number)
        else:
            ungrounded.append(clause.number)

    ratio = (len(grounded) / len(considered)) if considered else 1.0
    return Grounding(
        ratio=round(ratio, 4),
        considered=considered,
        grounded=grounded,
        ungrounded=ungrounded,
        unsupported=sorted(set(unsupported)),
    )


def score_from_findings(report: CritiqueReport) -> float:
    """Recompute the quality score from the findings that survived verification.

    Needed because the judge's score is a holistic judgement that *includes* the
    findings later refuted. When eleven claimed-missing clauses are proven present, a
    score of 0.00 is not a harsh assessment of the contract — it is an assessment of a
    document that does not exist. Leaving it standing failed contracts on defects that
    were not there, and sent the repair loop after them.

    The formula is deliberately simple and explainable, because a score nobody can
    reconstruct is a score nobody can argue with:

        score = 1 - 0.30 x blocking - min(0.20, 0.05 x advisory)

    Grounding then *caps* the result: a contract whose claims are not traceable to
    retrieved evidence cannot be rated highly however few findings it attracted. That
    cap is what keeps a clean findings list from hiding weak substantiation.
    """
    blocking = sum(1 for finding in report.findings if finding.is_blocking)
    advisory = len(report.findings) - blocking

    score = 1.0 - BLOCKING_WEIGHT * blocking - min(
        MAX_ADVISORY_PENALTY, ADVISORY_WEIGHT * advisory
    )
    score = max(0.0, min(1.0, score))

    grounding = report.grounding_ratio if report.grounding_ratio is not None else 1.0
    # Floor the cap at 0.40: poor grounding is a serious defect, but it should not by
    # itself reduce an otherwise sound contract to zero and force a rewrite.
    return round(min(score, max(0.40, grounding)), 4)


# --------------------------------------------------------------------------------------
# Structured targeted repair (AI-REPAIR-01 #326)
# --------------------------------------------------------------------------------------


class RepairEditPayload(BaseModel):
    """One structured, targeted correction proposed by the model (validated by deterministic code)."""

    finding_id: str = Field(description="Identifier of the finding this edit addresses.")
    target_clause_id: str = Field(description="Number of the clause to change.")
    original_text: str = Field(description="Exact text in the target clause that must change.")
    required_correction: str = Field(description="What the correction must achieve.")
    proposed_replacement: str = Field(description="Text that replaces original_text in the target clause.")
    supporting_evidence: str = Field(description="Brief passage or requirement that justifies the change.")


class RepairProposal(BaseModel):
    """The Legal agent's structured answer in repair mode."""

    edits: list[RepairEditPayload] = Field(default_factory=list)
    structural_rework_required: bool = Field(
        default=False, description="True only when the defect cannot be fixed by targeted clause edits."
    )
    structural_rework_reason: str = Field(default="", description="Why a full regeneration is necessary.")


class CitationEditPayload(BaseModel):
    """Structured citation correction proposed by the model (validated against the actual retrieval)."""

    finding_id: str = Field(description="Identifier of the finding about missing or wrong citations.")
    target_clause_id: str = Field(description="Number of the clause whose citations are corrected.")
    claim_text: str = Field(description="The clause statement that needs supporting evidence.")
    source_ids: list[str] = Field(description="Evidence ids from the evidence block that support the claim.")
    support_text: str = Field(description="Quoted passage from those sources that supports the claim.")
    required_correction: str = Field(default="add supporting citations")


class CitationProposal(BaseModel):
    """The Legal agent's structured answer to a citation-repair request."""

    edits: list[CitationEditPayload] = Field(default_factory=list)
    unresolved_clause_ids: list[str] = Field(
        default_factory=list, description="Clauses the evidence does not support; leave them open for a human."
    )
