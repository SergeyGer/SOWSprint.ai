"""Workspace review & approval — the Scenario B review contour (Phase 5.17E).

The page reads the Scenario B run/revision, clarification and audit-trail stores through the
env-configured :mod:`sowsprint.workspace` service, never the Scenario A working stores.  It records
reviewer decisions under the authenticated identity, bound to the exact ``(run_id, snapshot_digest)``
of the shown revision.  Approval and provisioning are separate human actions: approving never writes to
an external system, and provisioning needs its own explicit confirmation by a Provisioning Authorizer.

Phase 5.17E adds separate primary/diagnostic audit views, a consolidated findings table, a mandatory-
check dashboard, the Jira/Notion dry-run plan bound to the frozen revision digest, the contract Word
download, full clarification question/answer history with decision mapping, and quick Revision 6→7
and Revision 1→7 diff presets.  The real Scenario B document is never approved here; the real review
contour is a read-only isolated copy and the demo states are clearly labelled ``SYNTHETIC TEST STATE``.
"""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile

import streamlit as st
import streamlit.components.v1 as components

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "demo"))

from navigation import render_sidebar  # noqa: E402
from workspace_auth import (  # noqa: E402
    current_identity,
    current_session_token,
    render_sign_in,
)

from sowsprint.export.sow_markdown import render_sow_markdown  # noqa: E402
from sowsprint.export.sow_pdf import render_sow_pdf  # noqa: E402
from sowsprint.models import SOWDocument  # noqa: E402
from sowsprint.review.report import docx_bytes, pdf_bytes  # noqa: E402
from sowsprint.workspace.attempts import (  # noqa: E402
    NOT_ASSESSED_TEXT,
    build_attempt_outcomes,
    load_attempt_finalization,
)
from sowsprint.workspace.audit_binding import describe_audit_result  # noqa: E402
from sowsprint.workspace.clarification_context import (  # noqa: E402
    location_context,
    payment_topics,
    related_questions,
)
from sowsprint.workspace.config import get_workspace_config  # noqa: E402
from sowsprint.workspace.decisions import (  # noqa: E402
    ApprovalBlockedError,
    StaleDigestError,
    UnauthenticatedDecisionError,
    WorkspaceDecisionError,
)
from sowsprint.workspace.export import (  # noqa: E402
    contract_docx_bytes,
    review_export_content,
    revision_diff_markdown,
)
from sowsprint.workspace.insights import (  # noqa: E402
    AuditBundle,
    AuditView,
    DocumentConsistency,
    PlanBinding,
    build_checks_dashboard,
    build_document_consistency,
    clarification_decision_mapping,
    consolidate_findings,
    load_audit_bundle,
    load_plan_binding,
)
from sowsprint.workspace.publication import (  # noqa: E402
    evaluate_workspace_publication,
)
from sowsprint.workspace.revisions import describe_mapping  # noqa: E402
from sowsprint.workspace.roles import (  # noqa: E402
    WorkspacePermission,
    WorkspacePermissionError,
    describe_account_roles,
    has_permission,
    parse_workspace_roles,
)
from sowsprint.workspace.service import (  # noqa: E402
    PROVISIONING_DESTINATIONS,
    WorkspaceCase,
    WorkspaceService,
)
from sowsprint.workspace.store import WorkspaceStoreError  # noqa: E402

PAGE_TITLE = "Scenario B — review & approval"
SIGNED_IN_NOTE = (
    "Review decisions are recorded under the signed-in identity. A deployment without authentication "
    "has no reviewer and cannot approve or reject."
)

# A narrow-window pass so the controls and the decision remain usable at 390 px.  This is presentation
# only; every permission and gate decision is made on the server.
_MOBILE_CSS = """
<style>
@media (max-width: 640px) {
  .block-container { padding-left: 0.75rem; padding-right: 0.75rem; padding-top: 1.5rem; }
  [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; }
  [data-testid="stHorizontalBlock"] > div { min-width: 100% !important; width: 100% !important; }
  [data-testid="stMetricValue"] { font-size: 1.35rem; }
  h1 { font-size: 1.65rem !important; }
  h2 { font-size: 1.25rem !important; }
  h3 { font-size: 1.05rem !important; }
  .stMarkdown, .stCaption, p, li { overflow-wrap: anywhere; word-break: break-word; }
  code { white-space: pre-wrap !important; word-break: break-all; }
  .stTabs [data-baseweb="tab-list"] { overflow-x: auto; }
  table { display: block; overflow-x: auto; }
}
</style>
"""


def _decision_error(exc: Exception) -> None:
    if isinstance(
        exc,
        (
            WorkspacePermissionError,
            ApprovalBlockedError,
            StaleDigestError,
            UnauthenticatedDecisionError,
            WorkspaceDecisionError,
        ),
    ):
        st.error(str(exc))
    else:
        st.error(f"The action failed ({type(exc).__name__}). No decision was recorded.")


def _plural(count: int, singular: str, plural: str | None = None) -> str:
    return f"{count} {singular if count == 1 else (plural or singular + 's')}"


def _approval_label(case: WorkspaceCase) -> str:
    """Revision-level approval state shown next to each separate audit result."""
    if case.decision is not None:
        return "APPROVED" if case.decision.is_approval else "CHANGES REQUESTED"
    return "READY" if case.approvable else "BLOCKED"


def _case_headline(case: WorkspaceCase, unique_findings: int) -> str:
    """Concise business headline: document status, unique findings and decision state.

    Phase 5.17F: the first-screen finding counter is the unique consolidated count (primary +
    diagnostic audits deduplicated), never the primary-audit count alone.
    """
    if case.decision is not None:
        state = "Approved." if case.decision.is_approval else "Changes requested."
    elif case.approvable:
        state = "Ready for approval."
    else:
        state = "Approval blocked."
    details: list[str] = []
    if not case.clarifications_error and case.open_clarifications:
        details.append(_plural(len(case.open_clarifications), "open question"))
    if unique_findings:
        details.append(f"{_plural(unique_findings, 'unique finding')}")
    suffix = (" " + " and ".join(details) + ".") if details else ""
    return f"{case.revision_label}. {case.business_status}. {state}{suffix}"


def _status_card(case: WorkspaceCase) -> None:
    with st.container(border=True):
        st.markdown(f"## {case.business_status}")
        st.markdown(f"**Status reason:** {case.status_reason}")
        st.markdown(f"**Provisioning:** {case.provisioning_status}")
        with st.expander("Technical details — revision index, digest and run id", expanded=False):
            st.caption(
                f"{case.revision_label} · snapshot digest `{case.snapshot_digest}` · "
                f"run `{case.run_id}`"
            )
        if case.synthetic:
            st.caption(
                "SYNTHETIC TEST STATE — this revision is a test fixture, not a real approval, "
                "publication or legal opinion."
            )
        else:
            st.caption(
                "Real Scenario B review contour — isolated read-only copy. No real human approval, "
                "publication or provisioning is recorded for the Scenario B document."
            )


def _next_step_panel(case: WorkspaceCase, unique_findings: int) -> None:
    """The first screen's clear next available action (Phase 5.15C/5.17F UX)."""
    open_count = 0 if case.clarifications_error else len(case.open_clarifications)
    st.markdown("### Next step")
    if open_count:
        st.write(
            f"{_plural(open_count, 'open question')} for {case.revision_label} need an answer "
            "before this revision can be approved."
        )
        if st.button(
            f"Answer {open_count} question{'s' if open_count != 1 else ''}",
            type="primary",
            key="workspace_answer_questions",
        ):
            st.switch_page("pages/7_Clarifications.py", query_params={"run": case.run_id})
        st.caption(
            "Opens the Clarifications page filtered to this case only, with the clause each "
            "question relates to."
        )
        return
    if case.decision is not None:
        decision_label = "approved" if case.decision.is_approval else "changes requested"
        st.write(
            f"{case.revision_label} is already {decision_label} by {case.decision.actor_id}. "
            "No further decision is available for this exact revision."
        )
        if st.button("Open clarification history", key="workspace_open_clarifications"):
            st.switch_page("pages/7_Clarifications.py", query_params={"run": case.run_id})
        return
    if case.approvable:
        st.write(
            f"{case.revision_label} is ready for a human decision. Use Approve this revision or "
            "Request changes in the Human decision section below."
        )
        st.caption(
            "This is the next available action. Approval never provisions Jira, Notion or any "
            "other external system."
        )
        if st.button("Open clarification history", key="workspace_open_clarifications"):
            st.switch_page("pages/7_Clarifications.py", query_params={"run": case.run_id})
        return
    # Blocked: state the next available action rather than only "review below".
    if unique_findings:
        next_action = (
            f"Review the {unique_findings} unique consolidated finding(s) and the gate reasons; "
            "approval becomes available only for a new explicitly accepted revision with no "
            "remaining blockers."
        )
    else:
        next_action = (
            "Review the approval gate reasons; approval becomes available only when every gate "
            "passes for an explicitly accepted revision."
        )
    st.write(next_action)
    if unique_findings:
        _jump_to_findings_button(unique_findings, key_suffix="next-step")
    st.caption(
        "Approval is unavailable until every gate check passes. Expand the Approval gate checks "
        "section for the detailed checks and their results."
    )
    if st.button("Open clarification history", key="workspace_open_clarifications"):
        st.switch_page("pages/7_Clarifications.py", query_params={"run": case.run_id})


