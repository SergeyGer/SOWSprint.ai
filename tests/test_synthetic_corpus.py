"""The generated customer corpus: complete, coherent, labelled, and honest about its defects.

The properties that make it usable as a benchmark, each tested against the way it could quietly fail:

* the **counts** the specification asks for;
* **cross-document consistency** — a value changed in one place and not another turns a labelled
  case into a mystery;
* **spans** that extract the text they claim to;
* **every document labelled synthetic** — a corpus that reads like a real customer's policy will
  eventually be mistaken for one;
* **every defect declared** — an unlabelled defect is a benchmark failure counted as a corpus success.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from sowsprint.corpus.synthetic import (
    CUSTOMERS,
    DOCUMENT_KINDS,
    SYNTHETIC_LABEL,
    Verdict,
    generate,
    manifest,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "customer_corpus" / "synthetic"


@pytest.fixture(scope="module")
def corpus():
    return generate()


class TestTheCountsTheSpecificationAsksFor:
    def test_thirty_documents(self, corpus) -> None:
        documents, _ = corpus
        assert sum(1 for document in documents if document.kind != "contract") == 30

    def test_fifteen_contracts(self, corpus) -> None:
        documents, _ = corpus
        assert sum(1 for document in documents if document.kind == "contract") == 15

    def test_ten_documents_per_customer(self, corpus) -> None:
        documents, _ = corpus
        for customer in CUSTOMERS:
            assert sum(
                1 for document in documents
                if document.customer_id == customer.customer_id and document.kind != "contract"
            ) == 10

    def test_five_contracts_per_customer(self, corpus) -> None:
        documents, _ = corpus
        for customer in CUSTOMERS:
            assert sum(
                1 for document in documents
                if document.customer_id == customer.customer_id and document.kind == "contract"
            ) == 5

    def test_three_customers(self, corpus) -> None:
        assert len(CUSTOMERS) == 3


class TestTheParameterMatrixIsTheOnlySourceOfValues:
    def test_retention_matches_the_matrix(self, corpus) -> None:
        documents, _ = corpus
        for customer in CUSTOMERS:
            policy = next(d for d in documents if d.document_id == f"{customer.customer_id}-records-retention")
            section = next(s for s in policy.sections if s.number == "4.2")
            assert f"{customer.retention_months} months" in section.body

    def test_availability_matches_the_matrix(self, corpus) -> None:
        documents, _ = corpus
        for customer in CUSTOMERS:
            policy = next(d for d in documents if d.document_id == f"{customer.customer_id}-business-continuity")
            section = next(s for s in policy.sections if s.number == "2.2")
            assert customer.availability_target in section.body

    def test_rto_and_rpo_come_from_the_matrix(self, corpus) -> None:
        documents, _ = corpus
        for customer in CUSTOMERS:
            policy = next(d for d in documents if d.document_id == f"{customer.customer_id}-business-continuity")
            section = next(s for s in policy.sections if s.number == "2.1")
            assert f"{customer.rto_hours} hours" in section.body
            assert f"{customer.rpo_minutes} minutes" in section.body

    def test_the_three_customers_have_different_values(self) -> None:
        """A leak between customers has to be visible, not subtle."""
        retentions = {customer.retention_months for customer in CUSTOMERS}
        assert len(retentions) == 3


class TestSpansExtractWhatTheyClaim:
    def test_every_span_is_inside_its_document(self, corpus) -> None:
        documents, _ = corpus
        for document in documents:
            for number, (start, end) in document.spans.items():
                assert 0 <= start < end <= len(document.text), f"{document.document_id} §{number}"

    def test_every_span_extracts_non_empty_text(self, corpus) -> None:
        documents, _ = corpus
        for document in documents:
            for start, end in document.spans.values():
                assert document.text[start:end].strip()

    def test_a_span_extracts_the_section_body(self, corpus) -> None:
        documents, _ = corpus
        policy = next(d for d in documents if d.document_id == "DEMO-FIN-records-retention")
        start, end = policy.spans["4.2"]
        assert "12 months" in policy.text[start:end]


class TestEveryDocumentSaysItIsSynthetic:
    def test_the_label_is_in_the_text(self, corpus) -> None:
        documents, _ = corpus
        assert all(SYNTHETIC_LABEL in document.text for document in documents)

    def test_the_label_is_in_the_title_block(self, corpus) -> None:
        documents, _ = corpus
        assert all(SYNTHETIC_LABEL in document.text[:400] for document in documents)

    def test_the_manifest_declares_it(self, corpus) -> None:
        documents, faults = corpus
        payload = manifest(documents, faults)
        assert payload["synthetic"] is True
        assert payload["label"] == SYNTHETIC_LABEL


class TestDefectsAreDeclaredNotEmerged:
    def test_every_defective_contract_has_a_fault(self, corpus) -> None:
        _, faults = corpus
        defective = {fault.document_id for fault in faults}
        assert len(defective) == 9

    def test_each_fault_names_its_section_and_reason(self, corpus) -> None:
        _, faults = corpus
        for fault in faults:
            assert fault.section
            assert fault.reason
            assert fault.against

    def test_the_three_fault_kinds_are_represented(self, corpus) -> None:
        """A benchmark of one failure mode is a benchmark of one thing."""
        _, faults = corpus
        verdicts = {fault.expected_verdict for fault in faults}
        assert verdicts == {Verdict.CONTRADICTED, Verdict.NOT_FOUND, Verdict.REQUIRES_REVIEW}

    def test_a_contradiction_really_contradicts(self, corpus) -> None:
        """The support schedule's availability differs from the policy's."""
        documents, _ = corpus
        for customer in CUSTOMERS:
            support = next(d for d in documents if d.document_id == f"{customer.customer_id}-ct-support")
            policy = next(d for d in documents if d.document_id == f"{customer.customer_id}-business-continuity")
            policy_section = next(s for s in policy.sections if s.number == "2.2")
            support_section = next(s for s in support.sections if s.number == "1")
            assert customer.availability_target in policy_section.body
            assert customer.availability_target not in support_section.body

    def test_a_not_found_really_is_absent(self, corpus) -> None:
        """The hosting terms contain no liability cap, so the claim is unsupported there."""
        documents, _ = corpus
        hosting = next(d for d in documents if d.document_id == "DEMO-FIN-ct-hosting")
        assert "liability" not in hosting.text.lower()

    def test_a_requires_review_really_lacks_a_measure(self, corpus) -> None:
        documents, _ = corpus
        professional = next(d for d in documents if d.document_id == "DEMO-FIN-ct-professional")
        section = next(s for s in professional.sections if s.number == "1")
        assert "as appropriate" in section.body
        assert "within" not in section.body.lower()

    def test_the_fault_manifest_is_a_separate_artefact(self) -> None:
        """A defective document must not be mistaken for a broken generator."""
        assert (CORPUS / "faults.json").is_file()
        assert (CORPUS / "manifest.json").is_file()
        faults = json.loads((CORPUS / "faults.json").read_text(encoding="utf-8"))
        assert faults["synthetic"] is True
        assert len(faults["faults"]) == 9


class TestTheCorpusOnDisk:
    def test_forty_five_files_are_written(self) -> None:
        assert len(list(CORPUS.glob("DEMO-*/**/*.md"))) == 45

    def test_every_file_carries_the_label(self) -> None:
        for path in CORPUS.glob("DEMO-*/**/*.md"):
            assert SYNTHETIC_LABEL in path.read_text(encoding="utf-8")

    def test_cross_customer_content_does_not_leak(self) -> None:
        """A customer's document must not carry another customer's name."""
        for path in CORPUS.glob("DEMO-*/**/*.md"):
            text = path.read_text(encoding="utf-8")
            owner = path.parts[-3]
            for customer in CUSTOMERS:
                if customer.customer_id != owner:
                    assert customer.customer_id not in text, f"{path} leaks {customer.customer_id}"

    def test_the_manifest_matches_the_files(self) -> None:
        payload = json.loads((CORPUS / "manifest.json").read_text(encoding="utf-8"))
        assert payload["counts"] == {"documents": 30, "contracts": 15, "faults": 9}


class TestDocumentKindsCoverTheSpecification:
    def test_every_kind_the_specification_names_is_present(self) -> None:
        kinds = {kind for _slug, _title, kind in DOCUMENT_KINDS}
        for required in ("information security", "data retention", "AI governance", "vendor management", "disaster recovery", "software lifecycle"):
            assert required in kinds
