"""The knowledge base screen: a list that shows attention first, and confirmations with substance.

The one screen that matters most for safety is the delete confirmation. "Are you sure?" tells the
reader nothing; a screen that names the impact, the affected reviews and the required role does.
"""

from __future__ import annotations

from sowsprint.ui.knowledge import (
    STEPS,
    WRITE_ROLES,
    DeleteConfirmation,
    UploadStep,
    render_document_table,
    render_failed_job,
    render_public_demo_block,
    render_source_preview,
    render_states,
    render_upload_wizard,
    state_chip,
)

ROW = {
    "document_id": "DEMO-FIN-doc-001",
    "filename": "retention.md",
    "source_type": "policy",
    "version": 2,
    "jurisdiction": "EU",
    "owner_id": "anna",
    "state": "ready",
    "last_indexed": "2026-12-10T10:00:00Z",
    "scope": "acme/DEMO-FIN",
    "effective_from": "2026-01-01",
    "effective_to": "",
}


class TestTheList:
    def test_it_names_every_field_the_issue_asks_for(self) -> None:
        rendered = render_document_table([ROW])
        for field in ("retention.md", "policy", "2", "EU", "anna", "acme/DEMO-FIN"):
            assert field in rendered

    def test_an_empty_corpus_explains_what_to_do(self) -> None:
        rendered = render_document_table([])
        assert "No sources yet" in rendered
        assert "Upload" in rendered

    def test_a_failed_row_is_marked(self) -> None:
        rendered = render_document_table([{**ROW, "state": "failed", "last_indexed": ""}])
        assert "failed" in rendered

    def test_an_unescaped_filename_cannot_inject_markup(self) -> None:
        rendered = render_document_table([{**ROW, "filename": "<script>x</script>"}])
        assert "<script>" not in rendered


class TestTheStates:
    def test_all_four_states_are_explained(self) -> None:
        """The chip label is capitalised, so the check is case-insensitive."""
        rendered = render_states().lower()
        for state in ("ready", "pending", "failed", "retired"):
            assert state in rendered

    def test_a_chip_renders_each_state(self) -> None:
        for state in ("ready", "pending", "failed", "retired"):
            assert "span" in state_chip(state)


class TestTheWizard:
    def test_the_steps_are_in_order(self) -> None:
        assert [step.index for step in STEPS] == list(range(len(STEPS)))

    def test_the_describe_step_says_nothing_is_defaulted(self) -> None:
        rendered = render_upload_wizard(UploadStep.DESCRIBE)
        assert "required" in rendered.lower()
        assert "not defaulted" in rendered.lower()

    def test_the_preview_step_warns_about_parsing(self) -> None:
        assert "parsed wrongly" in render_upload_wizard(UploadStep.PREVIEW)


class TestTheDeleteConfirmation:
    def test_a_role_without_write_access_is_refused(self) -> None:
        confirmation = DeleteConfirmation("d", "f.md", "viewer", "removes 1 vector")
        rendered = confirmation.render()
        assert "Not permitted" in rendered
        assert "viewer" in rendered

    def test_a_write_role_sees_the_impact(self) -> None:
        confirmation = DeleteConfirmation("d", "f.md", "corpus-owner", "removes 3 vectors, 1 blob")
        rendered = confirmation.render()
        assert "removes 3 vectors" in rendered
        assert "cannot be undone" in rendered

    def test_it_names_the_reviews_that_cited_the_source(self) -> None:
        confirmation = DeleteConfirmation("d", "f.md", "corpus-owner", "removes 1", ("run-1", "run-2"))
        rendered = confirmation.render()
        assert "run-1" in rendered and "run-2" in rendered

    def test_it_says_when_nothing_cites_the_source(self) -> None:
        confirmation = DeleteConfirmation("d", "f.md", "corpus-owner", "removes 1")
        assert "No recorded review cites it" in confirmation.render()

    def test_the_roles_that_may_write_are_named(self) -> None:
        assert frozenset({"corpus-owner", "corpus-admin"}) == WRITE_ROLES


class TestThePreview:
    def test_it_shows_the_metadata_and_the_quote(self) -> None:
        rendered = render_source_preview({**ROW, "quote": "Records are deleted within 12 months."})
        assert "retention.md" in rendered
        assert "Records are deleted within 12 months." in rendered
        assert "EU" in rendered


class TestThePublicDemo:
    def test_upload_is_disabled_with_a_reason(self) -> None:
        rendered = render_public_demo_block()
        assert "disabled" in rendered.lower()
        assert "synthetic" in rendered.lower()


class TestFailedJobs:
    def test_a_failure_offers_a_retry(self) -> None:
        rendered = render_failed_job({"filename": "policy.md", "note": "parse error"})
        assert "failed to index" in rendered
        assert "Retrying is safe" in rendered
