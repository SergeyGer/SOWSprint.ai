"""Independent offline checks for SOWSprint.ai, Scenario B, PR 452.

Copy this file to tests/ and run
python -m pytest -q tests/test_pr452_revision9_consistency.py

Defaults verify the corrected Phase 5.20A1 build. To reproduce the preserved
5.20A negative example, set SOWB_CANDIDATE and SOWB_CRITIC_REQUEST to the old
JSON paths (relative to the repository or absolute). The commercial file,
PDF and DOCX are resolved from the candidate. No provider or store is used.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

import pytest

from sowsprint.review.scenario_b_commercial_sync import synchronise_scenario_b_commercial_text
from sowsprint.review.scenario_b_correction import read_docx_text, render_docx

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "docs" / "fin-509"
CANDIDATE = ROOT / os.getenv("SOWB_CANDIDATE", str(BASE / "phase5.20a1-revision-9-candidate.json"))
REQUEST = ROOT / os.getenv("SOWB_CRITIC_REQUEST", str(BASE / "phase5.20a1-critic-request.json"))
TITLE = "5.5A Final deemed acceptance."
B23 = "The repeated-rejection grounds in Clause 5.4 (B23) apply"
B24 = "The M4 acceptance pack and the Final Acceptance Pack carry the same B24 statement."


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def clause_5(document: dict) -> str:
    matches = [c["body"] for c in document["clauses"] if str(c["number"]) == "5"]
    assert len(matches) == 1
    return matches[0]


def counts(text: str) -> tuple[int, int, int]:
    flat = " ".join(text.split())
    return flat.count(TITLE), flat.count(B23), flat.count(B24)


def assert_unique(text: str) -> None:
    assert counts(text) == (1, 1, 1), "Expected one 5.5A, one B23 link and one B24 statement"
    flat = " ".join(text.split())
    para = flat.split(TITLE, 1)[1].split("5.6 Effect of Final Acceptance", 1)[0]
    assert B23 in para
    assert "ten-Business-Day Final Acceptance review period" in para
    assert "the release of P6" in para


def test_document_binding() -> None:
    candidate = read(CANDIDATE)
    data = json.dumps(
        candidate["document"], ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    assert hashlib.sha256(data.encode()).hexdigest() == candidate["document_sha256"]
    assert digest(ROOT / candidate["pdf"]["path"]) == candidate["pdf"]["sha256"]


def test_keep_one_complete_5_5a() -> None:
    assert_unique(clause_5(read(CANDIDATE)["document"]))


def test_numbered_paragraphs_in_clause_5_are_unique() -> None:
    text = clause_5(read(CANDIDATE)["document"])
    numbers = re.findall(r"^\s*(5\.\d+[A-Z]?)\s+[A-Z]", text, re.MULTILINE)
    assert "5.5" in numbers and "5.5A" in numbers and "5.6" in numbers
    assert len(numbers) == len(set(numbers)), [x for x in set(numbers) if numbers.count(x) > 1]


def test_b24_is_not_repeated_around_the_sowb9_policy() -> None:
    text = " ".join(clause_5(read(CANDIDATE)["document"]).split())
    assert text.count(B24) == 1
    assert "read-only external call" in text


def test_commercial_sync_does_not_multiply_the_clauses() -> None:
    candidate = read(CANDIDATE)
    terms = read(ROOT / candidate["commercial_requirements"]["path"])
    original = candidate["document"]
    first = synchronise_scenario_b_commercial_text(original, terms)["document"]
    second = synchronise_scenario_b_commercial_text(first, terms)["document"]
    series = [counts(clause_5(d)) for d in (original, first, second)]
    assert series[1] == series[2], series
    assert clause_5(first) == clause_5(second)
    assert_unique(clause_5(second))


def test_visible_owner_decision_version_matches_current_record() -> None:
    candidate = read(CANDIDATE)
    schedule = next(s for s in candidate["document"]["schedules"] if str(s["schedule"]) == "2")
    actual = schedule.get("current_owner_decision_record_version")
    if actual is None:
        actual = schedule["owner_decision_record_version"]
    assert actual == candidate["owner_decisions_record_version"]


def test_pdf_clause_5() -> None:
    candidate = read(CANDIDATE)
    pdf = ROOT / candidate["pdf"]["path"]
    assert digest(pdf) == candidate["pdf"]["sha256"]
    try:
        from pypdf import PdfReader
    except ImportError:
        text = candidate["pdf"]["text"]
    else:
        text = " ".join(page.extract_text() or "" for page in PdfReader(pdf).pages)
    assert_unique(text)


def test_docx_clause_5(tmp_path: Path) -> None:
    pytest.importorskip("docx")
    candidate = read(CANDIDATE)
    word = candidate["word_surface"]
    path = ROOT / word["path"]
    if not path.exists():
        path = tmp_path / "reproduced.docx"
        render_docx(candidate["document"], path)
    assert digest(path) == word["sha256"]
    assert_unique(read_docx_text(path))


def test_critic_request_has_one_complete_clause() -> None:
    record = read(REQUEST)
    request = record["request"]
    encoded = json.dumps(request, sort_keys=True, ensure_ascii=False).encode()
    assert hashlib.sha256(encoded).hexdigest() == record["critic_request_sha256"]
    text = "\n".join(message["content"] for message in request["messages"])
    assert_unique(text)


def test_revision_number_and_b28_history() -> None:
    artifact = read(CANDIDATE)
    number = artifact["revision_number"]
    doc = artifact["document"]
    assert doc["revision_index"] + 1 == doc["revision_number"] == number
    assert doc["revision_label"] == f"Revision {number}"
    history = doc["schedules"][1]["revision_traceability"]
    assert history["current_revision_number"] == number
    assert re.search(r"B10 to B12 were first applied in Revision 5\b", doc["change_control"])


def test_resync_preserves_revision_identity_and_owner_decisions() -> None:
    candidate = read(CANDIDATE)
    doc = candidate["document"]
    terms = read(ROOT / candidate["commercial_requirements"]["path"])
    # This is a deliberate call to the reusable synchroniser on the prepared
    # document, not an assertion that the paid runner calls it.
    updated = synchronise_scenario_b_commercial_text(doc, terms)["document"]
    keys = (
        "revision",
        "revision_number",
        "revision_index",
        "revision_label",
        "change_control",
        "termination",
    )
    changed = [key for key in keys if doc[key] != updated[key]]
    for number in ("4", "7", "15"):
        sections = [
            next(c for c in item["clauses"] if str(c["number"]) == number)
            for item in (doc, updated)
        ]
        if sections[0] != sections[1]:
            changed.append(f"clause {number}")
    assert not changed, changed


def test_request_contains_current_cure_and_reconciliation_decisions() -> None:
    req = read(REQUEST)["request"]
    text = "\n".join(message["content"] for message in req["messages"])
    assert "A valid additional invoice is payable within 30 calendar days after receipt." in text
    assert "Expiry does not automatically terminate the SOW." in text
    assert "B10 to B12 were first applied in Revision 5" in text
    assert "B10 to B12 were first applied in Revision 4" not in text
