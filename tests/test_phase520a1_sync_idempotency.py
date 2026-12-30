"""Phase 5.20A1 commercial sync idempotency and legacy rejection."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from sowsprint.review import scenario_b_clause_uniqueness as numbering
from sowsprint.review import scenario_b_commercial_sync as sync

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
CANDIDATE = DOCS / "phase5.20a1-revision-9-candidate.json"
COMMERCIAL = DOCS / "scenario-b" / "commercial-terms-v5.20A1-1.json"
OLD_CANDIDATE = DOCS / "phase5.20a-revision-9-candidate.json"
OLD_COMMERCIAL = DOCS / "scenario-b" / "commercial-terms-v5.20A-1.json"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_three_sequential_syncs_preserve_revision_identity_and_clauses() -> None:
    candidate = _read(CANDIDATE)
    document = candidate["document"]
    commercial = _read(COMMERCIAL)
    current = document
    for _ in range(3):
        result = sync.synchronise_scenario_b_commercial_text(current, commercial)
        assert result["report"]["changed"] == []
        assert result["document"] == document
        current = result["document"]
    identity = (
        "revision",
        "revision_number",
        "revision_index",
        "revision_label",
        "change_control",
        "termination",
    )
    assert all(current[key] == document[key] for key in identity)
    for number in ("4", "5", "7", "15"):
        before = next(
            clause for clause in document["clauses"] if str(clause["number"]) == number
        )
        after = next(
            clause for clause in current["clauses"] if str(clause["number"]) == number
        )
        assert before == after
    clause5 = next(
        clause["body"] for clause in current["clauses"] if str(clause["number"]) == "5"
    )
    assert numbering.clause_5_counts(clause5) == {
        numbering.TITLE: 1,
        numbering.B23: 1,
        numbering.B24: 1,
    }
    assert "B10 to B12 were first applied in Revision 4" not in str(
        current["change_control"]
    )
    assert "B10 to B12 were first applied in Revision 5" in str(
        current["change_control"]
    )
    assert "OD-2 and OD-3 are recorded in the Phase 5.20A owner-decision record and first applied in Revision 9" in str(
        current["change_control"]
    )


def test_legacy_branch_explicitly_rejects_revision_9_before_modifying() -> None:
    old_commercial = _read(OLD_COMMERCIAL)
    current = _read(CANDIDATE)["document"]
    original = copy.deepcopy(current)
    with pytest.raises(ValueError, match="Legacy commercial sync applies only"):
        sync.synchronise_scenario_b_commercial_text(current, old_commercial)
    assert current == original


def test_old_candidate_still_reproduces_duplicate_5_5a_negative_example() -> None:
    old = _read(OLD_CANDIDATE)["document"]
    clause5 = next(
        clause["body"] for clause in old["clauses"] if str(clause["number"]) == "5"
    )
    counts = numbering.clause_5_counts(clause5)
    assert counts[numbering.TITLE] == 3
    assert counts[numbering.B23] == 2
    assert counts[numbering.B24] == 2
    assert numbering.check_document_numbering(old)["ok"] is False


def test_clause_5_normaliser_is_idempotent() -> None:
    document = _read(CANDIDATE)["document"]
    clause5 = next(
        clause["body"] for clause in document["clauses"] if str(clause["number"]) == "5"
    )
    once = numbering.normalise_clause_5(clause5)
    assert once == clause5
    assert numbering.normalise_clause_5(once) == once