def _jump_to_findings_button(
    unique_findings: int | None = None, *, key_suffix: str = "default"
) -> None:
    """Direct control that jumps to the consolidated findings on the first screen."""
    label = (
        f"Open consolidated findings — {unique_findings} unique"
        if unique_findings
        else "Open consolidated findings"
    )
    if st.button(
        label, key=f"workspace_open_consolidated_findings_{key_suffix}"
    ):
        st.session_state["workspace_show_consolidated"] = True
        st.rerun()


def _focus_consolidated_findings() -> None:
    """Bring the freshly rendered findings heading into view and move focus to it.

    Streamlit reruns reuse the browser scroll position, so a heading rendered near the top can
    still be off-screen.  This deterministic, idempotent script scrolls the rendered heading into
    the viewport and focuses it after every render of the open panel.  It contains no data and
    never touches any control other than the heading's own focus/scroll state.
    """
    # components.html runs in a same-origin iframe, which lets it reach the parent Streamlit
    # document.  This is only a scroll/focus convenience: every permission and gate decision is
    # still made server-side, and the script contains no user data.
    components.html(
        """
<script>
(function () {
  var attempts = 0;
  function reveal() {
    attempts += 1;
    var doc;
    try { doc = window.parent.document; } catch (e) { return attempts < 100; }
    var headings = Array.prototype.slice.call(doc.querySelectorAll("h1,h2,h3,h4,h5"));
    var target = headings.find(function (el) {
      return (el.textContent || "").trim().indexOf("Consolidated findings") === 0;
    });
    if (!target) { return attempts < 100; }
    target.setAttribute("tabindex", "-1");
    target.setAttribute("id", "consolidated-findings");
    var panel = doc.querySelector(".st-key-workspace_findings_top");
    var anchor = panel || target;
    try { anchor.scrollIntoView({ behavior: "auto", block: "start" }); } catch (e) {}
    // Streamlit scrolls an inner main container rather than the window.  Leave room for the fixed
    // header so the Close control above the heading stays visible too.
    try {
      var scroller = anchor.parentElement;
      while (scroller) {
        var style = window.parent.getComputedStyle(scroller);
        if (/(auto|scroll)/.test(style.overflowY) && scroller.scrollHeight > scroller.clientHeight) {
          scroller.scrollBy(0, -80);
          break;
        }
        scroller = scroller.parentElement;
      }
    } catch (e) {}
    try { target.focus({ preventScroll: true }); } catch (e) {}
    return false;
  }
  var timer = setInterval(function () {
    if (!reveal()) { clearInterval(timer); }
  }, 100);
})();
</script>
""",
        height=1,
        width=1,
    )


def _finding_sources_with_entries(finding, bundle: AuditBundle) -> str:
    entry_by_ordinal = {view.ordinal: view.entry_id for view in bundle.audits}
    labels = {1: "Primary", 2: "Diagnostic 1", 3: "Diagnostic 2"}
    return "; ".join(
        f"{labels.get(ordinal, f'Audit {ordinal}')} "
        f"({entry_by_ordinal.get(ordinal) or 'entry not recorded'})"
        for ordinal, count in finding.per_audit
        if count
    )


def _quality_transition(audit) -> str:
    raw = audit.raw_quality_score
    calibrated = audit.calibrated_quality_score
    if raw is None and calibrated is None:
        return "not recorded"
    if raw is not None and calibrated is not None and abs(raw - calibrated) > 1e-9:
        return f"raw {raw:g} → calibrated {calibrated:g}"
    value = calibrated if calibrated is not None else raw
    return f"{value:g}"


def _attempt_history_panel(
    case: WorkspaceCase,
    bundle: AuditBundle,
    *,
    compact: bool = False,
) -> None:
    """Show both audited attempts of Revision 9, from their own saved audit groups.

    Attempt 01 stopped on a Critic technical error.  Its zero placeholder is excluded from quality
    and correction statistics.  Attempt 02 completed three paid audits.  The panel never borrows an
    Attempt 01 audit entry for Attempt 02 (or vice versa); entry ids come from each attempt's
    explicit audit group.
    """
    outcomes = build_attempt_outcomes(case, bundle)
    if not outcomes:
        return
    st.markdown("### Audit attempt history — both attempts retained")
    st.caption(
        "Revision 9 was audited twice. Attempt 01 and Attempt 02 are shown separately; the "
        "current attempt is selected from its explicit audit group and exact entry ids. No "
        "Attempt 01 result is used to fill an Attempt 02 slot, and no historical result is lost."
    )
    for outcome in outcomes:
        current = " · **current attempt**" if outcome.current else " · historical attempt"
        with st.container(border=True):
            st.markdown(
                f"**{outcome.label}** · status **{outcome.status.upper()}** · quality "
                f"**{outcome.quality_display}** · audit execution "
                f"**{(outcome.audits[0].execution_status if outcome.audits else 'ERROR')}**"
                f"{current}"
            )
            st.caption(
                f"Authorization `{outcome.authorization_id}` · recorded {outcome.recorded_at_utc or 'not recorded'}"
            )
            if not outcome.quality_assessed:
                st.warning(outcome.quality_statement or NOT_ASSESSED_TEXT)
                if outcome.quality_statement_ru:
                    st.caption(outcome.quality_statement_ru)
                st.caption(
                    "Technical stop: the audit did not complete. The 0.0 quality placeholder is "
                    "excluded from quality comparisons and correction statistics; no document "
                    "quality verdict and no findings are inferred from this attempt."
                )
                st.caption(
                    "Audit entry "
                    + (", ".join(f"`{entry}`" for entry in outcome.audit_entry_ids) or "none")
                    + f" · cost USD {outcome.cost_usd:.2f} · no paid quality verdict."
                )
                st.caption(f"Reason: {outcome.reason or 'not recorded'}")
            else:
                st.markdown(f"**{outcome.quality_statement or 'Document quality assessed.'}**")
                if not compact:
                    for audit in outcome.audits:
                        acceptance = audit.candidate_acceptance_status
                        blocking = (
                            f"{audit.blocking_count} blocking"
                            if audit.blocking_count
                            else "0 blocking"
                        )
                        advisory = (
                            f"{audit.advisory_count} advisory"
                            if audit.advisory_count
                            else "0 advisory"
                        )
                        st.markdown(
                            f"- **{audit.label}** · entry `{audit.entry_id or 'not recorded'}` · "
                            f"execution **{audit.execution_status}** · document quality "
                            f"**{audit.quality_display}** · Candidate Acceptance **{acceptance}** · "
                            f"{audit.findings_count} finding(s) ({blocking}, {advisory}) · "
                            f"quality {_quality_transition(audit)} · grounding "
                            f"{audit.grounding_ratio if audit.grounding_ratio is not None else 'n/a'} · "
                            f"hallucination "
                            f"{audit.hallucination_score if audit.hallucination_score is not None else 'n/a'}"
                        )
                        st.caption(
                            f"Call: model {audit.model or 'not recorded'} / provider "
                            f"{audit.provider or 'not recorded'} · tokens prompt "
                            f"{audit.prompt_tokens:,}, completion {audit.completion_tokens:,}, cached "
                            f"{audit.cached_tokens:,} · cost USD {audit.cost_usd:.6f}"
                        )
                else:
                    for audit in outcome.audits:
                        st.markdown(
                            f"- **{audit.label}** (`{audit.entry_id or 'not recorded'}`): execution "
                            f"**{audit.execution_status}**, document quality "
                            f"**{audit.quality_display}**, Candidate Acceptance "
                            f"**{audit.candidate_acceptance_status}**, findings "
                            f"{audit.findings_count} ({audit.blocking_count} blocking, "
                            f"{audit.advisory_count} advisory)"
                        )
                st.markdown(
                    f"**Attempt result:** {len(outcome.audits)} audit(s) · audit execution "
                    f"{'PASS' if outcome.all_execution_pass else 'not all PASS'} · document "
                    f"quality {'FAIL' if outcome.all_quality_fail else 'not all FAIL'} · "
                    f"{outcome.occurrences} finding occurrence(s) across the attempt — "
                    "unique findings are counted once in the consolidated section."
                )
                st.caption(
                    f"Attempt totals: cost USD {outcome.cost_usd:.6f} · tokens prompt "
                    f"{outcome.prompt_tokens:,}, completion {outcome.completion_tokens:,}, cached "
                    f"{outcome.cached_tokens:,} · no retry, repair or regeneration was made."
                )
                st.caption(f"Outcome reason: {outcome.reason or 'not recorded'}")
            for warning in outcome.warnings:
                st.warning(warning)


