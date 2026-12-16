"""Export integrity: wording, draft marks, revision and decisions (UX-06)."""

from __future__ import annotations

import pytest

from sowsprint.review.export import DRAFT_MARK, ExportRow, build_export, write_docx, write_pdf

ROWS = [ExportRow("F-1", "Retention exceeds the deletion policy", "contradicted",
                  "Correction requested (Maya Chen)", "Awaiting correction")]


def test_completed_contract_audit_is_never_worded_as_approved() -> None:
    content = build_export(customer="Northwind Logistics", document="Supplier hosting agreement",
                           revision="rev-2", workflow="contract_audit", approved=False,
                           rows=ROWS, outstanding=0)
    assert content.title == "Completed review report"
    assert content.document_role == "Reviewed contract"
    assert "no approval applies" in content.status_line
    with pytest.raises(ValueError):
        build_export(customer="c", document="d", revision="rev-1", workflow="contract_audit", approved=True,
                     rows=[], outstanding=0)


def test_approved_wording_is_reserved_for_an_approved_sow() -> None:
    content = build_export(customer="c", document="Statement of Work", revision="rev-2", workflow="sow_draft",
                           approved=True, rows=ROWS, outstanding=0)
    assert content.document_role == "Approved Statement of Work"
    assert content.status_line == "Approved for this revision"


def test_incomplete_review_is_marked_as_draft() -> None:
    content = build_export(customer="c", document="d", revision="rev-2", workflow="contract_audit",
                           approved=False, rows=ROWS, outstanding=2)
    assert content.draft is True
    assert content.title.startswith("Draft")


def test_generated_docx_and_pdf_carry_revision_decisions_and_disclosure(tmp_path) -> None:
    content = build_export(customer="Northwind Logistics", document="Supplier hosting agreement",
                           revision="rev-2", workflow="contract_audit", approved=False,
                           rows=ROWS, outstanding=1, limitations=["leads, not conclusions"],
                           decisions=("F-1 Correction requested",))
    expected = ["rev-2", "Correction requested", "Outstanding findings: 1", "experimental",
                "Supplier hosting agreement", "Northwind Logistics"]
    docx_path = write_docx(content, tmp_path / "report.docx")
    import docx

    text = "\n".join(p.text for p in docx.Document(str(docx_path)).paragraphs)
    for token in expected:
        assert token in text, token
    assert DRAFT_MARK in text

    pdf_path = write_pdf(content, tmp_path / "report.pdf")
    assert pdf_path.read_bytes()[:5] == b"%PDF-"
    assert pdf_path.stat().st_size > 1000
