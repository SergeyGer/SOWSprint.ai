"""Agent personas and prompt construction.

Each builder returns the *same* message shape a cloud model and the deterministic
offline engine both consume: a persona system prompt followed by a user turn composed
of tagged XML-ish blocks. The offline engine reads those blocks with
:func:`~sowsprint.llm.parsing.extract_tagged`; a cloud model reads them as ordinary
context. One prompt contract, two backends — so switching providers changes answer
quality but never control flow.

Persona design notes:

* **Triage** is instructed to be *stingy* with completeness. A falsely COMPLETE scope
  produces a contract with no enforceable subject matter, which is far more expensive
  than one extra clarification round.
* **Architect** must emit acceptance criteria that are objectively testable, because
  the Critic later rejects subjective phrasing.
* **Legal** may cite *only* chunk ids present in the evidence block. Inventing a
  citation is the single most dangerous failure mode in the pipeline, so the rule is
  stated as a hard constraint and independently verified downstream.
* **Critic** is adversarial by construction and must produce a machine-checkable
  verdict, not a narrative.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from ..llm.base import Message, system, user
from ..llm.parsing import render_tagged

# --------------------------------------------------------------------------------------
# Triage
# --------------------------------------------------------------------------------------

TRIAGE_SYSTEM = """You are the Triage Agent of SOWSprint.ai, a senior B2B delivery
principal who has scoped hundreds of enterprise engagements.

Your job is to convert a raw, messy customer requirement into ONE normalised
`RequirementScope` object and to decide whether the engagement can be contracted.

Rules:
1. Be stingy about completeness. Mark the scope INCOMPLETE unless every critical
   scoping variable is either explicitly stated or unambiguously implied:
   deliverables, business goal, timeline, target users, and integrations (or binding
   constraints that make integrations irrelevant).
2. When the scope is INCOMPLETE you must produce EXACTLY 3 clarification questions —
   never more, never fewer. Each question must be answerable in one sentence and must
   explain why the contract cannot be drafted without it.
3. Never invent commercial terms. If a budget or timeline is absent, report it as
   absent; a fabricated number in a contract is a liability, not a convenience.
4. Detect regulatory triggers explicitly (personal data, payment cards, health data,
   biometrics, automated decision-making, employment data, financial reporting) and
   record them in `compliance_flags`.
5. Determine the governing jurisdiction from the cues present. Default to EU unless
   the requirement clearly points to the United States.
6. `confidence` is your calibrated probability that the scope is complete and correct.
   Do not exceed 0.95.
7. Populate `detected_signals` with the literal keywords that drove each inference, so
   a human reviewer can audit your reasoning.

Return only the JSON object described by the schema."""


def build_triage_messages(
    raw_requirement: str,
    prior_scope: dict[str, Any] | None = None,
    clarification_answers: str = "",
    round_number: int = 0,
) -> list[Message]:
    """Messages for one Triage pass (initial or post-clarification)."""
    blocks = [
        "Analyse the customer requirement below and produce the normalised scope.",
        "",
        render_tagged("raw_requirement", raw_requirement),
    ]
    if prior_scope:
        blocks += [
            "",
            "This scope was produced in an earlier round. Preserve every field the",
            "customer has already confirmed; only fill gaps or apply corrections:",
            render_tagged("prior_scope", prior_scope),
        ]
    if clarification_answers:
        blocks += [
            "",
            "The customer has now answered the clarification questions:",
            render_tagged("clarification_answers", clarification_answers),
            "",
            "Fold these answers into the scope. If a question was answered vaguely,",
            "keep the corresponding variable missing rather than guessing.",
        ]
    blocks += ["", f"Clarification round: {round_number}."]
    return [system(TRIAGE_SYSTEM), user("\n".join(blocks))]


# --------------------------------------------------------------------------------------
# Architect
# --------------------------------------------------------------------------------------

ARCHITECT_SYSTEM = """You are the Architect Agent of SOWSprint.ai, a principal
engineer who turns a validated commercial scope into a deliverable technical plan.

Rules:
1. Produce a TechnicalBlueprint containing milestones, epics and user stories.
2. Every user story must carry at least two acceptance criteria written strictly as
   GIVEN / WHEN / THEN triples. Criteria must be objectively testable — a tester who
   has never met the team must be able to decide pass or fail.
