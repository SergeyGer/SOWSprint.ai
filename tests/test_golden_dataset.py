"""The golden benchmark: counts, split integrity, span correctness, and honest disclosure.

The specification sets targets and asks for a split by document family. Both are structural claims,
so both are tested rather than asserted in prose.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from sowsprint.corpus.synthetic import generate
from sowsprint.eval.golden import (
    FAMILY_SPLIT,
    TARGETS,
    GoldenVerdict,
    as_jsonl,
    build,
    counts,
    disclosure,
    leakage,
    split_counts,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATASET = ROOT / "data" / "golden" / "claims.jsonl"


@pytest.fixture(scope="module")
def cases():
    return build()


class TestTheTargetCounts:
    def test_two_hundred_and_forty_cases(self, cases) -> None:
        assert len(cases) == 240

    def test_every_verdict_hits_its_target(self, cases) -> None:
        assert counts(cases) == {verdict.value: target for verdict, target in TARGETS.items()}

    def test_the_targets_sum_to_the_dataset(self) -> None:
        assert sum(TARGETS.values()) == 240


class TestTheSplit:
    def test_it_is_sixty_twenty_twenty(self, cases) -> None:
        assert split_counts(cases) == {"train": 144, "dev": 48, "test": 48}

    def test_no_family_appears_in_two_splits(self, cases) -> None:
        """Splitting by claim lets a paraphrase of a training case land in the test set."""
        assert leakage(cases) == []

    def test_every_family_is_assigned(self, cases) -> None:
        assert {case.family for case in cases} == set(FAMILY_SPLIT)

    def test_each_family_contributes_sixteen_cases(self, cases) -> None:
        tally: dict[str, int] = {}
        for case in cases:
            tally[case.family] = tally.get(case.family, 0) + 1
        assert set(tally.values()) == {16}


class TestTheEvidenceIsReal:
    def test_every_supported_case_cites_a_span(self, cases) -> None:
        for case in cases:
            if case.expected_status in (GoldenVerdict.SUPPORTED, GoldenVerdict.CONTRADICTED):
                assert case.evidence, f"{case.case_id} has no evidence"

    def test_every_quote_matches_its_span(self, cases) -> None:
        """A span that does not extract the quote it claims is a citation nobody can check."""
        documents = {document.document_id: document for document in generate()[0]}
        for case in cases:
            for evidence in case.evidence:
                document = documents[evidence["document_id"]]
                start, end = evidence["start"], evidence["end"]
                assert document.text[start:end] == evidence["quote"], case.case_id

    def test_not_found_cases_carry_no_evidence(self, cases) -> None:
        for case in cases:
            if case.expected_status is GoldenVerdict.NOT_FOUND:
                assert not case.evidence

    def test_conflicting_cases_cite_two_documents(self, cases) -> None:
        conflicting = [case for case in cases if case.expected_status is GoldenVerdict.CONFLICTING_EVIDENCE]
        assert any(len(case.evidence) == 2 for case in conflicting)

    def test_every_case_states_a_claim(self, cases) -> None:
        assert all(case.claim.strip() for case in cases)

    def test_every_case_records_a_rationale(self, cases) -> None:
        assert all(case.rationale for case in cases)


class TestTheDisclosureIsHonest:
    def test_it_says_there_was_one_reviewer(self, cases) -> None:
        """The specification allows a single reviewer only if the benchmark says so."""
        facts = disclosure(cases)
        assert facts["reviewers"] == 1
        assert facts["independent_review"] is False

    def test_it_names_what_the_labels_measure(self, cases) -> None:
        note = disclosure(cases)["note"]
        assert "not measure legal correctness" in note

    def test_it_records_the_split_unit(self, cases) -> None:
        assert "family" in disclosure(cases)["split_unit"].lower()


class TestTheCommittedDataset:
    def test_the_jsonl_is_committed(self) -> None:
        assert DATASET.is_file()

    def test_it_has_two_hundred_and_forty_lines(self) -> None:
        assert len(DATASET.read_text(encoding="utf-8").strip().splitlines()) == 240

    def test_every_line_is_valid_json_with_the_contract_fields(self) -> None:
        for line in DATASET.read_text(encoding="utf-8").strip().splitlines():
            payload = json.loads(line)
            # The FIN-503 record contract: every field a reader needs to check the label later.
            for field in (
                "case_id",
                "family_id",
                "split",
                "source_snapshot",
                "customer_scope",
                "clause_id",
                "claim_text",
                "claim_type",
                "expected_status",
                "evidence",
                "reviewer",
            ):
                assert field in payload

    def test_the_committed_dataset_matches_a_fresh_build(self) -> None:
        assert DATASET.read_text(encoding="utf-8") == as_jsonl(build())


class TestLabelsAreActuallyContradictions:
    def test_a_contradiction_case_differs_from_its_evidence(self, cases) -> None:
        """A contradiction whose claim equals its own evidence is mislabelled, not a verifier failure.

        Forty of fifty-five contradiction cases were verbatim equal to their evidence before this was
        tested: the benchmark was reporting a failure that was its own labelling defect, and the
        verifier was right to call them supported.
        """
        for case in cases:
            if case.expected_status is not GoldenVerdict.CONTRADICTED:
                continue
            quotes = [str(item.get("quote", "")).strip().rstrip(".") for item in case.evidence]
            assert case.claim.strip() not in quotes, case.case_id

    def test_a_contradiction_alters_a_quantity_or_a_negation(self, cases) -> None:
        import re

        for case in cases:
            if case.expected_status is not GoldenVerdict.CONTRADICTED:
                continue
            quote = str(case.evidence[0].get("quote", ""))
            claim_lower, quote_lower = case.claim.lower(), quote.lower()
            differs_by_number = re.findall(r"\d[\d,.]*", case.claim) != re.findall(r"\d[\d,.]*", quote)
            differs_by_negation = (
                (" not " in f" {claim_lower} ") != (" not " in f" {quote_lower} ")
                or ("permitted" in claim_lower and "prohibited" in quote_lower)
                or ("prohibited" in claim_lower and "permitted" in quote_lower)
                or ("optional" in claim_lower and "required" in quote_lower)
                or ("requires" in claim_lower and "does not require" in claim_lower)
                or ("forbidden" in claim_lower and "tolerated" in quote_lower)
            )
            assert differs_by_number or differs_by_negation, case.case_id
