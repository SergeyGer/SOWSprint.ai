"""Finding location alignment with the SOW clause numbering (Phase 5.1, P1.2)."""

from __future__ import annotations

from sowsprint.review.locations import normalize_location

CLAUSES = [str(n) for n in range(1, 30)]


def test_subclause_references_map_to_existing_clauses() -> None:
    assert normalize_location("5.4 and 19.1", CLAUSES) == "5 and 19"
    assert normalize_location("13.1 and 5.2", CLAUSES) == "13 and 5"
    assert normalize_location("Clauses 7.1, 19.6 and 25.1", CLAUSES) == "Clauses 7, 19 and 25"
    assert normalize_location("6.4, 7.1", CLAUSES) == "6, 7"


def test_ranges_and_party_suffixes_collapse_cleanly() -> None:
    assert normalize_location("24.1–24.5, 25.4", CLAUSES) == "24, 25"
    assert normalize_location("5.3(e), 13.3 and 18.4", CLAUSES) == "5, 13 and 18"
    assert normalize_location("7.1(i)–(j)", CLAUSES) == "7"


def test_unknown_references_are_not_invented_or_hidden() -> None:
    assert normalize_location("99.1", CLAUSES) == "99.1"
    assert normalize_location("Schedule A", CLAUSES) == "Schedule A"
    assert normalize_location("executive_summary and 13.1", CLAUSES) == "executive_summary and 13"


def test_existing_clause_numbers_are_unchanged() -> None:
    assert normalize_location("5", CLAUSES) == "5"
    assert normalize_location("4.1", ["4.1", "7.2"]) == "4.1"