def _attempt_finalization_panels(case: WorkspaceCase, unique_findings: int) -> None:
    """Show the finalized Attempt 02 analysis copied into this isolated Workspace contour."""
    finalization = (
        load_attempt_finalization(case.store_config)
        if case.store_config is not None
        else None
    )
    if finalization is None or not finalization.available:
        st.info(
            "The Attempt 02 finalized analysis package is not installed in this contour; the "
            "audit-trail findings above remain authoritative for the displayed revision."
        )
        if finalization is not None and finalization.errors:
            st.caption("Analysis package status: " + "; ".join(finalization.errors))
        return
    st.markdown("### Attempt 02 finalization — consolidated findings with sources and actions")
    st.caption(
        f"Revision 9 Attempt 02 · {finalization.finding_count} unique finding(s) from the finalized "
        "systematic analysis; the shared Schedule 1 Definition of Done finding is counted once. "
        "Sources are the exact audit entries 0030 (primary), 0032 (diagnostic 1) and 0034 "
        "(diagnostic 2). Assessment: the shared Schedule 1 DoD finding is a confirmed blocking "
        "wording defect; the Clause 6 issue is retained as an advisory wording ambiguity."
    )
    if unique_findings:
        st.caption(
            f"The audit-trail consolidation independently reports {unique_findings} unique "
            "finding(s); the finalized IDs below are the stable analysis IDs."
        )
    for finding in finalization.findings:
        severity = str(finding.get("severity") or "unknown")
        classification = str(finding.get("classification") or "not classified")
        st.markdown(
            f"#### {finding.get('finding_id') or 'finding'} · {severity} · {classification}"
        )
        st.markdown(f"**{finding.get('title') or 'No title recorded.'}**")
        source_bits = []
        for source in finding.get("sources") or []:
            if not isinstance(source, dict):
                continue
            source_bits.append(
                f"{source.get('audit_role') or 'audit'} `{source.get('audit_entry_id') or 'n/a'}` "
                f"({source.get('severity') or 'severity n/a'})"
            )
        st.markdown("**Sources:** " + ("; ".join(source_bits) or "not recorded"))
        locations = finding.get("locations") or []
        location_text = str(finding.get("location") or "")
        if not location_text and isinstance(locations, list):
            location_text = "; ".join(str(item) for item in locations if item)
        st.markdown(
            "**Location / clause:** " + (location_text or "not recorded")
        )
        st.markdown("**Category:** " + (", ".join(finding.get("category") or []) or "not recorded"))
        quotes = finding.get("contract_quotes") or []
        for quote in quotes:
            if not isinstance(quote, dict):
                continue
            st.markdown(f"> {quote.get('quote') or ''}")
            st.caption(f"Quote source: {quote.get('source') or 'not recorded'}")
        st.markdown("**Proposed action:** " + (str(finding.get("proposed_action") or "not recorded")))
        origin = finding.get("origin") or {}
        if isinstance(origin, dict):
            st.caption(
                "Origin classification: "
                f"{origin.get('classification') or 'not recorded'} — "
                f"{origin.get('rationale') or 'no rationale recorded'}"
            )
            for item in origin.get("evidence") or []:
                st.caption(f"Origin evidence: {item}")
        descriptions = finding.get("descriptions") or []
        if descriptions:
            with st.expander(
                f"{finding.get('finding_id')} — full audit finding wording ({len(descriptions)})",
                expanded=False,
            ):
                for index, description in enumerate(descriptions, start=1):
                    st.markdown(f"**Member {index}:** {description}")
        st.markdown("---")
    discrepancy = finalization.discrepancy
    if discrepancy:
        st.markdown("### Attempt 02 discrepancy analysis — judge divergence and owner questions")
        judge = discrepancy.get("judge_discrepancies") or []
        if judge:
            st.markdown("**Judge divergence (not a document defect by itself):**")
            for item in judge:
                if isinstance(item, dict):
                    st.markdown(
                        f"- **{item.get('kind') or 'discrepancy'}**: "
                        f"{item.get('detail') or item.get('summary') or ''}"
                    )
                else:
                    st.markdown(f"- {item}")
        wording = discrepancy.get("wording_errors") or []
        if wording:
            st.markdown("**Wording errors to fix:**")
            for item in wording:
                if isinstance(item, dict):
                    st.markdown(
                        f"- **{item.get('finding_id') or 'wording'}**: "
                        f"{item.get('summary') or item.get('detail') or ''}"
                    )
                else:
                    st.markdown(f"- {item}")
        categories = discrepancy.get("categories") or {}
        owner_questions = categories.get("owner_legal_questions") or []
        if owner_questions:
            st.markdown("**Owner / legal questions:**")
            for item in owner_questions:
                if isinstance(item, dict):
                    st.markdown(
                        f"- **{item.get('decision_id') or 'owner decision'}**: "
                        f"{item.get('question') or ''}"
                    )
                else:
                    st.markdown(f"- {item}")
        possible_false = categories.get("possible_false_positives") or []
        if possible_false:
            st.markdown("**Possible false positives (no automatic dismissal):**")
            for item in possible_false:
                st.markdown(f"- {item.get('summary') if isinstance(item, dict) else item}")
        fix = discrepancy.get("proposed_deterministic_fix") or []
        if fix:
            st.markdown("**Proposed deterministic fix for the next cycle (not authorised here):**")
            for item in fix:
                st.markdown(f"- {item.get('action') if isinstance(item, dict) else item}")
        st.caption(
            "No automatic next cycle: no paid call, retry, repair, regeneration, approval, "
            "publication, provisioning, Jira, Notion, Film, verifier or customer contact was "
            "made after these results. The owner must decide the next step."
        )


def _at_a_glance_panel(
    case: WorkspaceCase, unique_findings: int, findings, bundle: AuditBundle
) -> None:
    """The first thing the user sees: document status, findings and next action."""
    with st.container(border=True):
        st.markdown("### At a glance")
        columns = st.columns(3)
        columns[0].metric("Document status", case.business_status)
        columns[1].metric("Unique findings", str(unique_findings))
        columns[2].metric("Approval", _approval_label(case))
        if findings:
            st.markdown(
                "**Unique findings (consolidated across all audits):** "
                + " · ".join(
                    f"{finding.finding_id} ({_finding_sources_with_entries(finding, bundle)})"
                    for finding in findings
                )
            )
            _jump_to_findings_button(unique_findings, key_suffix="glance")
        else:
            st.caption("No unique consolidated findings are recorded across the audits.")



def _backend_columns(case: WorkspaceCase, unique_findings: int) -> None:
    revision = case.revision
    human = case.decision.decision.upper() if case.decision else "NOT_REQUESTED"
    open_text = "UNVERIFIED" if case.clarifications_error else str(len(case.open_clarifications))
    metrics = [
        ("Primary audit execution", case.state.audit_execution_upper),
        ("Primary document quality", case.state.document_quality_upper),
        ("Primary Candidate Acceptance", case.state.candidate_acceptance_upper),
        ("Human decision", human.replace("_", " ")),
        ("Open clarifications", open_text),
        (
            "Primary active findings",
            "UNVERIFIED" if case.revision.findings is None else str(len(case.revision.findings)),
        ),
        ("Unique consolidated findings", str(unique_findings)),
    ]
    for index in range(0, len(metrics), 2):
        cols = st.columns(2)
        for offset, (label, value) in enumerate(metrics[index : index + 2]):
            cols[offset].metric(label, value)
    st.caption(describe_mapping(revision.number))
    if revision.candidate_acceptance_reason:
        st.caption(
            "Candidate Acceptance reason (not a human approval): "
            f"{revision.candidate_acceptance_reason}"
        )
    if case.audit_trail_detail:
        st.caption(f"Audit trail provenance: {case.audit_trail_detail}")


def _gate_panel(case: WorkspaceCase) -> None:
    with st.expander("Approval gate checks", expanded=True):
        for check in case.gate.checks:
            mark = "✅" if check.ok else "❌"
            st.markdown(f"{mark} **{check.label}** — {check.detail}")
        if not case.gate.allowed:
            st.error(case.gate.reason)


def _publication_panel(config, run_id: str, case: WorkspaceCase) -> None:
    with st.expander("Publication eligibility — offline handoff gate", expanded=False):
        st.caption(
            "The Workspace decision ledger is the single source of active decisions. External "
            "publication also needs the mandatory audit-trail integrity check, a real (not synthetic) "
            "approval by the Approver role, and a separate provisioning confirmation. No external "
            "system is called by this check."
        )
        decision = evaluate_workspace_publication(
            config, run_id=run_id, require_provisioning=True
        )
        if decision.allowed:
            st.success(f"ELIGIBLE — {decision.reason}")
        else:
            st.error(f"NOT ELIGIBLE — {decision.code}: {decision.reason}")
        if decision.reasons:
            for reason in decision.reasons:
                st.markdown(f"- {reason}")
        if decision.audit_trail is not None:
            trail = decision.audit_trail
            st.markdown(
                f"**Audit-trail integrity:** {'PASS' if trail.ok else 'FAIL'} — "
                f"{trail.checked_files} artifact hashes in {trail.records} records checked; "
                f"matching entry `{trail.entry_id or 'none'}`."
            )
            if trail.errors:
                for error in trail.errors:
                    st.caption(f"Audit-trail error: {error}")
        primary = case.primary_audit_result
        if primary:
            diagnostics = case.diagnostic_audit_results
            st.caption(
                "Publication basis — primary audit entry "
                f"`{primary.get('audit_entry_id') or 'none'}`; diagnostic entries "
                + (
                    ", ".join(f"`{item.get('audit_entry_id')}`" for item in diagnostics)
                    if diagnostics
                    else "not resolved"
                )
                + ". Diagnostics are shown separately in the Three audits tab."
            )
        st.caption(
            f"Revision {decision.revision_number or 'n/a'} · approval decision "
            f"{decision.approval_decision_id or 'none'} · approval actor "
            f"{decision.approval_actor or 'none'} · approval roles "
            f"{', '.join(decision.approval_roles) or 'none'} · legacy Chainlit approvals ignored "
            f"{decision.legacy_approvals_ignored} · shared policy "
            f"{'allowed' if decision.policy_allowed else 'blocked'}"
            f"{' (' + decision.policy_code + ')' if decision.policy_code else ''} · provisioning "
            f"{'confirmed' if decision.provisioning_confirmed else 'not confirmed'}"
        )


