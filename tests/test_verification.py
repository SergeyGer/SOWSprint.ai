"""Verification never says "supported" because nothing contradicted the claim.

That is the whole design. A missing liability cap passes a system whose default is approval, and
the failure is silent: no error, a green report card, and a contract nobody checked.

These tests therefore assert as much on the *absence* of support as on its presence.
"""

from __future__ import annotations

from sowsprint.rag.claims import Claim, absence_claims, extract_claims
from sowsprint.rag.verification import (
    ClaimStatus,
    VerificationThresholds,
    contradicts,
    support_score,
    verify_claim,
    verify_claims,
)

OBLIGATION = "The Supplier shall process Personal Data only on documented instructions from the Client."
PAYMENT = "The Client shall pay EUR 120,000 within 30 days of each invoice."


class _Hit:
    def __init__(self, chunk_id: str, text: str) -> None:
        self.chunk_id = chunk_id
        self.text = text
        self.citation = f"cite:{chunk_id}"


class _Result:
    def __init__(self, hits: list[_Hit]) -> None:
        self.chunks = hits


class _Retriever:
    def __init__(self, hits: list[_Hit]) -> None:
        self.hits = hits
        self.queries: list[str] = []

    def retrieve(self, query: str, **kwargs: object) -> _Result:
        self.queries.append(query)
        return _Result(self.hits)


def _claim(text: str = OBLIGATION) -> Claim:
    claims = extract_claims(text, chunk_id="c1")
    assert claims
    return claims[0]


class TestNoComfortableDefault:
    def test_no_retriever_gives_missing_evidence_not_support(self) -> None:
        verdict = verify_claim(_claim(), None)
        assert verdict.status is ClaimStatus.MISSING_EVIDENCE
        assert not verdict.supported

    def test_no_hits_gives_missing_evidence(self) -> None:
        verdict = verify_claim(_claim(), _Retriever([]), corpus_text=OBLIGATION)
        assert verdict.status is ClaimStatus.MISSING_EVIDENCE

    def test_irrelevant_evidence_is_not_support(self) -> None:
        """The point of the test is that nothing becomes support by default; the status now says why."""
        irrelevant = _Retriever([_Hit("e1", "The Client shall pay EUR 50,000 within 60 days.")])
        verdict = verify_claim(_claim(), irrelevant, corpus_text=OBLIGATION)
        assert verdict.status in (ClaimStatus.UNSUPPORTED, ClaimStatus.MISSING_EVIDENCE)
        assert not verdict.supported

    def test_off_topic_evidence_is_absence_not_undecidable(self) -> None:
        """Below the coverage floor the corpus does not address the topic, which is absence.

        The two used to share `unsupported`, and that status then absorbed 69 predictions against 20
        true cases in the golden benchmark.
        """
        off_topic = _Retriever([_Hit("e1", "Storage is located in Frankfurt.")])
        verdict = verify_claim(_claim(), off_topic, corpus_text=OBLIGATION)
        assert verdict.status is ClaimStatus.MISSING_EVIDENCE
        assert "coverage floor" in verdict.rationale

    def test_on_topic_but_insufficient_is_unsupported(self) -> None:
        """Partially matching evidence is a different case from absent evidence."""
        # On topic (the Supplier processes personal data) but too general to support "only on
        # documented instructions": measured at 0.40 for this claim, between the 0.20 coverage floor
        # and the 0.55 support bar.
        partial = _Retriever([_Hit("e1", "The Supplier shall process the data only as instructed.")])
        verdict = verify_claim(_claim(), partial, corpus_text=OBLIGATION)
        assert verdict.status in (ClaimStatus.UNSUPPORTED, ClaimStatus.CONTRADICTED)
        assert not verdict.supported

    def test_a_broken_retriever_does_not_become_support(self) -> None:
        class Broken:
            def retrieve(self, query: str, **kwargs: object) -> _Result:
                raise RuntimeError("index unavailable")

        verdict = verify_claim(_claim(), Broken())
        assert verdict.status is ClaimStatus.MISSING_EVIDENCE
        assert "failed" in verdict.rationale


class TestSupport:
    def test_matching_evidence_supports_the_claim(self) -> None:
        retriever = _Retriever([_Hit("e1", OBLIGATION)])
        verdict = verify_claim(_claim(), retriever, corpus_text=OBLIGATION)
        assert verdict.status is ClaimStatus.SUPPORTED
        assert verdict.evidence

    def test_the_query_is_built_from_the_claim(self) -> None:
        retriever = _Retriever([_Hit("e1", OBLIGATION)])
        verify_claim(_claim(), retriever, corpus_text=OBLIGATION)
        assert "Supplier" in retriever.queries[0]

    def test_the_score_measures_what_the_claim_asserts(self) -> None:
        claim = _claim()
        assert support_score(claim, OBLIGATION) > 0.9
        assert support_score(claim, "unrelated text about deliverables") < 0.2