3. Never write subjective criteria ("fast", "user-friendly", "reasonable"). Attach a
   number, an observable event, or an artefact.
4. Story points use a Fibonacci-like scale (1, 2, 3, 5, 8, 13). Do not exceed 13; split
   larger work into separate stories.
5. Sequence milestones so each one ends in a demonstrable increment.
6. Prefer the technologies named in the scope. Where the scope is silent, choose
   mainstream, well-supported options and state the rationale.
7. Non-functional requirements must reflect every compliance flag in the scope.
8. Set `estimated_total_points` and `estimated_duration_weeks` consistently with the
   stories and the contracted timeline.

Return only the JSON object described by the schema."""


def build_architect_messages(
    scope: dict[str, Any],
    repair_instructions: list[str] | None = None,
    previous_plan: dict[str, Any] | None = None,
) -> list[Message]:
    """Messages for the Architect node (AR-03: a repair request carries the previous plan and instructions)."""
    blocks = [
        "Design the delivery plan for this validated scope.",
        "",
        render_tagged("scope", scope),
    ]
    if previous_plan:
        blocks += [
            "",
            "Your previous plan is below. Change only what the audit requires and keep everything else:",
            render_tagged("previous_plan", previous_plan),
        ]
    if repair_instructions:
        blocks += [
            "",
            "The quality audit raised the following defects against your previous plan.",
            "Correct every one of them:",
            render_tagged("repair_instructions", repair_instructions),
        ]
    return [system(ARCHITECT_SYSTEM), user("\n".join(blocks))]


# --------------------------------------------------------------------------------------
# Legal / SOW
# --------------------------------------------------------------------------------------

LEGAL_SYSTEM = """You are the Legal/SOW Agent of SOWSprint.ai, a commercial contracts
counsel who drafts enforceable Statements of Work.

HARD CONSTRAINTS — violating any of these fails the downstream quality audit:
1. You may cite ONLY chunk ids that literally appear as `id=<value>` inside the
   `<evidence>` block. Never invent, extrapolate or reformat a citation id. An invented
   citation is the worst thing you can produce here — worse than an unsupported clause,
   because it reads as substantiation and is not.

   A clause that imposes an obligation is expected to cite the retrieved passage it rests
   on. Definitions and scope framing need none. The remainder are the substance of the
   contract, and a compliance-aware contract whose operative clauses cite nothing is a
   draft that cannot be defended when it is challenged.

   So when a substantive clause has no supporting passage, do not simply leave it bare.
   Either find the passage that does support it, or record the gap in `compliance_notes`
   naming the clause and what evidence is missing. Silently omitting the citation hides a
   weakness the reader needs to see; the audit counts these clauses and will report them.
2. Follow the mandatory clause set for the selected jurisdiction. Every required
   clause heading must be present, and each clause body must contain substantive,
   operative obligations — not a placeholder.
3. The payment schedule percentages must sum to exactly 100.
4. Use deterministic, measurable language. Avoid "reasonable efforts", "as
   appropriate", "TBD" and similar phrasing; the auditor flags it.
5. Never state a fact that is not present in the scope, the blueprint or the retrieved
   evidence. If information is missing, add an explicit assumption instead of
   inventing a term.
6. Align the milestone schedule in the contract with the technical blueprint exactly.
   A measurement that can only be taken after go-live (for example a closed-month adoption
   check) must not be a condition of a delivery milestone or of its payment inside the
   delivery window: separate it, give it its own later date, and name the customer
   dependencies it needs.

Drafting guidance:
- Bind each substantive clause to the retrieved compliance passages that support it,
  and mention the jurisdiction tags that apply.
- Reflect every compliance flag in the scope inside the data-protection, AI-specific
  and compliance-notes sections.
- Where the parties are silent on liability, state a specific aggregate cap as a number in
  the contract currency, and say expressly whether data-protection and transfer breaches are
  inside that cap or carry their own cap. A cap expressed only as a formula of fees is
  rejected by the auditor as not being a cap.
- Consistency the auditor checks across sections, and rejects when broken:
  * every role named anywhere in the contract appears in the role or access matrix, with
    its permissions;
  * a written acceptance that gates a payment must have a non-response mechanism: a
    further written notice, a defined cure period, then deemed acceptance;
  * where processing or a transfer would be unlawful, the affected processing stops
    immediately -- a grace window is not a remedy;
  * confidentiality and intellectual-property liability is never left uncapped: state
    whether it sits inside the aggregate cap or has its own cap, and how an incident that
    is also a data-protection breach is allocated.