def _contract_status_note(case: WorkspaceCase) -> str:
    if case.synthetic:
        ending = "SYNTHETIC TEST STATE — test fixture, not a real approval or publication"
    elif case.is_approved:
        ending = (
            "REAL SCENARIO B copy — approved for this exact revision; publication and provisioning "
            "remain separate, no external write"
        )
    elif case.decision is not None:
        ending = "REAL SCENARIO B copy — changes requested; not approved for publication"
    else:
        ending = (
            "REAL SCENARIO B copy — not approved for publication; no real human approval recorded"
        )
    return f"{case.revision_label} · {case.business_status} · {ending}"


@st.cache_data(show_spinner=False, max_entries=8)
def _contract_pdf_bytes(document_json: str, status_note: str) -> bytes:
    sow = SOWDocument.model_validate(json.loads(document_json))
    with tempfile.TemporaryDirectory() as directory:
        path = render_sow_pdf(
            sow, pathlib.Path(directory) / "contract.pdf", status_note=status_note
        )
        return path.read_bytes()


@st.cache_data(show_spinner=False, max_entries=8)
def _contract_word_bytes(document_json: str, revision_label: str, status_note: str) -> bytes:
    return contract_docx_bytes(
        json.loads(document_json), revision_label=revision_label, status_note=status_note
    )


@st.cache_data(show_spinner=False, max_entries=4)
def _document_consistency(
    document_json: str, revision_label: str, status_note: str
) -> DocumentConsistency:
    return build_document_consistency(
        json.loads(document_json), revision_label=revision_label, status_note=status_note
    )


def _downloads_panel(case: WorkspaceCase) -> None:
    st.subheader("Downloads")
    content = review_export_content(case)
    st.caption(
        f"The contract PDF and contract Word downloads carry **{case.revision_label}** and the "
        f"current business status **{case.business_status}**. The review report is a separate "
        "document from the contract."
    )
    document = case.revision.document
    if isinstance(document, dict):
        try:
            document_json = json.dumps(document, ensure_ascii=False, sort_keys=True)
            status_note = _contract_status_note(case)
            stem = f"scenario-b-{case.revision_label.lower().replace(' ', '-')}"
            pdf = _contract_pdf_bytes(document_json, status_note)
            st.download_button(
                "Download contract PDF",
                pdf,
                file_name=f"{stem}.pdf",
                mime="application/pdf",
                key="workspace_contract_pdf",
            )
            word = _contract_word_bytes(document_json, case.revision_label, status_note)
            st.download_button(
                "Download contract Word",
                word,
                file_name=f"{stem}.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                key="workspace_contract_docx",
            )
        except Exception as exc:
            st.warning(
                f"The contract PDF/Word could not be rendered ({type(exc).__name__})."
            )
            st.caption(f"Document parse/render error: {exc}")
    else:
        st.warning("The revision has no readable document, so no contract download is offered.")
    st.download_button(
        "Download review report — PDF",
        pdf_bytes(content),
        file_name="workspace-review.pdf",
        mime="application/pdf",
        key="workspace_review_pdf",
    )
    st.download_button(
        "Download review report — Word",
        docx_bytes(content),
        file_name="workspace-review.docx",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        key="workspace_review_docx",
    )


def _full_sow_panel(case: WorkspaceCase) -> None:
    st.subheader(f"Full Statement of Work — {case.revision_label}")
    document = case.revision.document
    if not isinstance(document, dict):
        st.warning(
            "The saved revision has no readable SOW document "
            f"({case.revision.document_error or 'not an object'})."
        )
        return
    try:
        sow = SOWDocument.model_validate(document)
    except Exception as exc:
        st.warning(f"The SOW document could not be parsed for display ({type(exc).__name__}).")
        st.caption(str(exc)[:500])
        return
    st.caption(
        f"{case.revision_label} · {len(sow.clauses)} clauses · {sow.word_count():,} words · "
        f"{len(sow.schedules)} attached schedule(s) · run `{case.run_id}`"
    )
    st.caption(
        "Document revision fields: "
        f"revision_index={sow.revision_index if sow.revision_index is not None else 'not set'} · "
        f"revision_number={sow.revision_number if sow.revision_number is not None else 'not set'} · "
        f"revision_label={sow.revision_label or 'not set'} · legacy revision field={sow.revision}"
    )
    st.markdown(render_sow_markdown(sow))


def _findings_panel(case: WorkspaceCase, unique_findings: int) -> None:
    findings = case.revision.findings
    if findings is None:
        st.warning("The audit report does not contain a readable findings list; approval is blocked.")
        return
    st.subheader(f"Findings for {case.revision_label} ({len(findings)}) — primary audit")
    st.caption(
        "These are the primary audit's findings and remain separately readable. Diagnostic audit "
        f"findings are shown separately in the Three audits tab; the consolidated unique count "
        f"across all audits is {unique_findings} (open Consolidated findings)."
    )
    if unique_findings:
        _jump_to_findings_button(unique_findings, key_suffix="primary-panel")
    if not findings:
        st.success("No active findings remain in this revision's primary audit report.")
        return
    for index, finding in enumerate(findings, start=1):
        with st.container(border=True):
            st.markdown(
                f"**F-{index} · {str(finding.get('severity') or 'unknown').capitalize()}** — "
                f"{finding.get('location') or 'location not recorded'!s}"
            )
            st.write(str(finding.get("description") or finding.get("claim") or "No description."))
            if finding.get("remediation"):
                st.caption(f"Suggested remediation: {finding['remediation']}")

def _clarification_mapping_label(request: dict) -> str:
    mapping = clarification_decision_mapping(request)
    if mapping:
        return "Decision mapping: " + ", ".join(mapping)
    status = str(request.get("status") or "").strip().lower()
    if status in {"open", "partially_answered"}:
        return "Decision mapping: none — owner/customer input is still required"
    return "Decision mapping: none recorded in this row (see origin and answer)"


def _technical_request_details(request: dict) -> None:
    with st.expander("Technical details — request id, status, provenance", expanded=False):
        st.caption(
            f"Internal request id `{request.get('request_id') or 'n/a'}` · status "
            f"`{request.get('status') or 'unknown'}` · source revision "
            f"{request.get('source_revision')} · applied revision "
            f"{request.get('applied_revision')} · origin "
            f"{request.get('origin') or 'not recorded'}"
        )
        if request.get("finding_key"):
            st.caption(f"Finding key: {request.get('finding_key')}")


def _clarifications_panel(service: WorkspaceService, case: WorkspaceCase) -> None:
    requests, error = service.clarifications(case.run_id)
    if error:
        st.warning(f"Clarification store: {error}")
        return
    open_requests = [
        request
        for request in requests
        if str(request.get("status") or "").strip().lower() in {"open", "partially_answered"}
    ]
    closed = [request for request in requests if request not in open_requests]
    document = case.revision.document if isinstance(case.revision.document, dict) else {}
    st.subheader(f"Clarification question/answer history ({len(requests)})")
    st.caption(
        f"Open: {len(open_requests)} · Answered/closed: {len(closed)}. Each question/answer "
        "shows the clause and appendix it relates to, and questions on the same payment milestone "
        "are linked. Decision mappings are read from the recorded origin/answer text; an empty "
        "mapping is shown explicitly."
    )
    if not requests:
        st.caption("No clarification requests are recorded for this run.")
        return
    if open_requests:
        st.markdown("**Open requests — answer these to unblock approval**")
        for index, request in enumerate(open_requests):
            context = location_context(document, str(request.get("location") or ""))
            topics = payment_topics(request)
            with st.container(border=True):
                st.markdown(f"**Question {index + 1} — {context['summary']}**")
                st.markdown(f"**Question:** {request.get('question') or ''}")
                if request.get("why"):
                    st.caption(f"Why it matters: {request.get('why')}")
                if topics:
                    st.caption("Payment / acceptance topic: " + ", ".join(topics))
                for other_index, shared in related_questions(open_requests, index):
                    st.markdown(
                        f"**Related — Question {other_index + 1}** asks about the same "
                        f"payment milestone ({', '.join(shared)})."
                    )
                st.caption(_clarification_mapping_label(request))
                _technical_request_details(request)
    if closed:
        with st.expander(f"Answered / closed requests ({len(closed)})", expanded=False):
            for index, request in enumerate(closed, start=1):
                context = location_context(document, str(request.get("location") or ""))
                with st.container(border=True):
                    st.markdown(f"**{index}. {context['summary']}**")
                    st.markdown(f"**Question:** {request.get('question') or ''}")
                    st.markdown(f"**Answer:** {request.get('answer') or '_No answer text recorded._'}")
                    st.caption(
                        f"Answered by {request.get('answered_by') or 'not recorded'} · "
                        f"answered at {request.get('answered_at') or 'not recorded'}"
                    )
                    st.caption(_clarification_mapping_label(request))
                    _technical_request_details(request)


def _stale_decisions(case: WorkspaceCase) -> None:
    if not case.stale_decisions:
        return
    for decision in case.stale_decisions:
        verb = "Approval" if decision.is_approval else "Rejection"
        st.warning(
            f"{verb} recorded for Revision {decision.revision_number} "
            f"(snapshot digest `{decision.snapshot_digest[:12]}…`) is no longer valid for "
            f"{case.revision_label}: the document changed. A new human decision is required for the "
            "current revision."
        )


