"""Atomic claims: what the text obliges, who owes it, and what the text is missing.

The property that matters most is the last one. A system that extracts only what is written says
nothing about a contract with no liability cap, and **silence reads as approval**. So a missing
element is a claim about the absence, marked as such — never a fabricated fact.

The second property is determinism. A verifier whose inputs shift between runs cannot be trusted
even when it is right, because nobody can tell which run was right.
"""

from __future__ import annotations

import pathlib

from sowsprint.rag.claims import (
    Claim,
    EvidenceClass,
    Modality,
    absence_claims,
    extract_claims,
    extract_from_chunks,
    stability_report,
)

OBLIGATION = "The Supplier shall process Personal Data only on documented instructions from the Client."
PAYMENT = "The Client shall pay EUR 120,000 within 30 days of each invoice."
PERMISSION = "Either party may terminate on 60 days written notice."
CONDITIONAL = (
    "The Supplier shall notify the Client within 48 hours of a breach, provided that the Client "
    "has given prior written consent."
)


def _one(text: str) -> Claim:
    claims = extract_claims(text, chunk_id="c1")
    assert claims, f"no claim extracted from {text!r}"
    return claims[0]


class TestActorActionObject:
    def test_an_obligation_yields_all_three(self) -> None:
        claim = _one(OBLIGATION)
        assert claim.actor == "Supplier"
        assert "process" in claim.action
        assert "Personal Data" in claim.obj

    def test_the_article_is_not_part_of_the_actor(self) -> None:
        """\"The Supplier\" and \"Supplier\" are the same party; a comparison must not distinguish."""
        assert not _one(OBLIGATION).actor.startswith("The")

    def test_a_permission_is_not_a_mandate(self) -> None:
        claim = _one(PERMISSION)
        assert claim.modality is Modality.PERMITTED
        assert claim.actor == "Either party"


class TestModality:
    def test_shall_is_mandatory(self) -> None:
        assert _one(PAYMENT).modality is Modality.MANDATORY

    def test_a_conditional_obligation_is_conditional(self) -> None:
        claim = _one(CONDITIONAL)
        assert claim.modality is Modality.CONDITIONAL

    def test_the_condition_is_kept_verbatim(self) -> None:
        claim = _one(CONDITIONAL)
        assert claim.conditions
        assert "prior written consent" in claim.conditions[0]

    def test_should_is_recommended(self) -> None:
        claim = _one("The Supplier should retain records for 6 years.")
        assert claim.modality is Modality.RECOMMENDED


class TestAbsenceBecomesAClaim:
    def test_an_obligation_with_no_object_is_marked_missing(self) -> None:
        """"The Supplier shall comply" obliges nothing testable, and saying so is the point."""
        claim = _one("The Supplier shall comply.")
        assert claim.evidence_class is EvidenceClass.MISSING
        assert claim.missing
        assert not claim.complete
        assert not claim.checkable

    def test_a_missing_object_is_named(self) -> None:
        assert "object" in _one("The Supplier shall comply.").missing

    def test_an_assumption_is_not_a_fact(self) -> None:
        claim = _one("It is assumed that the Client holds all necessary licences.")
        assert claim.evidence_class is EvidenceClass.ASSUMPTION

    def test_expected_elements_that_are_absent_become_claims(self) -> None:
        """A contract with no liability cap must produce a claim about the absence."""
        claims = absence_claims("c1", ["limitation of liability", "governing law"], "payment terms only")
        assert len(claims) == 2
        assert all(claim.evidence_class is EvidenceClass.MISSING for claim in claims)
        assert {claim.missing for claim in claims} == {"limitation of liability", "governing law"}

    def test_a_present_element_produces_no_claim(self) -> None:
        claims = absence_claims("c1", ["governing law"], "governing law: Ireland")
        assert claims == []


class TestTraceability:
    def test_every_claim_points_at_its_span(self) -> None:
        claim = _one(OBLIGATION)
        assert claim.start < claim.end
        assert claim.source_text
        assert claim.source_text in OBLIGATION

    def test_the_source_text_is_verbatim_never_a_paraphrase(self) -> None:
        claim = _one(PAYMENT)
        assert claim.source_text in PAYMENT

    def test_a_claim_id_is_stable_across_runs(self) -> None:
        first = extract_claims(OBLIGATION, chunk_id="c1")
        second = extract_claims(OBLIGATION, chunk_id="c1")
        assert [c.claim_id for c in first] == [c.claim_id for c in second]

    def test_the_same_text_in_another_chunk_is_another_claim(self) -> None:
        first = extract_claims(OBLIGATION, chunk_id="c1")[0]
        second = extract_claims(OBLIGATION, chunk_id="c2")[0]
        assert first.claim_id != second.claim_id


class TestSplitting:
    def test_one_clause_with_two_obligations_yields_two_claims(self) -> None:
        text = (
            "The Supplier shall process Personal Data on documented instructions. "
            "The Supplier shall notify the Client within 48 hours of a breach."
        )
        claims = extract_claims(text, chunk_id="c1")
        assert len(claims) == 2
        assert {claim.actor for claim in claims} == {"Supplier"}

    def test_a_clause_with_no_modal_yields_no_claim(self) -> None:
        """A statement of fact imposes nothing; inventing an obligation from it would be worse
        than missing one."""
        assert extract_claims("Personal Data means any information about a person.", chunk_id="c1") == []

    def test_empty_text_yields_nothing(self) -> None:
        assert extract_claims("", chunk_id="c1") == []


class TestStability:
    def test_two_runs_are_identical(self) -> None:
        """The specification asks for 95%; the rules are deterministic so it should be 100%."""
        corpus = [OBLIGATION, PAYMENT, PERMISSION, CONDITIONAL]
        first = [claim for text in corpus for claim in extract_claims(text, chunk_id="c1")]
        second = [claim for text in corpus for claim in extract_claims(text, chunk_id="c1")]
        report = stability_report(first, second)
        assert report["stability"] == 1.0

    def test_a_changed_extraction_is_reported_not_hidden(self) -> None:
        first = extract_claims(OBLIGATION, chunk_id="c1")
        second = extract_claims(PAYMENT, chunk_id="c1")
        report = stability_report(first, second)
        assert report["stability"] < 1.0


class TestChunkIntegration:
    def test_claims_carry_the_chunk_roles(self) -> None:
        class FakeChunk:
            chunk_id = "c9"
            text = OBLIGATION
            roles = ("obligation",)

        claims = extract_from_chunks([FakeChunk()])
        assert claims[0].roles == ("obligation",)

    def test_extraction_preserves_chunk_order(self) -> None:
        class FakeChunk:
            def __init__(self, chunk_id: str, text: str) -> None:
                self.chunk_id = chunk_id
                self.text = text
                self.roles = ()

        claims = extract_from_chunks(
            [FakeChunk("a", OBLIGATION), FakeChunk("b", PAYMENT)]
        )
        assert [claim.chunk_id for claim in claims] == ["a", "b"]


class TestNotAModel:
    def test_no_network_client_is_reachable_from_this_module(self) -> None:
        """Extraction is by rule; a model step would have to be added deliberately."""
        import sys

        module = sys.modules["sowsprint.rag.claims"]
        source = pathlib.Path(module.__file__).read_text(encoding="utf-8")
        for forbidden in ("openai", "anthropic", "requests.post", "httpx"):
            assert forbidden not in source.lower().replace("openai's", "")

    def test_a_badly_formed_clause_does_not_raise(self) -> None:
        for text in ("shall", "shall .", "...", "The shall the"):
            extract_claims(text, chunk_id="c1")