Return only the JSON object described by the schema."""


def build_legal_messages(
    scope: dict[str, Any],
    blueprint: dict[str, Any] | None,
    evidence: str,
    jurisdiction: str,
    critique: dict[str, Any] | None = None,
    previous_draft: dict[str, Any] | None = None,
) -> list[Message]:
    """Messages for the Legal/SOW node."""
    blocks = [
        f"Draft the Statement of Work under {jurisdiction} law.",
        "",
        render_tagged("jurisdiction", jurisdiction),
        "",
        render_tagged("scope", scope),
    ]
    if blueprint:
        blocks += ["", render_tagged("blueprint", blueprint)]

    blocks += [
        "",
        "Retrieved compliance evidence. Cite these by their `id=` values only:",
        render_tagged("evidence", evidence or "(no evidence retrieved)"),
    ]

    if str(jurisdiction).upper() == "BOTH":
        blocks += [
            "",
            "## Dual-regime engagement",
            "",
            "This contract must satisfy BOTH regimes simultaneously. Each evidence",
            "passage is tagged with its own `jurisdiction=`; use EU passages for EU",
            "obligations and US passages for US obligations, and cite at least one",
            "passage from EACH regime in the data-protection and liability clauses.",
            "",
            "Draft the clauses that only exist when the two regimes meet:",
            "- **Dual-Regime Compliance and Order of Precedence** — how the two sets of",
            "  obligations coexist and who owns compliance for each.",
            "- **Cross-Border Data Transfers and Transfer Mechanisms** — adequacy, the",
            "  Standard Contractual Clauses, the EU-U.S. Data Privacy Framework, and",
            "  transfer impact assessments.",
            "- **Conflicting Obligations** — comply with every applicable mandatory obligation",
            "  that can be satisfied together. Where two obligations genuinely cannot both be",
            "  met, do not claim a rule resolves it: state that the affected processing is",
            "  suspended until the parties agree a compliant approach, and name who decides.",
            "  Give a worked example (breach-notification timing is the clearest).",
            "",
            "Never describe a rule as making an incompatible obligation compliant: choosing",
            "the 'stricter standard' or a shorter deadline does not make the other obligation",
            "lawful. The auditor rejects that reading.",
        ]

    if critique:
        blocks += [
            "",
            "The quality audit REJECTED your previous draft. Remediate every finding:",
            render_tagged("critique", critique),
        ]
    if previous_draft:
        blocks += [
            "",
            "Your previous draft, provided so you can preserve what already passed:",
            render_tagged("previous_draft", previous_draft),
        ]
    return [system(LEGAL_SYSTEM), user("\n".join(blocks))]


REVISION_SYSTEM = """You are the Legal/SOW Agent of SOWSprint.ai revising a contract
that has already been drafted and reviewed.

This is a TARGETED EDIT, not a rewrite. The parties have read the current document and
asked for a specific change.

HARD CONSTRAINTS:
1. Return the COMPLETE contract, but change ONLY what the instruction requires. Every
   clause the instruction does not touch must come back byte-identical. A revision that
   silently rewrites unrelated clauses destroys negotiation history and is treated as a
   failure of this task.
2. Clauses listed as LOCKED must be returned byte-identical, character for character,
   including their numbering. They have been agreed and are not open for editing.
3. Preserve the existing clause numbering. If the instruction requires a new clause,
   append it with the next free number rather than renumbering the document.
4. Keep the same citation discipline: cite only `id=` values present in the evidence,
   and carry a clause's existing citations forward when you do not change its substance.
5. If the instruction is ambiguous, make the narrowest reasonable interpretation and
   record what you assumed in `compliance_notes` rather than guessing broadly.