def _decision_panel(
    service: WorkspaceService,
    case: WorkspaceCase,
    actor_id: str,
    actor_role: str,
    session_token: str | None = None,
) -> None:
    st.subheader("Human decision")
    can_approve = has_permission(actor_role, WorkspacePermission.APPROVE)
    can_reject = has_permission(actor_role, WorkspacePermission.REJECT)
    remediation = ""
    if case.decision is not None:
        decision = case.decision
        remediation = service.decision_remediation_reason(case)
        if remediation:
            # Issue #451: a legacy/expired/no-longer-trusted approval is replaceable by a fresh
            # session-bound decision.  Surface the remediation instead of silently returning early.
            st.warning(remediation)
            st.caption(
                "The existing record remains in the decision history. A new session-bound decision "
                "recorded below supersedes it for this revision."
            )
        else:
            if decision.is_approval:
                st.success(
                    f"**Approved** by {decision.actor_id} for {case.revision_label} "
                    f"(recorded {decision.created_at})."
                )
            else:
                st.warning(
                    f"**Changes requested** by {decision.actor_id} for {case.revision_label} "
                    f"(recorded {decision.created_at})."
                )
            if decision.human_reason:
                st.markdown(f"**Reviewer reason:** {decision.human_reason}")
            st.caption(f"Stored status reason: {decision.status_reason}")
            st.caption(
                f"Bound to run `{decision.run_id}` and snapshot digest `{decision.snapshot_digest}`. "
                "Any new revision invalidates this decision."
            )
            if decision.synthetic:
                st.caption("This decision belongs to a SYNTHETIC TEST STATE fixture.")
            return

    if not case.latest:
        st.info("This revision is superseded; decisions apply only to the latest revision.")
        return
    if not can_approve and not can_reject:
        st.info(
            "Your signed-in account has view-only access to this review. The Reviewer role can "
            "request changes; the Approver role can approve or reject."
        )
        return

    st.write("Approve the current revision, or request changes with a reason.")
    if case.synthetic:
        st.warning(
            "**SYNTHETIC TEST STATE** — these controls act on a test fixture only, never on the real "
            "Scenario B document."
        )
    if can_approve:
        if case.approvable or (bool(remediation) and case.gate.allowed):
            if st.button("Approve this revision", type="primary", key="workspace_approve"):
                try:
                    service.approve(
                        run_id=case.run_id,
                        revision_number=case.revision_number,
                        snapshot_digest=case.snapshot_digest,
                        actor_id=actor_id,
                        session_token=session_token,
                    )
                except Exception as exc:
                    _decision_error(exc)
                else:
                    st.rerun()
        else:
            st.button("Approve this revision", disabled=True, key="workspace_approve_disabled")
            st.caption("Approve is unavailable — every gate check must pass first.")
    else:
        st.info("Approval requires the Approver role; your account cannot approve this revision.")
    if can_reject:
        with st.form("workspace_reject_form"):
            reason = st.text_area(
                "Reason for requesting changes (required)",
                key="workspace_reject_reason",
                placeholder="Explain the correction the author must make.",
            )
            reject = st.form_submit_button("Request changes")
        if reject:
            try:
                service.reject(
                    run_id=case.run_id,
                    revision_number=case.revision_number,
                    snapshot_digest=case.snapshot_digest,
                    actor_id=actor_id,
                    reason=reason,
                    session_token=session_token,
                )
            except Exception as exc:
                _decision_error(exc)
            else:
                st.rerun()
    else:
        st.info("Requesting changes requires the Reviewer or Approver role.")


def _provisioning_panel(
    service: WorkspaceService,
    case: WorkspaceCase,
    actor_id: str,
    actor_role: str,
    session_token: str | None = None,
) -> None:
    st.subheader("Provisioning")
    if case.synthetic:
        st.caption(
            "SYNTHETIC TEST STATE — provisioning confirmation here is a local test fixture record; "
            "no external system is called."
        )
    st.caption(
        "Approval never provisions anything. Provisioning is a separate explicit confirmation bound to "
        "the same run and snapshot digest; this Workspace does not call Jira, Notion or any external "
        "system."
    )
    remediation = ""
    trusted_confirmation = False
    if case.provisioning_confirmation is not None:
        confirmation = case.provisioning_confirmation
        remediation = service.provisioning_remediation_reason(case)
        if not remediation:
            trusted_confirmation = True
            st.success(
                f"Provisioning confirmed for this revision by **{confirmation.reviewer}** for "
                f"{', '.join(confirmation.destinations)}. No external system was called."
            )
        else:
            # Issue #451: surface a legacy/expired/no-longer-trusted confirmation and allow a fresh
            # session-bound confirmation to supersede it; the old row is archived in the ledger
            # history.  Issue #454: the archived row is displayed below, never silently dropped.
            st.warning(remediation)
            st.caption(
                "The existing confirmation is preserved in the confirmation history. A new "
                "session-bound confirmation recorded below supersedes it for this revision."
            )
    _provisioning_history_panel(service, case)
    if trusted_confirmation:
        return
    if not case.is_approved:
        st.info("Provisioning is unavailable until the current revision is approved.")
        return
    if not has_permission(actor_role, WorkspacePermission.PROVISION):
        st.info(
            "The revision is approved, but confirming provisioning requires the separate "
            "Provisioning Authorizer role. Your account does not hold it."
        )
        return
    if remediation:
        st.info(
            "**Awaiting a fresh session-bound provisioning confirmation** — the existing record "
            "cannot authorise publication, so a new confirmation is required."
        )
    else:
        st.info(
            "**Awaiting provisioning confirmation** — the revision is approved, but no provisioning "
            "confirmation has been recorded."
        )
    with st.form("workspace_provisioning_form"):
        destinations = st.multiselect(
            "Destinations (local recording only; nothing is sent)",
            list(PROVISIONING_DESTINATIONS),
            key="workspace_provisioning_destinations",
        )
        confirmed = st.checkbox(
            "I explicitly confirm provisioning for this exact revision and snapshot digest.",
            key="workspace_provisioning_confirm",
        )
        submitted = st.form_submit_button("Confirm provisioning")
    if submitted:
        try:
            service.confirm_provisioning(
                run_id=case.run_id,
                revision_number=case.revision_number,
                snapshot_digest=case.snapshot_digest,
                actor_id=actor_id,
                destinations=destinations,
                session_token=session_token,
                confirmed=confirmed,
            )
        except Exception as exc:
            _decision_error(exc)
        else:
            st.rerun()


def _provisioning_history_panel(service: WorkspaceService, case: WorkspaceCase) -> None:
    """Show archived/superseded provisioning confirmation rows (Issue #454 UI gap).

    A legacy/untrusted confirmation replaced by a session-bound confirmation is archived in
    ``provisioning_confirmation_history``.  The current row is still shown above; this panel keeps
    the superseded rows visible and auditable.  It reads the local ledger only: no external system
    is called and no real provisioning is authorised by displaying history.
    """
    history = service.provisioning_history(case.run_id)
    st.markdown(f"**Provisioning confirmation history ({len(history)})**")
    if not history:
        st.caption("No archived/superseded provisioning confirmation is recorded for this run.")
        return
    st.caption(
        "Archived rows preserved by the ledger; superseding a confirmation never deletes the old "
        "row. Displaying history calls no Jira, Notion or other external system."
        + (" This is SYNTHETIC TEST STATE history." if case.synthetic else "")
    )
    for item in history:
        st.caption(
            f"Archived/superseded confirmation — revision digest `{item.revision[:16]}…` by "
            f"{item.reviewer} for {', '.join(item.destinations) or 'no destinations'} at "
            f"{item.created_at} · auth_method={item.auth_method or 'legacy/unsigned'} · "
            f"role={item.actor_role or 'not recorded'} · "
            f"session={item.session_id or 'not recorded'}"
        )


def _history_panel(
    service: WorkspaceService,
    case: WorkspaceCase,
    bundle: AuditBundle,
    unique_findings: int,
) -> None:
    st.subheader("Revision history")
    revisions = service.revisions(case.run_id)
    for revision in revisions:
        marker = " **(current)**" if revision.is_latest else ""
        st.markdown(
            f"- **{revision.revision_label}**{marker} · internal document index "
            f"{revision.internal_document_index} · status `{revision.revision_status or 'unknown'}` "
            f"· digest `{revision.snapshot_digest[:16]}…` · audit `{revision.audit_id or 'none'}` "
            f"· {revision.created_at}"
        )
    history = service.decision_history(case.run_id)
    if history:
        st.markdown("**Recorded decisions**")
        for item in history:
            st.caption(
                f"Revision {item.revision_number} {item.decision} by {item.actor_id} "
                f"(roles: {item.actor_role or 'not recorded'}) at {item.created_at} — "
                f"synthetic={item.synthetic}"
            )
    else:
        st.caption("No human decision is recorded for this run.")
    _attempt_history_panel(case, bundle, compact=False)
    _revision_diff_panel(revisions)


