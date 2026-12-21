"""Evidence grounding and citation repair (P1): real retrieval ids, content match, recomputed grounding."""

from __future__ import annotations

import pytest

from sowsprint.review.citations import (
    CitationEdit,
    apply_citation_edits,
    parse_evidence,
    ungrounded_clauses,
)

EVIDENCE = (
    "[1] GDPR Art. 5 (jurisdiction=EU) id=gdpr-5\n"
    "Personal data shall be processed lawfully and limited to what is necessary for the purpose.\n\n"
    "[2] DPA 2018 s.35 (jurisdiction=EU) id=dpa-35\n"
    "The controller must implement appropriate technical measures to protect personal data.\n\n"
    "[3] ISO 27001 A.5 (jurisdiction=EU) id=iso-5\n"
    "Information security policies shall be reviewed at planned intervals."
)


def _sow() -> dict:
    return {
        "title": "T",
        "retrieved_evidence_ids": ["gdpr-5", "dpa-35", "iso-5"],
        "clauses": [
            {"number": "1", "heading": "Purpose", "body": "Personal data is processed lawfully and only as necessary.",
             "citations": []},
            {"number": "2", "heading": "Security", "body": "The controller implements appropriate technical measures.",
             "citations": ["dpa-35"]},
            {"number": "3", "heading": "Payment", "body": "Fees are payable within 30 days.", "citations": []},
        ],
    }


def test_parse_evidence_maps_ids_to_rendered_blocks() -> None:
    sources = parse_evidence(EVIDENCE)
    assert set(sources) == {"gdpr-5", "dpa-35", "iso-5"}
    assert "limited to what is necessary" in sources["gdpr-5"]
    assert "appropriate technical measures" in sources["dpa-35"]


def test_ungrounded_clauses_include_missing_and_unknown_citations() -> None:
    sow = _sow()
    sow["clauses"][0]["citations"] = ["gdpr-5"]
    assert ungrounded_clauses(sow) == ["3"]
    sow["clauses"][1]["citations"] = ["fabricated-99"]
    assert ungrounded_clauses(sow) == ["2", "3"]


def test_valid_citation_edit_is_applied_and_grounding_is_recomputed() -> None:
    sow = _sow()
    edit = CitationEdit("F-1", "1", "Personal data is processed lawfully and only as necessary.", ("gdpr-5",), "lawfully")
    result = apply_citation_edits(sow, [edit], EVIDENCE)
    assert [e.finding_id for e in result.applied] == ["F-1"]
    assert not result.rejected
    assert result.grounding_before == pytest.approx(1 / 3) and result.grounding_after == pytest.approx(2 / 3)
    assert result.candidate["clauses"][0]["citations"] == ["gdpr-5"]
    assert "1" not in result.remaining_gaps and result.remaining_gaps == ("3",)


def test_formal_citation_without_content_support_is_refused() -> None:
    edit = CitationEdit("F-1", "3", "Fees are payable within 30 days.", ("iso-5",), "security policies")
    result = apply_citation_edits(_sow(), [edit], EVIDENCE)
    assert not result.applied and result.rejected
    assert "does not contain" in result.rejected[0].reason or "weakly" in result.rejected[0].reason
    assert "3" in result.remaining_gaps and result.grounding_after == result.grounding_before


def test_fabricated_source_id_is_refused() -> None:
    edit = CitationEdit("F-1", "1", "Personal data is processed lawfully and only as necessary.", ("fake-999",), "x")
    result = apply_citation_edits(_sow(), [edit], EVIDENCE)
    assert not result.applied
    assert "not in the retrieved evidence" in result.rejected[0].reason


def test_valid_edit_is_kept_when_another_edit_is_invalid() -> None:
    good = CitationEdit("F-1", "1", "Personal data is processed lawfully and only as necessary.", ("gdpr-5",), "lawfully")
    bad = CitationEdit("F-2", "3", "Fees are payable within 30 days.", ("iso-5",), "x")
    result = apply_citation_edits(_sow(), [good, bad], EVIDENCE)
    assert [e.finding_id for e in result.applied] == ["F-1"]
    assert [v.edit.finding_id for v in result.rejected] == ["F-2"]
    assert "3" in result.remaining_gaps