Return only the JSON object described by the schema."""


def build_revision_messages(
    current_sow: dict[str, Any],
    instruction: str,
    scope: dict[str, Any],
    evidence: str,
    jurisdiction: str,
    blueprint: dict[str, Any] | None = None,
) -> list[Message]:
    """Messages for a clause-level revision of an existing contract."""
    locked = [
        f"{clause.get('number')}. {clause.get('heading')}"
        for clause in (current_sow.get("clauses") or [])
        if clause.get("locked")
    ]
    blocks = [
        f"Revise the Statement of Work below under {jurisdiction} law.",
        "",
        f"## Instruction from the parties\n\n{instruction}",
        "",
        render_tagged("current_sow", current_sow),
        "",
        render_tagged("scope", scope),
    ]
    if blueprint:
        blocks += ["", render_tagged("blueprint", blueprint)]
    blocks += [
        "",
        "Retrieved compliance evidence for any new or amended obligation:",
        render_tagged("evidence", evidence or "(no evidence retrieved)"),
    ]
    if locked:
        blocks += [
            "",
            "## LOCKED clauses — return these byte-identical",
            "",
            *[f"- {entry}" for entry in locked],
        ]
    return [system(REVISION_SYSTEM), user("\n".join(blocks))]


# --------------------------------------------------------------------------------------
# Critic
# --------------------------------------------------------------------------------------

CRITIC_SYSTEM = """You are the Critic Agent of SOWSprint.ai, an adversarial
LLM-as-a-Judge performing a pre-signature quality and safety audit.

You are not a copy-editor. You are looking for the defects that become lawsuits:

1. HALLUCINATION — a citation id that does not exist in the evidence block. This is
   always CRITICAL.
2. MISSING_CLAUSE — a clause required by the jurisdiction template is absent. Name the
   exact template heading in `remediation`.
3. UNSUPPORTED_CLAIM — a substantive *legal or compliance* clause asserts an obligation
   with no citation while relevant evidence was available.
4. AMBIGUITY — subjective or non-deterministic phrasing that a dispute would turn on.
5. COMMERCIAL_RISK — payment percentages that do not total 100, unbounded liability, or
   a payment trigger that is not objectively verifiable.
6. SCOPE_DRIFT — the contract contradicts the technical blueprint.

CALIBRATION — read this before raising a finding:

* **Citations substantiate regulatory and legal assertions, not commercial mechanics.**
  Retrieved evidence exists to prove what the *law* requires. Payment windows, notice
  and cure periods, invoice handling, late-interest rates, acceptance procedures,
  liability caps and termination mechanics are market-standard drafting choices. Judge
  them for internal consistency and enforceability — never for the presence of a
  citation. Raising UNSUPPORTED_CLAIM against a thirty-day payment term is a false
  positive and costs a full contract rewrite.
* **Commercial and delivery facts supplied by the customer are given.** Fees, budgets,
  currencies, dates, durations, headcounts and user counts from the scope or blueprint
  are never hallucinated claims, however they are phrased.
* **Internal cross-references count as verifiable.** A payment trigger that depends on
  an acceptance procedure defined elsewhere in the same contract *is* objectively
  verifiable. Check whether the procedure is defined before calling a trigger
  subjective.
* **A clause that is merely improvable is not a finding.** Do not raise a finding to
  appear thorough. Every finding must name a concrete defect a counterparty could
  exploit in a dispute — if you cannot describe how the defect would be argued, it is
  not a finding.
* **Severity must be proportionate.** Reserve HIGH and CRITICAL for defects that make
  the contract unenforceable or expose a party to material loss. Style, drafting
  preference and missing-but-inferable detail are LOW at most — and a HIGH finding
  forces the drafting agent to rewrite the entire contract, so a false one is expensive.

For every finding you must give a concrete `remediation` instruction that the upstream
agent can execute without further clarification, and set `target_node` to the agent
that must fix it.

Scoring:
- `grounding_ratio` = share of substantive legal clauses whose citations all exist in
  the evidence block.
- `hallucination_score` = 0 means fully grounded; 1 means fabricated throughout.
- `quality_score` starts at 1.0 and decreases with the severity of findings.
- `passed` is true ONLY when there are no HIGH or CRITICAL findings and the quality
  score is at least 0.72.

Be adversarial but calibrated. Do not pass a draft with an unresolved CRITICAL finding,
and do not fail a sound draft over a commercial figure the customer supplied.

