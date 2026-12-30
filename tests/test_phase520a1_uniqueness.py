"""Phase 5.20A1 numbered-clause uniqueness across every representation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sowsprint.review import scenario_b_clause_uniqueness as numbering
from sowsprint.review import scenario_b_correction as correction

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
CANDIDATE = DOCS / "phase5.20a1-revision-9-candidate.json"
REQUEST = DOCS / "phase5.20a1-critic-request.json"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _clause(document: dict, number: str) -> str:
    return next(
        str(clause["body"])
        for clause in document["clauses"]
        if str(clause.get("number")) == number
    )


def test_structured_document_has_unique_numbered_clauses_and_one_complete_5_5a() -> None:
    document = _read(CANDIDATE)["document"]
    result = numbering.check_document_numbering(document)
    assert result["ok"] is True
    assert result["duplicates"]["paragraph_numbers"] == {}
    assert result["checks"]["paragraph_headings_unique"] is True
    clause5 = _clause(document, "5")
    assert numbering.clause_5_counts(clause5) == {
        numbering.TITLE: 1,
        numbering.B23: 1,
        numbering.B24: 1,
    }
    consistency = numbering.clause_5_consistency(clause5)
    assert consistency["ok"] is True
    assert "5.5 Final Acceptance." in clause5
    assert "5.6 Effect of Final Acceptance" in clause5
    assert numbering.CF02_POLICY in clause5
    assert clause5.count("including any read-only external call") == 1


def test_pdf_docx_and_actual_critic_request_have_unique_numbered_clauses(tmp_path: Path) -> None:
    candidate = _read(CANDIDATE)
    document = candidate["document"]
    try:
        from pypdf import PdfReader
    except ImportError:
        pdf_text = candidate["pdf"]["text"]
    else:
        pdf_text = " ".join(
            page.extract_text() or ""
            for page in PdfReader(DOCS / "phase5.20a1-revision-9-candidate.pdf").pages
        )
    pytest.importorskip("docx")
    word_path = DOCS / "phase5.20a1-revision-9-word.docx"
    if not word_path.is_file():
        # Generated DOCX is gitignored; reproduce it deterministically in CI.
        word_path = tmp_path / "reproduced.docx"
        correction.render_docx(candidate["document"], word_path)
    word_text = correction.read_docx_text(word_path)
    request_text = "\n".join(
        message["content"]
        for message in _read(REQUEST)["request"]["messages"]
    )
    for label, text in (
        ("pdf", pdf_text),
        ("docx", word_text),
        ("critic_request", request_text),
    ):
        result = numbering.check_rendered_numbering(document, text, label=label)
        assert result["ok"] is True, result["findings"]
        consistency = numbering.clause_5_consistency(text)
        assert consistency["ok"] is True, consistency
        assert consistency["counts"][numbering.TITLE] == 1
        assert consistency["counts"][numbering.B23] == 1
        assert consistency["counts"][numbering.B24] == 1


def test_clause_15_subclauses_and_subparagraph_letters_are_unique() -> None:
    document = _read(CANDIDATE)["document"]
    clause15 = _clause(document, "15")
    tokens = numbering.numbered_clause_tokens(clause15)
    assert {"15.1", "15.2", "15.3", "15.4", "15.5", "15.6"}.issubset(set(tokens))
    assert len(tokens) == len(set(tokens))
    # (a)-(e) in 15.3 and the 5.4 (1)-(4) grounds cannot repeat inside one paragraph.
    result = numbering.check_document_numbering(document)
    assert result["duplicates"]["subparagraph_letters"] == {}