def _revision_diff_panel(revisions) -> None:
    ordered = sorted(revisions, key=lambda item: item.number)
    if len(ordered) < 2:
        st.info("A diff needs at least two saved revisions in this contour.")
        return
    st.markdown("### Diff between revisions")
    labels = {
        revision.number: (
            f"{revision.revision_label} · internal index {revision.internal_document_index} · "
            f"status {revision.revision_status or 'unknown'}"
        )
        for revision in ordered
    }
    numbers = [revision.number for revision in ordered]
    latest = numbers[-1]
    quick = st.columns(2)
    if (
        latest > 1
        and latest - 1 in numbers
        and quick[0].button(
            f"Show Revision {latest - 1} → Revision {latest}",
            key="workspace_diff_latest_pair",
            width="stretch",
        )
    ):
        st.session_state["workspace_diff_from"] = latest - 1
        st.session_state["workspace_diff_to"] = latest
        st.rerun()
    if (
        latest > 1
        and 1 in numbers
        and quick[1].button(
            f"Show Revision 1 → Revision {latest}",
            key="workspace_diff_first_to_latest",
            width="stretch",
        )
    ):
        st.session_state["workspace_diff_from"] = 1
        st.session_state["workspace_diff_to"] = latest
        st.rerun()
    with st.form("workspace_diff_form"):
        cols = st.columns(2)
        previous_number = cols[0].selectbox(
            "Compare from",
            numbers,
            index=max(0, len(numbers) - 2),
            format_func=lambda value: labels[value],
            key="workspace_diff_from",
        )
        current_number = cols[1].selectbox(
            "Compare to",
            numbers,
            index=len(numbers) - 1,
            format_func=lambda value: labels[value],
            key="workspace_diff_to",
        )
        submitted = st.form_submit_button("Show diff")
    _ = submitted
    if previous_number == current_number:
        st.warning("Choose two different revisions to compare.")
        return
    previous = next(revision for revision in ordered if revision.number == previous_number)
    current = next(revision for revision in ordered if revision.number == current_number)
    try:
        previous_sow = SOWDocument.model_validate(previous.document or {})
        current_sow = SOWDocument.model_validate(current.document or {})
    except Exception as exc:
        st.warning(f"The selected revisions could not be parsed for comparison ({type(exc).__name__}).")
        return
    st.markdown(
        revision_diff_markdown(
            previous_sow,
            current_sow,
            previous_label=previous.revision_label,
            current_label=current.revision_label,
        )
    )


def _clip(text: str, limit: int = 200) -> str:
    cleaned = " ".join(str(text or "").split())
    return cleaned if len(cleaned) <= limit else cleaned[: limit - 1].rstrip() + "…"


def _diagnostic_gate_checks(case: WorkspaceCase):
    return tuple(
        check
        for check in case.gate.checks
        if "diagnostic" in f"{check.code} {check.label}".lower()
    )


def _audit_separation_banner(case: WorkspaceCase, bundle: AuditBundle) -> None:
    primary = bundle.primary
    with st.container(border=True):
        st.markdown("### Audit separation — primary vs diagnostics")
        columns = st.columns(2)
        approval_label = _approval_label(case)
        with columns[0]:
            st.markdown("**Primary audit (audit 1)**")
            if primary.found:
                st.write(
                    f"Candidate Acceptance **{primary.candidate_acceptance_status}** · "
                    f"audit `{primary.audit_id or 'n/a'}` · entry `{primary.audit_entry_label}`"
                )
                st.markdown(
                    f"**Audit execution — {primary.audit_execution_status} · Document quality — "
                    f"{primary.document_quality_status} · Findings — "
                    f"{primary.final_findings_count} primary · Approval — {approval_label}**"
                )
            else:
                st.error(primary.error)
        with columns[1]:
            st.markdown("**Diagnostic audits (audits 2 and 3)**")
            for diagnostic in bundle.diagnostics:
                if diagnostic.found:
                    st.write(
                        f"**{diagnostic.label}** · entry `{diagnostic.audit_entry_label}` · "
                        f"Candidate Acceptance **{diagnostic.candidate_acceptance_status}**"
                    )
                    st.markdown(
                        f"**Audit execution — {diagnostic.audit_execution_status} · Document "
                        f"quality — {diagnostic.document_quality_status} · Findings — "
                        f"{diagnostic.final_findings_count} · Approval — {approval_label}**"
                    )
                else:
                    st.warning(f"**{diagnostic.label}**: not present — {diagnostic.error}")
        if bundle.audit_group_id or bundle.binding_detail:
            st.markdown(
                f"**Audit group:** `{bundle.audit_group_id or 'not recorded'}` · "
                f"**explicit primary/diagnostic binding:** "
                f"{'PASS' if bundle.binding_ok else 'FAIL'}"
            )
            if bundle.binding_detail:
                st.caption(bundle.binding_detail)
        if bundle.primary.source == "revision_audit_report":
            st.caption(
                "The primary result is read from the saved revision audit report because this "
                "contour has no separate immutable primary audit-trail entry."
            )
        if bundle.primary_mismatch:
            st.error(bundle.primary_mismatch)
        diagnostic_checks = _diagnostic_gate_checks(case)
        for check in diagnostic_checks:
            mark = "✅" if check.ok else "❌"
            st.markdown(f"{mark} **{check.label}** — {check.detail}")
        if any(not check.ok for check in diagnostic_checks):
            st.error(
                "**Diagnostic audits block approval.** "
                f"{case.gate.reason}"
            )
        elif bundle.diagnostic_findings:
            if case.gate.allowed:
                st.warning(
                    "Diagnostic audits report unresolved findings, but the server gate reports the "
                    "revision eligible for a decision. The server gate is authoritative; the "
                    "diagnostic findings are shown separately so they are not overlooked."
                )
            else:
                st.warning(
                    "Diagnostic audits report unresolved findings. Approval remains blocked by "
                    f"the server gate: {case.gate.reason}"
                )
        if not bundle.missing_diagnostics and bundle.present_count == 3:
            st.caption(
                "All three audits are present for this exact revision digest and are displayed "
                "separately below."
            )


def _audit_card(view: AuditView, case: WorkspaceCase) -> None:
    count_label = (
        f"{view.final_findings_count} primary finding(s)"
        if view.role == "primary"
        else f"{view.final_findings_count} finding(s)"
    )
    header = (
        f"{view.label} · execution {view.audit_execution_status} · document quality "
        f"{view.document_quality_status} · {count_label} · approval {_approval_label(case)}"
    )
    with st.expander(header, expanded=view.is_primary):
        if not view.found:
            st.warning(view.error)
            return
        st.caption(
            f"Entry `{view.audit_entry_label}` · audit id `{view.audit_id or 'n/a'}` · "
            f"{view.model or 'model not recorded'} via {view.provider or 'provider not recorded'}"
        )
        st.markdown(
            f"**Raw verdict:** {view.raw_label}  \n"
            f"**Calibrated verdict:** {view.calibrated_label}  \n"
            f"**Deterministic verdict:** {view.deterministic_label}"
        )
        score_columns = st.columns(5)
        score_columns[0].metric("Raw quality", f"{view.raw_quality_score:g}" if view.raw_quality_score is not None else "n/a")
        score_columns[1].metric(
            "Calibrated quality",
            f"{view.calibrated_quality_score:g}"
            if view.calibrated_quality_score is not None
            else "n/a",
        )
        score_columns[2].metric(
            "Judge quality", f"{view.judge_quality_score:g}" if view.judge_quality_score is not None else "n/a"
        )
        score_columns[3].metric(
            "Grounding", f"{view.grounding_ratio:g}" if view.grounding_ratio is not None else "n/a"
        )
        score_columns[4].metric("Findings", str(view.final_findings_count))
        st.markdown(
            f"**Audit execution — {view.audit_execution_status} · Document quality — "
            f"{view.document_quality_status} · Findings — {view.final_findings_count} · "
            f"Approval — {_approval_label(case)}**"
        )
        st.caption(
            "Audit result: "
            + describe_audit_result(
                role=view.role,
                entry_id=view.entry_id,
                execution_status=view.audit_execution_status,
                quality_status=view.document_quality_status,
                acceptance_status=view.candidate_acceptance_status,
                findings_count=view.final_findings_count,
            )
        )
        st.markdown(
            f"**Candidate Acceptance** {view.candidate_acceptance_status} · **Human approval "
            f"(automatic)** {view.human_approval_status} · **Publication eligibility "
            f"(automatic)** {view.publication_eligibility} · **Blocking findings** "
            f"{view.final_blocking_count} · **Dismissed** {view.dismissed_count}"
        )
        st.caption(
            f"Cost: **{view.cost_label}** · prompt tokens {view.prompt_tokens:,} · completion "
            f"tokens {view.completion_tokens:,} · cached tokens {view.cached_tokens:,}"
        )
        if view.audit_status_reason:
            st.caption(f"Audit status reason: {view.audit_status_reason}")
        with st.expander("Raw / calibrated verdict JSON", expanded=False):
            if view.raw_verdict:
                st.markdown("**Raw verdict**")
                st.json(view.raw_verdict)
            if view.calibration:
                st.markdown("**Calibration / calibrated verdict**")
                st.json(view.calibration)
        with st.expander(
            f"Deterministic checks ({len(view.deterministic_checks)} group(s))", expanded=False
        ):
            if not view.deterministic_checks:
                st.info("No deterministic check artifact is recorded in this audit entry.")
            for item in view.deterministic_checks:
                name = str(item.get("name") or "unnamed check")
                status = str(item.get("status") or "unknown")
                added = item.get("added")
                error = str(item.get("error") or "")
                line = f"**{name}** — `{status}`"
                if added:
                    line += f" · added {added} finding(s)"
                if error:
                    line += f" · error: {error}"
                st.markdown(line)
                nested = item.get("checks") or {}
                nested_items = nested.items() if isinstance(nested, dict) else ()
                for nested_name, nested_value in nested_items:
                    if isinstance(nested_value, dict):
                        mark = "✅" if nested_value.get("ok") else "❌"
                        st.caption(f"{mark} {nested_name}")
        st.markdown(f"**Findings reported by this audit ({len(view.findings)})**")
        if not view.findings:
            st.caption("This audit recorded no active findings.")
        for index, finding in enumerate(view.findings, start=1):
            st.markdown(
                f"**{index}. {finding.severity.upper()} · {finding.category} · "
                f"{finding.location or 'location not recorded'}**"
            )
            st.write(finding.description)
            if finding.classification:
                st.caption(
                    f"Candidate-acceptance classification: {finding.classification}"
                    + (
                        f" (confidence {finding.confidence:g})"
                        if finding.confidence is not None
                        else ""
                    )
                )
            if finding.evidence:
                st.caption(f"Evidence: {finding.evidence}")
            if finding.remediation:
                st.caption(f"Remediation: {finding.remediation}")


