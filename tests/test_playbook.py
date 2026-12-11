"""Negotiation playbooks: a position per clause, fallbacks cited from the corpus, and gaps that speak.

The three "done when" conditions are the sections below. The property that matters most is that a
fallback is **retrieved rather than written**: generated fallback language reads plausibly and is
untraceable, which is the failure mode of every playbook nobody can check.
"""

from __future__ import annotations

import json

import pytest

from sowsprint.models import SOWClause, SOWDocument
from sowsprint.playbook import Negotiability, build


def _sow(clauses: list[SOWClause]) -> SOWDocument:
    return SOWDocument(
        title="Payments integration",
        client_name="Customer",
        vendor_name="Supplier",
        revision=1,
        clauses=clauses,
    )


HARD = SOWClause(
    number="4.2",
    heading="Records retention",
    body="Customer records must be deleted within 12 months after contract termination.",
)
SOFT = SOWClause(
    number="7.2",
    heading="Notice period",
    body="Either party may terminate for convenience on 30 days written notice.",
)


@pytest.fixture()
def playbook():
    return build(_sow([HARD, SOFT]))


class TestEveryClauseHasAnEntry:
    def test_one_entry_per_clause(self) -> None:
        playbook = build(_sow([HARD, SOFT]))
        assert len(playbook.entries) == 2
        assert [entry.clause_number for entry in playbook.entries] == ["4.2", "7.2"]

    def test_an_entry_without_a_fallback_says_why(self, playbook) -> None:
        """A gap is a decision for a person, not an omission."""
        for entry in playbook.missing():
            assert entry.reason

    def test_coverage_is_reported(self, playbook) -> None:
        assert 0.0 <= playbook.coverage <= 1.0

    def test_missing_lists_the_uncovered_entries(self, playbook) -> None:
        assert all(not entry.has_fallback for entry in playbook.missing())


class TestFallbacksAreCitedNotInvented:
    def test_a_fallback_carries_its_citation(self, playbook) -> None:
        for entry in playbook.entries:
            if entry.has_fallback:
                assert entry.fallback_citations
                assert "§" in entry.fallback_citations[0]

    def test_the_fallback_is_not_the_preferred_text(self, playbook) -> None:
        """A fallback that restates the preferred position is not a concession."""
        for entry in playbook.entries:
            if entry.has_fallback:
                assert entry.fallback.strip() != entry.preferred.strip()

    def test_a_numeric_clause_gets_no_fallback_rather_than_a_hard_one(self, playbook) -> None:
        """A hard obligation quoted back is the position we already hold, not a fallback."""
        retention = next(entry for entry in playbook.entries if entry.clause_number == "4.2")
        assert retention.negotiability is Negotiability.NON_NEGOTIABLE
        assert not retention.has_fallback
        assert retention.reason

    def test_a_permissive_clause_gets_a_fallback(self, playbook) -> None:
        notice = next(entry for entry in playbook.entries if entry.clause_number == "7.2")
        assert notice.has_fallback
        assert notice.fallback_citations


class TestNegotiability:
    def test_an_unconditional_obligation_is_non_negotiable(self, playbook) -> None:
        retention = next(entry for entry in playbook.entries if entry.clause_number == "4.2")
        assert retention.negotiability is Negotiability.NON_NEGOTIABLE

    def test_a_permissive_clause_is_negotiable(self, playbook) -> None:
        notice = next(entry for entry in playbook.entries if entry.clause_number == "7.2")
        assert notice.negotiability is Negotiability.NEGOTIABLE

    def test_non_negotiable_entries_may_not_be_conceded(self) -> None:
        assert not Negotiability.NON_NEGOTIABLE.may_concede
        assert Negotiability.NEGOTIABLE.may_concede

    def test_the_non_negotiable_list_is_exposed(self, playbook) -> None:
        assert all(entry.negotiability is Negotiability.NON_NEGOTIABLE for entry in playbook.non_negotiable())


class TestTheEscalationTrigger:
    def test_every_entry_names_a_trigger(self, playbook) -> None:
        """A fallback without an escalation trigger is an invitation to concede past the line."""
        assert all(entry.escalation_trigger for entry in playbook.entries)

    def test_a_non_negotiable_entry_requires_sign_off(self, playbook) -> None:
        retention = next(entry for entry in playbook.entries if entry.clause_number == "4.2")
        assert "sign-off" in retention.escalation_trigger

    def test_a_fallback_entry_names_the_boundary(self, playbook) -> None:
        notice = next(entry for entry in playbook.entries if entry.clause_number == "7.2")
        assert "escalate" in notice.escalation_trigger.lower()


class TestTheExportedArtefact:
    def test_the_json_carries_every_field(self, playbook) -> None:
        payload = json.loads(playbook.as_json())
        for field in ("title", "jurisdiction", "coverage", "clauses", "limitations"):
            assert field in payload

    def test_every_clause_record_has_the_four_fields(self, playbook) -> None:
        payload = json.loads(playbook.as_json())
        for clause in payload["clauses"]:
            for field in ("preferred", "negotiability", "fallback_citations", "escalation_trigger"):
                assert field in clause

    def test_the_markdown_states_coverage(self, playbook) -> None:
        assert "clauses covered" in playbook.as_markdown()

    def test_the_markdown_quotes_the_fallback_with_its_citation(self, playbook) -> None:
        rendered = playbook.as_markdown()
        assert "Fallback language, by citation" in rendered
        assert "Citations:" in rendered

    def test_it_says_a_gap_is_a_decision(self, playbook) -> None:
        assert "gap is a decision" in " ".join(playbook.limitations)

    def test_it_says_the_fallback_is_not_written_for_the_engagement(self, playbook) -> None:
        assert "not written for this engagement" in " ".join(playbook.limitations)

    def test_it_says_it_is_not_legal_advice(self, playbook) -> None:
        assert "not advice" in " ".join(playbook.limitations)


class TestItExportsAlongsideTheSow:
    def test_the_bundle_writes_both_playbook_kinds(self) -> None:
        from sowsprint.export.bundle import render_deliverables

        references = render_deliverables(
            session_id="session",
            run_id="playbook-export-test",
            scope=None,
            blueprint=None,
            sow=_sow([SOFT]).model_dump(mode="json"),
            critique=None,
            integrations=None,
            cost=None,
            kinds={"playbook_markdown", "playbook_json"},
        )
        kinds = {reference["kind"] for reference in references}
        assert kinds == {"playbook_markdown", "playbook_json"}

    def test_the_kinds_are_registered(self) -> None:
        from sowsprint.models import ARTIFACT_KINDS

        assert "playbook_json" in ARTIFACT_KINDS
        assert "playbook_markdown" in ARTIFACT_KINDS
