"""Phase 5.20A1 Schedule 2 current/historical owner-decision versions."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sowsprint.review import scenario_b_correction as correction
from sowsprint.review.scenario_b_fixtures import _schedule_2

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
CANDIDATE = DOCS / "phase5.20a1-revision-9-candidate.json"
REQUEST = DOCS / "phase5.20a1-critic-request.json"
SCHEDULE2 = DOCS / "phase5.20a1-revision-9-schedule-2.json"
COMMERCIAL = DOCS / "scenario-b" / "commercial-terms-v5.20A1-1.json"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _schedule(document: dict) -> dict:
    return next(
        item for item in document["schedules"] if str(item.get("schedule")) == "2"
    )


def test_schedule_2_visible_current_and_historical_versions() -> None:
    candidate = _read(CANDIDATE)
    schedule = _schedule(candidate["document"])
    assert candidate["owner_decisions_record_version"] == "5.20A-1"
    assert candidate["commercial_record_version"] == "5.20A1-1"
    assert schedule["owner_decision_record_version"] == "5.20A-1"
    assert schedule["current_owner_decision_record_version"] == "5.20A-1"
    assert schedule["historical_owner_decision_record_version"] == "5.18A-1"
    assert schedule["current_owner_decision_record_version"] == candidate[
        "owner_decisions_record_version"
    ]
    history = {
        item["record_version"]: item for item in schedule["owner_decision_record_version_history"]
    }
    assert history["5.20A-1"]["role"] == "current"
    assert history["5.18A-1"]["role"] == "historical"
    traceability = json.dumps(schedule["revision_traceability"], ensure_ascii=False)
    assert "OD-2" in traceability and "OD-3" in traceability
    assert "Revision 9" in traceability
    assert schedule == _schedule_2(_read(COMMERCIAL))
    artifact = _read(SCHEDULE2)
    assert artifact["schedule"] == schedule
    assert artifact["checks"]["ok"] is True


def test_schedule_2_versions_are_visible_in_pdf_docx_and_request(tmp_path: Path) -> None:
    candidate = _read(CANDIDATE)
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
        message["content"] for message in _read(REQUEST)["request"]["messages"]
    )
    assert "Current owner decision record version: 5.20A-1" in pdf_text
    assert "Historical owner decision record version: 5.18A-1" in pdf_text
    for text in (word_text, request_text):
        assert "current_owner_decision_record_version" in text
        assert "historical_owner_decision_record_version" in text
        assert "5.20A-1" in text and "5.18A-1" in text