def _audits_panel(bundle: AuditBundle, case: WorkspaceCase) -> None:
    st.subheader("Three audits — primary and diagnostics displayed separately")
    st.caption(
        "Each result is read from its own immutable audit-trail entry (primary = audit 1; "
        "diagnostics = audits 2 and 3). The primary is selected by role/ordinal, never by whichever "
        "diagnostic record was written last."
    )
    if bundle.trail_present:
        st.caption(
            f"Audit-trail verification: {'PASS' if bundle.trail_ok else 'FAIL'} — "
            f"{bundle.trail_files} artifact hash(es) in {bundle.trail_records} record(s)."
        )
        if bundle.trail_errors:
            for error in bundle.trail_errors:
                st.caption(f"Audit-trail error: {error}")
    else:
        st.caption(f"Audit-trail verification unavailable: {bundle.trail_error}")
    if bundle.audit_group_id or bundle.binding_detail:
        st.markdown(
            f"**Audit group:** `{bundle.audit_group_id or 'not recorded'}` · "
            f"**explicit binding:** {'PASS' if bundle.binding_ok else 'FAIL'} · "
            f"**primary entry:** `{bundle.binding_primary_entry_id or 'not recorded'}` · "
            f"**diagnostic entries:** "
            + (
                ", ".join(f"`{item}`" for item in bundle.binding_diagnostic_entry_ids)
                or "not recorded"
            )
        )
        if bundle.binding_detail:
            st.caption(bundle.binding_detail)
    st.markdown("### Audit group and cost")
    rows = []
    for view in bundle.audits:
        rows.append(
            {
                "Audit": view.label,
                "Found": "yes" if view.found else "NO",
                "Entry": view.audit_entry_label if view.found else "missing",
                "Raw": view.raw_label if view.found else "n/a",
                "Calibrated": view.calibrated_label if view.found else "n/a",
                "Deterministic": view.deterministic_label if view.found else "n/a",
                "Findings": view.final_findings_count if view.found else "n/a",
                "Cost": view.cost_label if view.found else "n/a",
            }
        )
    st.dataframe(rows, hide_index=True, width="stretch")
    st.caption(
        f"Total recorded cost across the three audits: **${bundle.total_cost:.6f}** · "
        f"present audits: {bundle.present_count} of 3 · run `{bundle.audits[0].identifiers.get('run_id') or ''}` · "
        f"snapshot digest `{bundle.audits[0].identifiers.get('snapshot_hash') or ''}`"
    )
    for view in bundle.audits:
        _audit_card(view, case)


def _consolidated_findings_panel(bundle: AuditBundle, findings) -> None:
    st.subheader("Consolidated findings — unique across the three audits")
    st.caption(
        "Grouping method: explicit finding identifiers where present; otherwise normalized "
        "description similarity (Jaccard ≥ 0.20). Distinct wording that does not clear the "
        "threshold remains a separate row. Coverage and per-audit occurrence are shown so a unique "
        "finding is never hidden."
    )
    st.caption(
        f"Audits present: {bundle.present_count} of 3 · unique consolidated findings: {len(findings)} · "
        "classification counts them across primary, diagnostic 1 and diagnostic 2."
    )
    st.caption(
        "Table columns: ID · Finding · Classification · Severity · Acceptance classification · "
        "Sources · Primary · Diagnostic 1 · Diagnostic 2."
    )
    if not findings:
        if bundle.present_count == 3:
            st.success("No findings are recorded in any of the three audits for this revision.")
        else:
            st.info("No findings are available from the audits that are present.")
        return
    entry_by_ordinal = {view.ordinal: view.entry_id for view in bundle.audits}
    rows = []
    for finding in findings:
        per_audit = dict(finding.per_audit)
        rows.append(
            {
                "ID": finding.finding_id,
                "Finding": _clip(finding.title, 180),
                "Classification": finding.classification,
                "Severity": finding.severity,
                "Acceptance classification": ", ".join(finding.acceptance_classes),
                "Sources": "; ".join(
                    f"{label} ({entry_by_ordinal.get(ordinal) or 'entry not recorded'})"
                    for ordinal, label in ((1, "Primary"), (2, "Diagnostic 1"), (3, "Diagnostic 2"))
                    if per_audit.get(ordinal)
                ),
                "Primary": f"×{per_audit.get(1, 0)}" if per_audit.get(1) else "—",
                "Diagnostic 1": f"×{per_audit.get(2, 0)}" if per_audit.get(2) else "—",
                "Diagnostic 2": f"×{per_audit.get(3, 0)}" if per_audit.get(3) else "—",
            }
        )
    st.dataframe(rows, hide_index=True, width="stretch")
    for finding in findings:
        with st.expander(
            f"{finding.finding_id} · {finding.classification} · {finding.severity} · "
            f"{finding.occurrence_label}"
        ):
            st.markdown(f"**{finding.title}**")
            st.markdown(
                "**Sources:** "
                + _finding_sources_with_entries(finding, bundle)
            )
            st.caption(
                f"Category: {', '.join(finding.categories) or 'not recorded'} · Candidate-acceptance "
                f"classification: {', '.join(finding.acceptance_classes) or 'not recorded'}"
                + (f" · explicit key `{finding.issue_key}`" if finding.issue_key else "")
            )
            for member in finding.members:
                st.markdown(
                    f"**{member.audit_label}** · {member.finding.severity} · "
                    f"{member.finding.category} · {member.finding.location or 'location not recorded'}"
                )
                st.write(member.finding.description)
                if member.finding.classification:
                    st.caption(
                        f"Candidate-acceptance classification: {member.finding.classification}"
                    )
                if member.finding.evidence:
                    st.caption(f"Evidence: {member.finding.evidence}")
                if member.finding.remediation:
                    st.caption(f"Remediation: {member.finding.remediation}")


def _checks_panel(case: WorkspaceCase, bundle: AuditBundle, checks) -> None:
    st.subheader("Mandatory checks — status dashboard")
    st.caption(
        "Read-only status of the audit evidence, consistency checks and the server-side approval "
        "gate. Only the server gate decides whether the owner may approve; the other rows explain "
        "the evidence behind it and never override it."
    )
    marks = {
        "PASS": "✅",
        "FAIL": "❌",
        "UNVERIFIED": "⚠️",
        "NOT APPLICABLE": "➖",
    }
    if case.synthetic:
        st.caption(
            "SYNTHETIC TEST STATE — fixture checks are demonstrations only and are not evidence "
            "about the real Scenario B document."
        )
    for check in checks:
        with st.container(border=True):
            st.markdown(
                f"**{marks.get(check.status, '•')} {check.label} — {check.status}**"
            )
            st.caption(check.detail)
            if check.details:
                with st.expander(f"Evidence rows ({len(check.details)})", expanded=False):
                    for detail in check.details:
                        st.caption(detail)
    if not bundle.primary_mismatch and bundle.primary.source == "audit_trail":
        st.caption(
            f"Primary audit entry bound to this view: `{bundle.primary.entry_id}` · audit id "
            f"`{bundle.primary.audit_id}`"
            + (
                f" · audit group `{bundle.audit_group_id}`."
                if bundle.audit_group_id
                else "."
            )
        )


def _plan_call_target(arguments: dict) -> str:
    parts = []
    for key in ("project_key", "parent_page_id", "summary", "name", "title"):
        if arguments.get(key):
            parts.append(f"{key}={arguments[key]}")
    return _clip("; ".join(parts), 180)


