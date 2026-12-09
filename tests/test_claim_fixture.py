"""The claim fixture is the ground truth for retrieval recall, so it is tested like one.

A fixture is only useful if it is honest about what it is. Three properties matter:

* **the labels are derived, not judged** — every claim records the rule that produced it and the
  passage it came from, so a reader can check any label by hand;
* **the split is by document** — a claim's siblings leak its subject, and splitting inside a
  document would produce a number no new document could reproduce;
* **the size thresholds are met** — the specification asks for ≥30 documents and ≥150 claims, and
  a fixture that shrinks silently would quietly weaken every figure measured against it.
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "build_claim_fixture.py"
FIXTURE = REPO_ROOT / "data" / "eval" / "claim_fixture.json"


def _module():
    name = "build_claim_fixture"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


@pytest.fixture(scope="module")
def fixture():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


class TestSize:
    def test_it_meets_the_thresholds_the_specification_names(self, fixture) -> None:
        assert fixture["counts"]["documents"] >= 30
        assert fixture["counts"]["claims"] >= 150

    def test_every_status_occurs(self, fixture) -> None:
        """A fixture with no contradicted claim cannot measure contradiction detection.

        The first build produced zero: the mutation only recognised durations, and only 23 of 501
        corpus entries mention one.
        """
        by_status = fixture["counts"]["by_status"]
        for status in ("supported", "contradicted", "not_found", "requires_review"):
            assert by_status.get(status, 0) > 0, f"{status} never occurs"


class TestProvenance:
    def test_it_declares_itself_synthetic(self, fixture) -> None:
        """Reporting this as expert-reviewed would be the one unforgivable error here."""
        provenance = fixture["provenance"]
        assert provenance["expert_reviewed"] is False
        assert "synthetic" in provenance["kind"]
        assert provenance["warning"]

    def test_every_claim_records_how_it_was_built(self, fixture) -> None:
        for document in fixture["documents"]:
            for claim in document["claims"]:
                assert claim["construction"]
                if claim["expected_evidence"]:
                    assert claim["source_entry"], "evidence without a recorded source"
                assert claim["expected_status"] in {
                    "supported", "contradicted", "not_found", "requires_review"
                }

    def test_a_contradicted_claim_records_the_alteration(self, fixture) -> None:
        """Ground truth by construction means the construction is inspectable."""
        contradicted = [
            claim
            for document in fixture["documents"]
            for claim in document["claims"]
            if claim["expected_status"] == "contradicted"
        ]
        assert contradicted
        for claim in contradicted:
            assert claim["transformations"], claim["claim_id"]

    def test_claims_without_evidence_expect_none(self, fixture) -> None:
        for document in fixture["documents"]:
            for claim in document["claims"]:
                if claim["expected_status"] in ("not_found", "requires_review"):
                    assert claim["expected_evidence"] == []


class TestTheSplit:
    def test_it_is_by_document(self, fixture) -> None:
        """Every claim in a document shares that document's split — no claim-level leakage."""
        for document in fixture["documents"]:
            assert document["split"] in ("tuning", "heldout")

    def test_both_sides_are_populated(self, fixture) -> None:
        splits = fixture["counts"]["documents_by_split"]
        assert splits["tuning"] > 0
        assert splits["heldout"] > 0

    def test_the_held_out_side_is_not_a_footnote(self, fixture) -> None:
        """A held-out set too small to move a number is decorative."""
        assert fixture["counts"]["by_split"]["heldout"] >= 50


class TestReproducibility:
    def test_the_committed_fixture_matches_its_generator(self) -> None:
        """Same seed, same corpus, same fixture — otherwise no two releases are comparable."""
        assert _module().main(["--check"]) == 0
