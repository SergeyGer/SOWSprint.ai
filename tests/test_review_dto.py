"""The shared audit/review DTO keeps four dimensions apart (UX-FIX-02)."""

from __future__ import annotations

from sowsprint.review_dto import build_review_view


def _result():
    return {
        "engine": "offline",
        "summary": "1 claim(s) checked: 1 requires_review",
        "findings": [{"claim": "Records are retained for 24 months.",
                      "verdict": "REQUIRES_REVIEW", "note": "on topic, not enough",
                      "evidence": [{"chunk_id": "DEMO-FIN-ct-msa#12", "citation": "§12",
                                    "text": "retain customer records for 24 months", "score": 0.42}]}],
        "evidence": [{"chunk_id": "DEMO-FIN-ct-msa#12", "citation": "§12", "text": "x", "score": 0.42},
                     {"chunk_id": "DEMO-FIN-ct-msa#7", "citation": "§7", "text": "y", "score": 0.11}],
        "limitations": ["leads, not conclusions"],
        "provisioned": False,
    }


def test_absent_and_insufficient_both_become_manual_review() -> None:
    for verdict in ("NOT_FOUND", "REQUIRES_REVIEW", "MISSING_EVIDENCE", "UNSUPPORTED"):
        view = build_review_view({"findings": [{"claim": "c", "verdict": verdict}], "engine": "x"},
                                 document_name="d")
        assert view.findings[0].public_verdict == "manual_review"


def test_severity_is_a_separate_dimension_from_the_verdict() -> None:
    view = build_review_view(_result(), document_name="d")
    finding = view.findings[0]
    assert finding.public_verdict == "manual_review"
    assert finding.severity == "medium"
    assert finding.action == "review manually"


def test_evidence_is_linked_to_its_finding_and_the_rest_is_unlinked() -> None:
    view = build_review_view(_result(), document_name="d")
    assert [p.chunk_id for p in view.findings[0].evidence] == ["DEMO-FIN-ct-msa#12"]
    assert [p.chunk_id for p in view.unlinked_evidence] == ["DEMO-FIN-ct-msa#7"]


def test_an_empty_result_is_an_operational_error_not_a_clean_audit() -> None:
    view = build_review_view({}, document_name="d")
    assert view.operational_state == "unavailable"
    assert view.findings == []
    assert view.usable is False


def test_the_view_never_auto_approves_and_keeps_limitations() -> None:
    view = build_review_view(_result(), document_name="d")
    assert view.approval_granted is False
    assert view.limitations == ["leads, not conclusions"]
    assert view.public_verdicts == {"manual_review": 1}
