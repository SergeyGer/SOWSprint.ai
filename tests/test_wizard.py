"""The guided flow: two journeys, four stages, and the state that must not read as success.

Three properties carry the acceptance criteria:

* **no slash command is needed** — each journey is a button, and its first step is a prompt rather
  than a syntax to remember;
* **the settings that change the answer are visible before the run** — a wrong jurisdiction must be
  a decision one can still change, not something discovered in the output;
* **the no-evidence state is clearly worded** — and worded as *not* meaning the claim is fine.
"""

from __future__ import annotations

from sowsprint.agents.graph import describe_graph
from sowsprint.ui.findings import (
    NO_EVIDENCE_NOTE,
    EvidenceView,
    FindingView,
    render_findings,
    render_no_evidence_state,
    render_verdict_banner,
)
from sowsprint.ui.stages import (
    NODE_STAGE,
    STAGES,
    Stage,
    is_progress,
    progress_for,
    render_progress,
    stage_for,
)
from sowsprint.ui.wizard import (
    STEPS,
    Journey,
    Step,
    WizardState,
    render_audit_limits,
    render_input_prompt,
    render_journey_choice,
    render_no_document_state,
    render_result_tabs,
    render_sources_review,
    render_step_indicator,
)


class TestStagesAreTotal:
    def test_every_graph_node_has_a_reader_facing_stage(self) -> None:
        """A node the interface cannot name is a node that shows as nothing."""
        missing = [node for node in describe_graph()["nodes"] if node not in NODE_STAGE]
        assert not missing

    def test_no_stage_exposes_an_internal_name(self) -> None:
        for stage in STAGES:
            assert stage.label[0].isupper()
            assert "_" not in stage.label

    def test_the_reader_sees_four_stages_not_nine_agents(self) -> None:
        labels = {stage_for(node).label for node in describe_graph()["nodes"]}
        assert len(labels) <= 5

    def test_an_unknown_node_is_work_in_progress_not_ready(self) -> None:
        """Guessing "ready" for an unmapped node would tell the reader the run finished."""
        assert stage_for("some_future_node") is not Stage.READY


class TestProgress:
    def test_the_stage_list_shows_where_the_reader_is(self) -> None:
        rendered = render_progress(progress_for("architect"))
        assert "Drafting" in rendered

    def test_a_waiting_for_input_stage_says_who_is_waiting(self) -> None:
        """"Needs your input" is not progress: the pipeline is waiting for a person."""
        rendered = render_progress(progress_for("clarify"))
        assert "Needs your input" in rendered

    def test_the_repair_loop_is_not_hidden(self) -> None:
        view = progress_for("legal", attempt=2, repairing=True)
        assert "revising" in view.text
        assert "2" in view.text

    def test_going_back_is_allowed_and_reported(self) -> None:
        """The repair loop genuinely goes back; a bar that pretends otherwise lies."""
        assert is_progress(Stage.CHECKING, Stage.DRAFTING) is False
        assert is_progress(Stage.READING, Stage.DRAFTING) is True

    def test_waiting_for_input_is_never_a_step_backwards(self) -> None:
        assert is_progress(Stage.DRAFTING, Stage.ASKING) is True
        assert is_progress(Stage.ASKING, Stage.DRAFTING) is True


class TestJourneysNeedNoSyntax:
    def test_both_journeys_are_offered(self) -> None:
        rendered = render_journey_choice()
        assert "Write a statement of work" in rendered
        assert "Check an existing contract" in rendered

    def test_the_choice_says_no_commands_are_needed(self) -> None:
        assert "command" in render_journey_choice().lower()

    def test_the_input_step_is_worded_for_the_journey(self) -> None:
        draft = render_input_prompt(WizardState(journey=Journey.DRAFT))
        audit = render_input_prompt(WizardState(journey=Journey.AUDIT))
        assert "upload" not in draft.lower() or "dictate" in draft.lower()
        assert "upload" in audit.lower()

    def test_an_audit_says_what_it_will_not_do_at_the_point_of_choice(self) -> None:
        rendered = render_audit_limits()
        for phrase in ("not edit", "not generate", "not provision"):
            assert phrase in rendered.lower()

    def test_every_step_has_a_label_without_an_underscore(self) -> None:
        for step in STEPS:
            assert "_" not in step.label