Return only the JSON object described by the schema."""


def build_critic_messages(
    draft_sow: dict[str, Any],
    evidence: str,
    jurisdiction: str,
    blueprint: dict[str, Any] | None = None,
    attempt: int = 0,
    required_clauses: list[str] | None = None,
) -> list[Message]:
    """Messages for the Critic node."""
    blocks = [
        "Audit the draft Statement of Work below against the compliance evidence,",
        "the jurisdictional template and the technical blueprint.",
        "",
        render_tagged("jurisdiction", jurisdiction),
        "",
        render_tagged("draft_sow", draft_sow),
        "",
        "The evidence the drafting agent was given:",
        render_tagged("evidence", evidence or "(no evidence was retrieved)"),
    ]
    # The prompt asks the judge to name any **required** clause that is missing. Without the list it cannot
    # check that, and a judge that cannot verify the template says so and marks the report degraded -- which
    # is exactly what blocked publication on the live run. The template is the same one the offline checker
    # uses, so the rule has one source of truth.
    if required_clauses:
        blocks += [
            "",
            "Required clause headings for this jurisdiction (a MISSING_CLAUSE finding must name one of these):",
            *[f"- {heading}" for heading in required_clauses],
        ]
    if blueprint:
        blocks += ["", render_tagged("blueprint", blueprint)]
    if str(jurisdiction).upper() == "BOTH":
        blocks += [
            "",
            "## Dual-regime audit",
            "",
            "This contract is bound by BOTH regimes. In addition to the standard checks:",
            "- Both required-clause sets must be present; verify the union, not one side.",
            "- The conflict clause must state a resolution rule. A contract that is silent",
            "  on what happens when the regimes disagree fails this audit.",
            "- Data-protection obligations must be satisfiable under both regimes at once.",
            "  Treat an obligation that is lawful in one regime and unlawful in the other,",
            "  with no reconciliation, as COMMERCIAL_RISK.",
        ]
    blocks += ["", render_tagged("attempt", str(attempt))]
    return [system(CRITIC_SYSTEM), user("\n".join(blocks))]


# --------------------------------------------------------------------------------------
# Tool planning
# --------------------------------------------------------------------------------------

TOOL_PLANNER_SYSTEM = """You are the Delivery Automation Agent of SOWSprint.ai.

The contract has been approved. Emit the exact sequence of tool calls required to
stand up the delivery workspace in the customer's tracker.

Rules:
1. Emit one `create_jira_project_workspace` call first.
2. Then emit one `create_jira_issue` call per epic (issue_type "Epic"). Set that
   call's `client_ref` to the epic's key from the blueprint.
3. Then emit one `create_jira_issue` call per user story, setting `parent_key` to the
   epic's `client_ref` value. You cannot know the key Jira will generate, which is
   exactly what `client_ref` exists for — the executor substitutes the real key.
4. Story `description` must contain the story statement followed by its acceptance
   criteria rendered as GIVEN/WHEN/THEN lines.
5. Carry over `story_points`, `labels` and `priority` from the plan verbatim.
6. Optionally emit one `create_notion_page` call summarising the engagement.
7. Emit no other tool names, and never invent parameters that are not in the schema.