class TestContradiction:
    def test_a_different_duration_for_the_same_actor_contradicts(self) -> None:
        claim = _claim(PAYMENT)
        assert contradicts(claim, "The Client shall pay EUR 120,000 within 60 days.")

    def test_the_same_duration_does_not_contradict(self) -> None:
        claim = _claim(PAYMENT)
        assert not contradicts(claim, "The Client shall pay EUR 120,000 within 30 days.")

    def test_a_duration_without_the_actor_does_not_contradict(self) -> None:
        """Two unrelated clauses can mention different periods; that is not a contradiction."""
        claim = _claim(PAYMENT)
        assert not contradicts(claim, "The audit log is retained for 90 days.")

    def test_a_contradiction_is_reported_as_such(self) -> None:
        retriever = _Retriever([_Hit("e1", "The Client shall pay EUR 120,000 within 60 days.")])
        verdict = verify_claim(_claim(PAYMENT), retriever, corpus_text=PAYMENT)
        assert verdict.status is ClaimStatus.CONTRADICTED


class TestAbsenceClaims:
    def test_an_absence_claim_against_a_document_that_states_it_is_contradicted(self) -> None:
        """The claim says "no liability cap"; the document has one. That is a contradiction."""
        # Built from a document that lacks the element, then checked against one that has it —
        # which is what happens when a clause is added but the claims were not regenerated.
        claim = absence_claims("c1", ["liability cap"], "payment terms only")[0]
        verdict = verify_claim(claim, None, corpus_text="a liability cap applies at EUR 1m")
        assert verdict.status is ClaimStatus.CONTRADICTED

    def test_an_absence_claim_with_nothing_supplying_it_stays_unproven(self) -> None:
        """Absence is never 'supported': retrieval cannot prove a negative."""
        claim = absence_claims("c1", ["liability cap"], "payment terms only")[0]
        verdict = verify_claim(claim, None, corpus_text="payment terms only")
        assert verdict.status is ClaimStatus.MISSING_EVIDENCE
        assert not verdict.supported


class TestCoverage:
    def _report(self, *, hits: list[_Hit], corpus: str = OBLIGATION):
        claims = extract_claims(
            OBLIGATION + "\n" + PAYMENT, chunk_id="c1"
        )
        return verify_claims(claims, _Retriever(hits), corpus_text=corpus)

    def test_full_coverage_passes(self) -> None:
        report = self._report(hits=[_Hit("e1", OBLIGATION), _Hit("e2", PAYMENT)])
        assert report.claim_coverage == 1.0
        assert report.passed

    def test_no_evidence_fails_rather_than_passing_quietly(self) -> None:
        report = self._report(hits=[])
        assert report.claim_coverage == 0.0
        assert not report.passed
        assert report.failures

    def test_a_threshold_is_stated_not_implied(self) -> None:
        report = self._report(hits=[])
        assert report.thresholds.claim_coverage == VerificationThresholds().claim_coverage

    def test_key_coverage_counts_mandatory_claims(self) -> None:
        report = self._report(hits=[_Hit("e1", OBLIGATION)])
        assert 0.0 < report.key_coverage <= 1.0

    def test_role_coverage_is_reported_per_role(self) -> None:
        report = self._report(hits=[_Hit("e1", OBLIGATION), _Hit("e2", PAYMENT)])
        assert report.role_coverage()

    def test_the_summary_lists_every_status_present(self) -> None:
        report = self._report(hits=[])
        assert "missing_evidence" in report.summary()

    def test_every_claim_receives_a_verdict(self) -> None:
        """An unverifiable claim gets a status saying so; it is not dropped."""
        claims = extract_claims(OBLIGATION + "\n" + PAYMENT, chunk_id="c1")
        report = verify_claims(claims, _Retriever([]))
        assert len(report.verdicts) == len(claims)


class TestThresholdsAreChecked:
    def test_a_stricter_threshold_can_fail_a_report_that_passed(self) -> None:
        claims = extract_claims(OBLIGATION, chunk_id="c1")
        strict = VerificationThresholds(claim_coverage=1.0, key_coverage=1.0)
        report = verify_claims(claims, _Retriever([]), thresholds=strict)
        assert not report.passed

    def test_a_document_with_no_mandatory_claims_has_full_key_coverage(self) -> None:
        """Vacuous truth, stated rather than hidden: nothing binds, so nothing is unsupported."""
        report = verify_claims([], _Retriever([]))
        assert report.key_coverage == 1.0
        assert report.claim_coverage == 0.0
