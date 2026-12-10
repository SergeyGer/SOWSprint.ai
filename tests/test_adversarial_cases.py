"""Adversarial cases: pairs that differ in exactly one dimension, and honest labels.

The property that makes the set worth having is that a pair gives its two variants **different**
verdicts. A pair that answers the same both ways is not testing the dimension it names, and a
benchmark built from such pairs reports a score that cannot distinguish reading from guessing.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from sowsprint.corpus.versions import applicable_version, superseding_versions
from sowsprint.eval.adversarial import (
    AdversarialVerdict,
    Dimension,
    build,
    disclosure,
    group_counts,
    pair_integrity,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATASET = ROOT / "data" / "golden" / "adversarial.jsonl"
META = ROOT / "data" / "golden" / "adversarial.meta.json"


@pytest.fixture(scope="module")
def cases():
    return build()


class TestTheMinimumCounts:
    def test_exception_and_cross_reference(self, cases) -> None:
        assert group_counts(cases).get("exception", 0) >= 30

    def test_supersession_and_conflict(self, cases) -> None:
        counts = group_counts(cases)
        assert counts.get("supersession", 0) + counts.get("conflict", 0) >= 20

    def test_missing_evidence(self, cases) -> None:
        assert group_counts(cases).get("missing_evidence", 0) >= 15


class TestPairsDiffer:
    def test_every_pair_gives_different_verdicts(self, cases) -> None:
        assert pair_integrity(cases) == []

    def test_a_pair_shares_its_dimension(self, cases) -> None:
        pairs: dict[str, set[str]] = {}
        for case in cases:
            if case.group == "missing_evidence":
                continue
            pairs.setdefault(case.pair_id, set()).add(case.dimension.value)
        assert all(len(dimensions) == 1 for dimensions in pairs.values())

    def test_the_legal_hold_pair_is_the_rule_against_the_exception(self, cases) -> None:
        """A valid legal hold defeats the default deletion rule."""
        by_pair = {case.pair_id: [] for case in cases}
        for case in cases:
            by_pair[case.pair_id].append(case)
        exception_pairs = [members for members in by_pair.values() if members[0].dimension is Dimension.EXCEPTION]
        assert exception_pairs
        for members in exception_pairs:
            verdicts = {member.variant: member.expected_status for member in members}
            assert verdicts["base"] is AdversarialVerdict.SUPPORTED
            assert verdicts["exception"] is AdversarialVerdict.CONTRADICTED


class TestSupersession:
    def test_a_later_revision_applies_only_from_its_effective_date(self, cases) -> None:
        """The same claim is supported before the date and contradicted after it."""
        versions = [case for case in cases if case.dimension is Dimension.SUPERSESSION]
        pairs: dict[str, dict[str, AdversarialVerdict]] = {}
        for case in versions:
            pairs.setdefault(case.pair_id, {})[case.variant] = case.expected_status
        assert pairs
        for variants in pairs.values():
            assert variants["before_effective"] is AdversarialVerdict.SUPPORTED
            assert variants["after_effective"] is AdversarialVerdict.CONTRADICTED

    def test_applying_a_revision_early_is_an_error(self, cases) -> None:
        premature = [case for case in cases if case.variant == "applied_early"]
        assert premature
        assert all(case.expected_status is AdversarialVerdict.CONTRADICTED for case in premature)

    def test_the_cases_record_the_date_they_are_evaluated_as_of(self, cases) -> None:
        assert all(case.as_of for case in cases)
        assert {case.as_of for case in cases} == {"2026-03-01", "2026-09-01"}


class TestTheVersionMechanism:
    def test_version_two_supersedes_version_one(self) -> None:
        documents, changes = superseding_versions()
        assert len(documents) == 3
        assert all(change.previous != change.current for change in changes)

    def test_the_version_in_force_is_chosen_by_date_not_number(self) -> None:
        documents, _ = superseding_versions()
        current = documents[0]
        earlier = type(current)(
            document_id=current.document_id,
            customer_id=current.customer_id,
            kind=current.kind,
            title=current.title,
            version=1,
            status="approved",
            effective_date="2026-01-15",
            owner_id=current.owner_id,
            sections=current.sections[:1],
        )
        assert applicable_version([earlier, current], on_date="2026-03-01").version == 1
        assert applicable_version([earlier, current], on_date="2026-09-01").version == 2

    def test_no_version_is_in_force_before_the_first_one(self) -> None:
        documents, _ = superseding_versions()
        assert applicable_version(documents, on_date="2025-01-01") is None


class TestMissingEvidence:
    def test_absence_is_about_the_snapshot_not_the_world(self, cases) -> None:
        missing = [case for case in cases if case.group == "missing_evidence"]
        assert len(missing) == 15
        for case in missing:
            assert case.evidence == ()
            assert "selected snapshot" in case.rationale

    def test_each_names_a_topic_the_corpus_does_not_cover(self, cases) -> None:
        missing = [case for case in cases if case.group == "missing_evidence"]
        assert len({case.rationale for case in missing}) == len(missing)


class TestTheCommittedFile:
    def test_the_jsonl_is_committed(self) -> None:
        assert DATASET.is_file()

    def test_every_line_is_valid_json(self) -> None:
        lines = DATASET.read_text(encoding="utf-8").strip().splitlines()
        assert len(lines) == len(build())
        for line in lines:
            json.loads(line)

    def test_the_meta_records_the_minimums_as_delivered(self) -> None:
        payload = json.loads(META.read_text(encoding="utf-8"))
        delivered = payload["counts"]["delivered"]
        minimums = payload["counts"]["minimums"]
        for group, minimum in minimums.items():
            assert delivered[group] >= minimum, group


class TestTheDisclosure:
    def test_it_says_one_reviewer(self) -> None:
        facts = disclosure()
        assert facts["reviewers"] == 1
        assert facts["independent_review"] is False

    def test_it_states_the_date_basis(self) -> None:
        assert "as_of" in disclosure()["evaluated_as_of"]

    def test_it_does_not_claim_the_corpus_is_law(self) -> None:
        assert "do not claim the corpus is law" in disclosure()["note"]
