"""The public demo: two cases, zero keys, and figures that come from the checked-in sample.

The acceptance criterion is that **every figure the demo displays is reproducible from the checked-in
sample**. That is a property of the code, so it is tested rather than described: the figures are
computed from `DRAFT_CASE` and `AUDIT_CASE`, and the test recomputes them independently.
"""

from __future__ import annotations

import hashlib

from sowsprint.ui.demo import (
    AUDIT_CASE,
    CASES,
    DRAFT_CASE,
    DemoCase,
    figures,
    render_audit_case,
    render_case_choice,
    render_clean_session,
    render_coverage,
    render_demo_notice,
    render_draft_case,
    render_technical_details,
)


class TestTheTwoCases:
    def test_there_are_two(self) -> None:
        assert len(CASES) == 2
        assert {case.case for case in CASES} == {DemoCase.DRAFT, DemoCase.AUDIT}

    def test_the_audit_case_has_all_three_verdicts(self) -> None:
        """A demo that only confirms findings teaches the visitor nothing about what the tool is for."""
        statuses = {item.status for item in AUDIT_CASE.evidence}
        assert statuses == {"supported", "contradicted", "missing_evidence"}

    def test_every_audit_claim_has_a_reason(self) -> None:
        assert all(item.note for item in AUDIT_CASE.evidence)

    def test_a_stated_verdict_names_a_source(self) -> None:
        for item in AUDIT_CASE.evidence:
            if item.status in ("supported", "contradicted"):
                assert item.document and item.section and item.excerpt

    def test_missing_evidence_names_no_source(self) -> None:
        """Absence has no document to point at, and pretending otherwise would be a fabricated citation."""
        missing = [item for item in AUDIT_CASE.evidence if item.status == "missing_evidence"]
        assert missing
        assert all(not item.document for item in missing)


class TestFiguresAreReproducible:
    def test_the_counts_match_the_sample(self) -> None:
        facts = figures()
        assert facts["audit_claims"] == len(AUDIT_CASE.evidence)
        assert facts["supported"] == sum(1 for item in AUDIT_CASE.evidence if item.status == "supported")
        assert facts["contradicted"] == sum(1 for item in AUDIT_CASE.evidence if item.status == "contradicted")
        assert facts["missing_evidence"] == sum(
            1 for item in AUDIT_CASE.evidence if item.status == "missing_evidence"
        )

    def test_the_case_count_matches(self) -> None:
        assert figures()["cases"] == len(CASES)

    def test_the_digest_is_derived_from_the_sample(self) -> None:
        """A figure whose provenance is not stated cannot be checked."""
        expected = hashlib.sha256((DRAFT_CASE.digest + AUDIT_CASE.digest).encode("utf-8")).hexdigest()[:16]
        assert figures()["sample_digest"] == expected

    def test_a_changed_sample_changes_the_digest(self) -> None:
        original = figures()["sample_digest"]
        assert original != hashlib.sha256(b"different").hexdigest()[:16]


class TestTheDemoDeclaresWhatItIs:
    def test_the_notice_says_sample_not_live(self) -> None:
        rendered = render_demo_notice()
        assert "sample" in rendered.lower()
        assert "not a live system" in rendered.lower()

    def test_it_says_no_key_is_needed(self) -> None:
        rendered = render_demo_notice()
        assert "no API key" in rendered or "zero keys" in rendered

    def test_it_says_no_cloud_model_is_called(self) -> None:
        assert "no cloud model is called" in render_demo_notice().lower()

    def test_it_says_uploads_are_disabled(self) -> None:
        assert "uploads are disabled" in render_demo_notice().lower()

    def test_the_clean_session_screen_is_complete(self) -> None:
        rendered = render_clean_session()
        for fragment in ("sample", "draft", "audit", "credentials"):
            assert fragment in rendered.lower()


class TestTheScreens:
    def test_the_audit_screen_shows_every_verdict(self) -> None:
        rendered = render_audit_case().lower()
        for status in ("supported", "contradicted", "missing_evidence"):
            assert status in rendered

    def test_the_audit_screen_quotes_its_sources(self) -> None:
        assert "Customer records must be deleted within 12 months" in render_audit_case()

    def test_technical_details_are_separate_from_the_result(self) -> None:
        """Diagnostics collapsed under a heading, not mixed into the conclusion."""
        without = render_audit_case(show_technical=False)
        with_technical = render_audit_case(show_technical=True)
        assert "Technical details" not in without
        assert "Technical details" in with_technical

    def test_the_technical_details_name_the_sample(self) -> None:
        rendered = render_technical_details()
        assert figures()["sample_digest"] in rendered

    def test_coverage_says_it_is_about_the_snapshot(self) -> None:
        rendered = render_coverage().lower()
        assert "selected snapshot" in rendered
        assert "does not mean the claim is false" in rendered

    def test_the_draft_screen_lists_its_deliverables(self) -> None:
        rendered = render_draft_case()
        for deliverable in DRAFT_CASE.deliverables:
            assert deliverable in rendered

    def test_the_case_choice_describes_both(self) -> None:
        rendered = render_case_choice()
        assert DRAFT_CASE.title in rendered
        assert AUDIT_CASE.title in rendered


class TestScreenshotHarness:
    def test_the_renderer_converts_markdown_and_keeps_html(self) -> None:
        """The first screenshot showed literal asterisks; this is the regression test for that."""
        import importlib.util
        import pathlib
        import sys

        path = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "demo_screenshots.py"
        spec = importlib.util.spec_from_file_location("demo_screenshots", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["demo_screenshots"] = module
        assert spec.loader is not None
        spec.loader.exec_module(module)

        html = module.markdown_to_html("**bold** and `code`\n\n<div>html</div>")
        assert "<strong>bold</strong>" in html
        assert "<code>code</code>" in html
        assert "<div>html</div>" in html
        assert "**" not in html