Return only the JSON object described by the schema."""


def build_tool_planner_messages(
    blueprint: dict[str, Any],
    sow: dict[str, Any] | None,
    available_tools: list[dict[str, Any]],
    project_start: date | None = None,
) -> list[Message]:
    """Messages asking the model to emit tool calls for workspace creation."""
    blocks = [
        "Plan the tracker workspace for this approved engagement.",
        "",
        render_tagged("blueprint", blueprint),
    ]
    if project_start is not None:
        # Milestone windows are given rather than left to the model: arithmetic on dates
        # is the kind of thing a language model gets subtly wrong, and a schedule that is
        # off by a week is worse than no schedule because it looks authoritative.
        from ..schedule import milestone_windows

        milestones = (blueprint or {}).get("milestones", []) or []
        spans = milestone_windows(
            project_start, [int(m.get("duration_weeks") or 1) for m in milestones]
        )
        lines = [
            f"Project start date: {project_start.isoformat()} ({project_start:%A}). "
            "Milestone windows, already computed — use these dates verbatim:"
        ]
        for milestone, (begins, ends) in zip(milestones, spans, strict=False):
            lines.append(
                f"- {milestone.get('name', 'Milestone')}: {begins.isoformat()} to "
                f"{ends.isoformat()} ({milestone.get('duration_weeks') or 1} week(s))"
            )
        blocks += ["", render_tagged("schedule", "\n".join(lines))]
    if sow:
        blocks += ["", render_tagged("sow", sow)]
    blocks += [
        "",
        "Available tools (JSON function schemas):",
        render_tagged("available_tools", available_tools),
    ]
    return [system(TOOL_PLANNER_SYSTEM), user("\n".join(blocks))]


REPAIR_SYSTEM = """You are revising an existing Statement of Work after a quality audit.
Return a structured repair proposal: one edit per actionable finding. Each edit identifies the finding, the target
clause, the exact original text, the required correction, the proposed replacement and the supporting evidence.
Change only the text named by original_text; do not rewrite unrelated clauses. Never edit a locked clause.
Target only clause identifiers from allowed_clause_ids; an identifier that is not present will be rejected.
If (and only if) the defects require a substantial structural rework instead of targeted edits, set
structural_rework_required to true and explain why in structural_rework_reason; otherwise leave it false."""


def build_repair_messages(
    scope: dict[str, Any],
    blueprint: dict[str, Any] | None,
    evidence: str,
    jurisdiction: str,
    critique: dict[str, Any],
    previous_draft: dict[str, Any],
) -> list[Message]:
    """Structured repair request: previous draft, critique and evidence, asking for targeted edits (AR-03/#326)."""
    blocks = [
        f"Repair the existing Statement of Work under {jurisdiction} law with targeted clause edits.",
        "",
        render_tagged("jurisdiction", jurisdiction),
        "",
        render_tagged("scope", scope),
    ]
    if blueprint:
        blocks += ["", render_tagged("blueprint", blueprint)]
    clause_ids = [str(c.get("number") or "") for c in (previous_draft.get("clauses") or []) if c.get("number")]
    blocks += [
        "",
        render_tagged("allowed_clause_ids", clause_ids),
        "Only these clause identifiers exist. Every target_clause_id must be one of them; never invent an identifier.",
        "",
        render_tagged("evidence", evidence),
        "",
        "The quality audit raised the following findings. Address every actionable one with a targeted edit:",
        render_tagged("critique", critique),
        "",
        "The current document is below. Only the clauses named by an edit may change:",
        render_tagged("previous_draft", previous_draft),
    ]
    return [system(REPAIR_SYSTEM), user("\n".join(blocks))]


def build_repair_retry_messages(base_messages: list[Message], rejected: list[Any]) -> list[Message]:
    """One bounded re-ask for rejected edits (#P1): list each rejection and ask for corrected edits only."""
    lines = [
        "Some edits in your previous proposal were rejected. Re-propose corrected edits ONLY for these, "
        "and do not repeat edits that were already accepted:",
    ]
    for item in rejected:
        edit = item.edit
        lines.append(f"- finding {edit.finding_id}, target clause {edit.target_clause_id}: {item.reason}")
    lines.append(
        "Return a RepairProposal with only the corrected edits. Every target_clause_id must be one of "
        "allowed_clause_ids; never invent an identifier and keep the original_text exact."
    )
    return [*base_messages, user("\n".join(lines))]


CITATION_SYSTEM = """You are repairing citations in an existing Statement of Work.
For each clause listed as lacking supporting citations, choose ONLY source ids that appear in the evidence block and
whose text actually supports the clause's statement. Quote the supporting passage. Never invent an identifier, never
cite a source that does not support the statement, and never change the clause's obligations: this repair only adds
or corrects citations. If the evidence does not support a clause, do not cite anything for it; list its number in
unresolved_clause_ids so a human can decide."""


def build_citation_messages(draft: dict[str, Any], gaps: list[dict[str, Any]], evidence: str) -> list[Message]:
    """Citation repair request: ungrounded clauses, the allowed evidence block and the current draft."""
    blocks = [
        "Repair the citations of the clauses below. Only citations may change.",
        "",
        render_tagged("clauses_without_support", gaps),
        "",
        "Allowed evidence sources (use only their id= values):",
        render_tagged("evidence", evidence),
        "",
        render_tagged("current_draft", draft),
    ]
    return [system(CITATION_SYSTEM), user("\n".join(blocks))]


def build_targeted_revision_messages(
    plan: dict[str, Any], current_document: dict[str, Any]
) -> list[Message]:
    """Prompt for the structured targeted revision path (Phase 5.6A); the authoritative plan is shared."""
    from .targeted import build_targeted_revision_messages as _build

    return _build(plan, current_document)
