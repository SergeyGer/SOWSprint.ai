"""Commercial-terms integrity for Candidate Acceptance (Phase 5.3, P1)."""

from __future__ import annotations

import json
import pathlib

from sowsprint.review.commercial_terms import commercial_contradictions, commercial_terms_report

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _docs():
    results = json.loads((ROOT / "docs" / "fin-509" / "phase5.2-replay-results.json").read_text())
    inputs = json.loads((ROOT / "docs" / "fin-509" / "replay-run-b-inputs.json").read_text())
    opus = next(a for a in results["arms"] if a["arm"] == "opus")["candidate"]
    return inputs["initial_document"], opus


def test_run_b_opus_is_not_commercial_terms_intact_and_locked_is_na() -> None:
    initial, opus = _docs()
    report = commercial_terms_report(initial, opus)
    assert report["intact"] is False, "Run B-O changed commercial conditions; fixed True is not acceptable"
    assert report["locked_status"] == "N/A", "no locked clauses in the initial Run B draft -> N/A, not evidence"
    assert report["payment_schedule_intact"] is True and report["acceptance_process_intact"] is True
    changed = {item["clause"] for item in report["changed_commercial_clauses"]}
    assert "7" in changed and "22" in changed, "acceptance and hypercare/SLA clauses were changed"


def test_the_7_4_vs_22_2_contradiction_is_detected_in_run_b_opus() -> None:
    _initial, opus = _docs()
    issues = commercial_contradictions(opus)
    assert issues, "deemed acceptance without a certificate vs hypercare starting on the certificate date"
    issue = issues[0]
    assert issue["topic"] == "deemed_acceptance_vs_hypercare_start"
    assert set(issue["clauses"]) == {"7", "22"}
    assert "7.4" in str(issue["description"]) or "deemed" in issue["description"].lower()


def test_locked_clauses_are_checked_when_present_and_na_is_not_evidence() -> None:
    parent = {"clauses": [{"number": "1", "heading": "Confidentiality", "body": "A", "locked": True},
                          {"number": "2", "heading": "Payment", "body": "B", "locked": False}],
              "payment_schedule": [{"percentage": 100}]}
    candidate_same = {"clauses": [{"number": "1", "heading": "Confidentiality", "body": "A", "locked": True},
                                  {"number": "2", "heading": "Payment", "body": "B", "locked": False}],
                      "payment_schedule": [{"percentage": 100}]}
    assert commercial_terms_report(parent, candidate_same)["locked_status"] == "intact"
    broken = {"clauses": [{"number": "1", "heading": "Confidentiality", "body": "changed", "locked": True},
                          {"number": "2", "heading": "Payment", "body": "B", "locked": False}],
              "payment_schedule": [{"percentage": 100}]}
    assert commercial_terms_report(parent, broken)["locked_status"] == "changed"
    no_locks = {"clauses": [{"number": "2", "heading": "Payment", "body": "B", "locked": False}],
                "payment_schedule": [{"percentage": 100}]}
    assert commercial_terms_report(no_locks, no_locks)["locked_status"] == "N/A"