class TestSettingsAreVisibleBeforeTheRun:
    def test_jurisdiction_corpus_and_mode_are_shown(self) -> None:
        rendered = render_sources_review(WizardState(jurisdiction="US", corpus="customer", mode="live"))
        assert "US" in rendered
        assert "Customer corpus" in rendered
        assert "live" in rendered

    def test_a_dry_run_says_nothing_is_provisioned(self) -> None:
        assert "nothing provisioned" in render_sources_review(WizardState(mode="dry_run"))

    def test_advanced_settings_are_collapsed_not_absent(self) -> None:
        rendered = render_sources_review(WizardState())
        assert "Settings" in rendered

    def test_the_step_indicator_shows_all_four(self) -> None:
        rendered = render_step_indicator(Step.RUN)
        for step in STEPS:
            assert step.label in rendered


class TestResultShape:
    def test_an_audit_has_no_delivery_plan(self) -> None:
        rendered = render_result_tabs(journey=Journey.AUDIT)
        assert "Delivery plan" not in rendered

    def test_a_draft_does(self) -> None:
        assert "Delivery plan" in render_result_tabs(journey=Journey.DRAFT)

    def test_the_absence_of_a_plan_is_explained(self) -> None:
        assert "no delivery plan" in render_result_tabs(journey=Journey.AUDIT).lower()

    def test_an_audit_with_no_document_says_so(self) -> None:
        assert "no document" in render_no_document_state().lower()


class TestNoEvidenceState:
    def test_no_evidence_is_a_finding_not_silence(self) -> None:
        finding = FindingView("c1", "obligation", "blocking", "no support", status="missing_evidence")
        rendered = render_findings([finding])
        assert "No evidence found" in rendered

    def test_the_wording_refuses_to_imply_the_claim_is_fine(self) -> None:
        """The whole reason this state needs its own wording."""
        assert "not presumed correct" in NO_EVIDENCE_NOTE

    def test_it_is_reachable_on_its_own(self) -> None:
        assert "No evidence found" in render_no_evidence_state()

    def test_a_supported_finding_quotes_its_evidence(self) -> None:
        finding = FindingView(
            "c2",
            "obligation",
            "blocking",
            "different period",
            status="contradicted",
            evidence=(EvidenceView("e1", "Clause 4", "The Client shall pay within 60 days.", 0.82),),
        )
        rendered = render_findings([finding])
        assert "The Client shall pay within 60 days." in rendered
        assert "Clause 4" in rendered

    def test_an_outdated_passage_is_marked(self) -> None:
        finding = FindingView(
            "c3",
            "obligation",
            "advisory",
            "x",
            status="supported",
            evidence=(EvidenceView("e2", "Clause 9", "text", current=False, note="version 1"),),
        )
        rendered = render_findings([finding])
        assert "outdated version" in rendered

    def test_findings_are_ordered_worst_first(self) -> None:
        findings = [
            FindingView("c1", "a", "advisory", "minor", status="supported"),
            FindingView("c2", "b", "blocking", "severe", status="contradicted"),
        ]
        rendered = render_findings(findings)
        assert rendered.index("contradicted") < rendered.index("supported")

    def test_a_clean_result_says_so_without_overclaiming(self) -> None:
        rendered = render_verdict_banner(passed=True)
        assert "nothing blocking" in rendered

    def test_a_failed_result_counts_what_failed(self) -> None:
        rendered = render_verdict_banner(passed=False, blocking=2, unsupported=1)
        assert "2 blocking" in rendered
        assert "1 without evidence" in rendered