def _plan_panel(case: WorkspaceCase, plan: PlanBinding) -> None:
    st.subheader("Jira/Notion dry-run plan — preliminary, bound to the final revision digest")
    st.caption(
        "The plan is read from the immutable primary audit input freeze. It is a dry-run plan only: "
        "no Jira, Notion or other external system is called, and no credentials are used."
    )
    rejected = (case.revision.revision_status or "").strip().upper() == "REJECTED"
    if rejected:
        st.error(
            "PLAN STATUS: NOT PREPARED / BLOCKED — this revision is REJECTED. No Jira/Notion "
            "provisioning plan is ready for a rejected revision. Any frozen dry-run plan shown "
            "below is audit-input evidence only; no external system has been called."
        )
    if not plan.available:
        st.error(
            "No Jira/Notion dry-run plan could be bound to the exact revision digest: "
            + (plan.error or "plan unavailable")
        )
        st.caption(f"Expected snapshot digest: `{case.snapshot_digest}`")
        return
    if plan.bound:
        if rejected:
            st.warning(
                f"BOUND (audit input evidence only) — frozen plan `{plan.label}` from freeze "
                f"entry `{plan.freeze_entry_id}` matches revision digest "
                f"`{case.snapshot_digest}`; it is not a provisioning-ready plan for this rejected "
                "revision."
            )
        else:
            st.success(
                f"BOUND — plan `{plan.label}` is frozen against the exact revision digest "
                f"`{case.snapshot_digest}`."
            )
    else:
        st.error(
            "NOT BOUND — the plan exists but its freeze could not be verified against this exact "
            "revision digest."
        )
        for item in plan.verification:
            st.caption(f"Binding check: {item}")
    st.markdown(
        f"**Freeze entry:** `{plan.freeze_entry_id}` · **audit id:** `{plan.audit_id}` · "
        f"**plan SHA-256:** `{plan.plan_sha256}` · **attempt authorization:** "
        f"`{plan.attempt_authorization_id or 'legacy / not recorded'}`"
    )
    st.markdown(f"**Exact revision snapshot digest:** `{plan.snapshot_digest or case.snapshot_digest}`")
    st.caption(f"Plan label: {plan.label}")
    environment = plan.plan.get("environment")
    st.markdown(
        f"**Environment:** {environment or 'not recorded'} · **dry_run:** "
        f"{plan.plan.get('dry_run')} · **live execution allowed:** "
        f"{plan.plan.get('live_execution_allowed')} · **external calls executed:** "
        f"{plan.plan.get('external_calls_executed')} · **owner authorisation required:** "
        f"{plan.plan.get('owner_authorisation_required')}"
    )
    if plan.summary:
        st.write(plan.summary)
    if plan.counts:
        st.markdown("**Plan counts**")
        st.json(plan.counts)
    if plan.verification:
        st.caption("Binding checks: " + "; ".join(plan.verification))
    calls = plan.calls
    with st.expander(f"Planned tool calls ({len(calls)}) — preview only, no execution", expanded=False):
        if not calls:
            st.info("The frozen plan contains no calls.")
        else:
            rows = [
                {
                    "Tool": str(call.get("tool") or ""),
                    "Target / arguments": _plan_call_target(call.get("arguments") or {}),
                    "Rationale": _clip(str(call.get("rationale") or ""), 200),
                }
                for call in calls
            ]
            st.dataframe(rows, hide_index=True, width="stretch")
    guardrails = plan.plan.get("dry_run_guardrails")
    if guardrails:
        with st.expander("Dry-run guardrails", expanded=False):
            st.json(guardrails)


def _run_option_label(run, *, contour_synthetic: bool) -> str:
    kind = "SYNTHETIC TEST STATE" if (contour_synthetic or run.synthetic) else "REAL SCENARIO B"
    return f"[{kind}] {run.title} · latest {run.latest_label}"


st.set_page_config(page_title=f"SOWSprint.ai — {PAGE_TITLE}", layout="wide")
st.markdown(_MOBILE_CSS, unsafe_allow_html=True)
render_sidebar(PAGE_TITLE)

config = get_workspace_config()
identity = current_identity()
session_token = current_session_token()

st.title(PAGE_TITLE)
# Compact, always-visible mode marker (Phase 5.17F UX).  Long storage, roles and technical
# limitation prose lives in the collapsed "About this Workspace" expander further below.
if config.synthetic:
    st.warning(
        "**SYNTHETIC TEST STATE** (mode: SYNTHETIC_TEST_STATE) — test fixture only; not a real "
        "approval, publication or legal opinion."
    )
else:
    st.info(
        "**REAL SCENARIO B REVIEW CONTOUR** (mode: real) — isolated read-only copy; no real human "
        "approval, publication or provisioning is recorded here."
    )

if identity is None:
    st.subheader("Sign in to review")
    render_sign_in(
        key="workspace_run_approval_login",
        intro=(
            "Sign in with the deployment's existing account configuration. No reviewer name is "
            "pre-filled and no identity is assumed. " + SIGNED_IN_NOTE
        ),
    )
    st.stop()

roles = parse_workspace_roles(identity.role)
role_summary = describe_account_roles(identity.role)
st.caption(f"Signed in as **{identity.label}** (account: {identity.username}).")
if not roles:
    st.error(
        "Your signed-in account has no Workspace role (Viewer, Reviewer, Approver or Provisioning "
        "Authorizer), so it cannot view documents, reports or decisions here. Ask the operator to "
        "configure the account role."
    )
    st.stop()

try:
    service = WorkspaceService(config)
    runs = service.runs()
except WorkspaceStoreError as exc:
    st.error(f"The configured Scenario B runs store is unavailable: {exc}")
    st.stop()

if not runs:
    st.info(
        "No Scenario B revision is available in the configured store. Point SOWSPRINT_WORKSPACE_* at "
        "an isolated workspace copy (see scripts/phase516d_workspace_setup.py) or the Scenario B store."
    )
    st.stop()

run_labels = {
    run.run_id: _run_option_label(run, contour_synthetic=config.synthetic) for run in runs
}
requested_run = str(st.query_params.get("run") or "").strip()
if requested_run in run_labels:
    st.session_state["workspace_run"] = requested_run
run_id = st.selectbox(
    "Run", list(run_labels), format_func=lambda value: run_labels[value], key="workspace_run"
)
case = service.case(run_id)
if case is None:
    st.info("This run has no saved revision to review.")
    st.stop()

audit_bundle = load_audit_bundle(config, case)
plan_binding = load_plan_binding(config, case, audit_bundle)
consolidated_findings = consolidate_findings(audit_bundle)
unique_findings = len(consolidated_findings)
document_consistency = None
if isinstance(case.revision.document, dict):
    try:
        document_consistency = _document_consistency(
            json.dumps(case.revision.document, ensure_ascii=False, sort_keys=True),
            case.revision_label,
            _contract_status_note(case),
        )
    except Exception:
        document_consistency = None
mandatory_checks = build_checks_dashboard(
    case, audit_bundle, document_consistency=document_consistency
)

focus = str(st.query_params.get("focus") or "").strip().lower()
show_consolidated = bool(st.session_state.get("workspace_show_consolidated")) or focus in {
    "findings",
    "consolidated-findings",
}
# UX-01: when the owner opens the consolidated findings, render the section at the top of the main
# content (before status/next-step/At a glance), bring its heading into the viewport on the same
# rerun, focus it, and offer a way back to the summary.  One click per shortcut, no second scroll.
if show_consolidated:
    st.session_state["workspace_show_consolidated"] = True
    with st.container(border=True, key="workspace_findings_top"):
        if st.button("Close consolidated findings", key="workspace_close_consolidated"):
            st.session_state["workspace_show_consolidated"] = False
            if "focus" in st.query_params:
                del st.query_params["focus"]
            st.rerun()
        _consolidated_findings_panel(audit_bundle, consolidated_findings)
    _focus_consolidated_findings()

# First-screen reading order (Phase 5.17F UX): document status, findings and the next available
# action come before the technical details, before the long storage/roles prose and before the
# full SOW (which remains the last tab).
st.subheader(_case_headline(case, unique_findings))
_next_step_panel(case, unique_findings)
_at_a_glance_panel(case, unique_findings, consolidated_findings, audit_bundle)

with st.expander(
    "About this Workspace — storage, roles and technical limitations", expanded=False
):
    st.caption(
        "Scenario B isolated stores only: revisions, clarifications and audit trail are read-only; "
        "review decisions and provisioning confirmations are separate local ledgers."
    )
    st.caption(
        "Workspace roles: "
        + (", ".join(role_summary.roles) if role_summary.roles else "none")
        + " · permissions: "
        + (", ".join(role_summary.permissions) if role_summary.permissions else "none")
    )
    if config.synthetic:
        st.caption(
            "**SYNTHETIC TEST STATE** — this Workspace is an isolated demonstration with synthetic "
            "test states. Nothing shown or recorded here is a real human approval, publication, "
            "provisioning or legal opinion for the Scenario B document."
        )
    else:
        st.caption(
            "**REAL SCENARIO B REVIEW CONTOUR** — an isolated read-only copy of the current real "
            "Scenario B runs, clarifications and audit trail. No synthetic fixtures live in this "
            "store. No real human approval, publication or provisioning is recorded here."
        )
    st.caption(
        "Technical limitations: automated findings assist human review; conflict detection is "
        "experimental and may miss incompatible requirements. Audit execution and document "
        "quality are separate results. This Workspace calls no Jira, Notion, Film, verifier or "
        "external system; approval and provisioning are separate local records."
    )

review_tab, audits_tab, findings_tab, checks_tab, history_tab, sow_tab = st.tabs(
    [
        "Review & decision",
        "Three audits",
        "Consolidated findings",
        "Checks & dry-run plan",
        "Revision history & diffs",
        "Full SOW",
    ]
)
with review_tab:
    _stale_decisions(case)
    _status_card(case)
    _attempt_history_panel(case, audit_bundle, compact=True)
    # Mobile reading order (390 px): open questions, findings and the human decision come
    # before the long gate/download sections and before the Full SOW tab (now last).
    _clarifications_panel(service, case)
    _findings_panel(case, unique_findings)
    _decision_panel(service, case, identity.username, identity.role, session_token)
    _gate_panel(case)
    _backend_columns(case, unique_findings)
    _audit_separation_banner(case, audit_bundle)
    _publication_panel(config, run_id, case)
    _downloads_panel(case)
    _provisioning_panel(service, case, identity.username, identity.role, session_token)
with audits_tab:
    _audits_panel(audit_bundle, case)
with findings_tab:
    _consolidated_findings_panel(audit_bundle, consolidated_findings)
    _attempt_finalization_panels(case, unique_findings)
with checks_tab:
    _checks_panel(case, audit_bundle, mandatory_checks)
    st.divider()
    _plan_panel(case, plan_binding)
with history_tab:
    _history_panel(service, case, audit_bundle, unique_findings)
with sow_tab:
    _full_sow_panel(case)
