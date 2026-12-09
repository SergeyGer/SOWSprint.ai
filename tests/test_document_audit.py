"""Auditing a contract somebody else wrote.

Three properties matter more than the checks themselves:

* a document that is fine must come back clean — a checker that always finds something teaches
  people to ignore it;
* a document that is not fine must name the clause — a finding without a location is advice;
* the three exit states must be distinguishable, because `clean` and `could not read it` returning
  the same code is how a broken pipeline reports success.
"""

from __future__ import annotations

import pathlib

import pytest

from sowsprint.audit import (
    DocumentAudit,
    FindingKind,
    audit_file,
    audit_text,
)

CLEAN = """# Services Agreement

## 1. Fees
The Client shall pay EUR 120,000 within 30 days of each invoice.

## 2. Termination
Either party may terminate on 60 days written notice.

## 3. Liability
Liability is capped at the fees paid in the preceding 12 months.

## 4. Confidentiality
Each party shall keep confidential information secret for 5 years.

## 5. Data Protection
The Supplier processes personal data as a processor under GDPR Article 28.

## 6. Governing Law
This agreement is governed by the laws of Ireland.
"""


class TestACleanDocumentStaysClean:
    def test_no_blocking_findings(self) -> None:
        assert audit_text(CLEAN).verdict == "clean"

    def test_it_does_not_invent_advisories_either(self) -> None:
        """A checker that always finds something is a checker nobody reads."""
        assert audit_text(CLEAN).advisory == []


class TestFindingsNameTheirClause:
    def test_ambiguity_is_reported_where_it_is(self) -> None:
        audit = audit_text(CLEAN.replace("in the preceding 12 months", "as appropriate"))
        blocking = [f for f in audit.blocking if f.kind is FindingKind.AMBIGUOUS]
        assert blocking
        assert blocking[0].clause_id.startswith("c")
        assert "as appropriate" in blocking[0].detail

    def test_an_obligation_without_a_measure_is_advisory(self) -> None:
        audit = audit_text(CLEAN + "\n## 7. Support\nThe Supplier shall provide support.\n")
        advisory = [f for f in audit.advisory if f.kind is FindingKind.UNQUANTIFIED]
        assert advisory

    def test_an_empty_numbered_clause_is_blocking(self) -> None:
        audit = audit_text(CLEAN + "\n## 7. Insurance\n")
        assert any(f.kind is FindingKind.EMPTY for f in audit.blocking)

    def test_a_missing_category_is_reported_on_the_document(self) -> None:
        audit = audit_text("# Agreement\n\n## 1. Fees\nPayment within 30 days.\n")
        missing = [f for f in audit.blocking if f.kind is FindingKind.MISSING_CATEGORY]
        assert missing
        assert missing[0].clause_id == "document"

    def test_duplicate_clause_numbers_are_blocking(self) -> None:
        text = CLEAN + "\n## 3. Insurance\nThe Supplier shall insure within 30 days.\n"
        audit = audit_text(text)
        assert any(f.kind is FindingKind.NUMBERING for f in audit.blocking)


class TestWhatCountsAsAHeading:
    def test_a_numbered_clause_with_a_trailing_dot_is_recognised(self) -> None:
        """`1. Fees` is what Word produces. The first version only matched `1.2 Fees`."""
        audit = audit_text("1. Fees\nPayment within 30 days of invoice, EUR 5.\n")
        assert audit.clauses[0].heading == "1. Fees"

    def test_a_document_title_is_not_a_clause(self) -> None:
        """It has no obligation, so an 'empty clause' finding on it is noise."""
        audit = audit_text("Supply Agreement\n\n1. Fees\nPayment within 30 days of invoice.\n")
        assert audit.clauses[0].level == 1
        assert not any(f.kind is FindingKind.EMPTY for f in audit.findings)

    def test_an_unrecognisable_document_is_incomplete_not_clean(self) -> None:
        audit = audit_text("   \n\n  \n")
        assert audit.verdict == "incomplete"


class TestFormats:
    def test_pdf_is_refused_with_a_reason(self, tmp_path: pathlib.Path) -> None:
        """A silently degraded parse is worse than a refusal."""
        target = tmp_path / "contract.pdf"
        target.write_bytes(b"%PDF-1.4")
        with pytest.raises(ValueError, match="PDF is not supported"):
            audit_file(target)

    def test_markdown_and_text_are_accepted(self, tmp_path: pathlib.Path) -> None:
        for name in ("a.md", "b.txt", "c.markdown"):
            target = tmp_path / name
            target.write_text(CLEAN, encoding="utf-8")
            assert audit_file(target).verdict == "clean"

    def test_docx_reports_what_it_could_not_read(self, tmp_path: pathlib.Path) -> None:
        docx = pytest.importorskip("docx")
        document = docx.Document()
        document.add_heading("Supply Agreement", 0)
        document.add_heading("1. Fees", level=2)
        document.add_paragraph("The Client shall pay EUR 90,000 within 45 days of invoice.")
        for heading, body in (
            ("2. Termination", "Either party may terminate on 30 days notice."),
            ("3. Liability", "Liability is capped at the fees paid in the previous 12 months."),
            ("4. Confidentiality", "Confidential information stays secret for 3 years."),
            ("5. Data Protection", "The Supplier acts as processor under GDPR Article 28."),
            ("6. Governing Law", "Governed by the laws of Ireland."),
        ):
            document.add_heading(heading, level=2)
            document.add_paragraph(body)
        document.add_table(rows=2, cols=2)
        target = tmp_path / "contract.docx"
        document.save(target)

        audit = audit_file(target)
        assert audit.source_format == "docx"
        assert len(audit.clauses) >= 7
        assert any("table" in note for note in audit.limitations)


class TestTheAuditNeverChangesAnything:
    def test_it_holds_no_patch_or_write_api(self) -> None:
        """An audit that can modify the source is not an audit."""
        public = {name for name in dir(DocumentAudit) if not name.startswith("_")}
        assert not public & {"save", "write", "apply", "patch", "provision"}
