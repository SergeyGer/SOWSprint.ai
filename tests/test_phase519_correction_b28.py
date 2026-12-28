"""Phase 5.19 addendum B28: exact decision-application history and corrected Revision 8."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest
from pypdf import PdfReader

from sowsprint.review import scenario_b_b28 as b28
from sowsprint.review import scenario_b_correction as correction
from sowsprint.review import scenario_b_live as sbl
from sowsprint.review import scenario_b_upgrade as upgrade
from sowsprint.review.scenario_b_fixtures import canonical_digest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
OLD_CANDIDATE = DOCS / "phase5.18-revision-8-candidate.json"
CORRECTED_CANDIDATE = DOCS / "phase5.19-correction-revision-8-candidate.json"
CORRECTED_PDF = DOCS / "phase5.19-correction-revision-8-candidate.pdf"
CORRECTED_WORD = DOCS / "phase5.19-correction-revision-8-word.docx"
OLD_WORD = DOCS / "phase5.18-revision-8-word.docx"
HAS_GENERATED_WORD = CORRECTED_WORD.exists() and OLD_WORD.exists()
CORRECTED_EVIDENCE = DOCS / "phase5.19-correction-evidence.txt"
DIFF = DOCS / "phase5.19-correction-b28-diff.json"
CHECKS = DOCS / "phase5.19-correction-b28-checks.json"
OLD_DOCUMENT_SHA = "58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d"
CORRECTED_DOCUMENT_SHA = (
    "c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023"
)
OLD_FILE_SHA = "67fd8e03aa90a3e1e3955074ef8c67b4c5de0d5fb0ccf323cf9845772fec8fa2"
CORRECTED_FILE_SHA = (
    "6537192d4f1b48a8442e250562b642ee38f502cbe13348841bc156872befaf84"
)


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _clause(document: dict, number: str) -> str:
    return next(
        str(clause.get("body") or "")
        for clause in document.get("clauses") or []
        if str(clause.get("number")) == str(number)
    )


def _schedule_2(document: dict) -> dict:
    return next(
        item for item in document.get("schedules") or [] if str(item.get("schedule")) == "2"
    )


def _word_text(path: Path) -> str:
    return correction.read_docx_text(path)


def _corrected_result() -> dict:
    artifact = _read(CORRECTED_CANDIDATE)
    evidence = CORRECTED_EVIDENCE.read_text(encoding="utf-8")
    return b28.check_b28_history(
        artifact["document"],
        artifact=artifact,
        pdf_text=artifact["pdf"]["text"],
        word_text=_word_text(CORRECTED_WORD),
        evidence_text=evidence,
    )


def test_exact_first_applied_revision_for_every_decision_group() -> None:
    artifact = _read(CORRECTED_CANDIDATE)
    document = artifact["document"]
    traceability = _schedule_2(document)["revision_traceability"]
    expected = {
        "B7 to B9": "Revision 3",
        "B10 to B12": "Revision 5",
        "B13 to B18": "Revision 6",
        "B19 to B25": "Revision 7",
        "CF-01 and CF-02": "Revision 8",
    }
    observed = {
        entry["decision_group"]: entry["first_applied_revision"]
        for entry in traceability["decision_application_history"]
    }
    assert observed == expected
    assert traceability["current_revision_index"] == 7
    assert traceability["current_revision_number"] == 8
    assert traceability["current_revision_label"] == "Revision 8"
    assert traceability["user_facing_numbering"] == "1-based"
    assert traceability["internal_index"] == "0-based for backward compatibility"

    assumptions = "\n".join(document["assumptions_and_dependencies"])
    change_control = document["change_control"]
    clause_7 = _clause(document, "7")
    assert clause_7 == change_control
    for surface in (assumptions, change_control, clause_7):
        assert "B7 to B9 were first applied in Revision 3" in surface
        assert "B10 to B12 were first applied in Revision 5" in surface
        assert "B13 to B18 were first applied in Revision 6" in surface
        assert "B19 to B25 are first applied in Revision 7" in surface
        assert "B10 to B12 were first applied in Revision 4" not in surface
    assert "CF-01 and CF-02 were first applied in Revision 8" in change_control
    assert "CF-01 and CF-02 were first applied in Revision 8" in clause_7
    assert "Phase 5.15A owner decisions B10 to B12" in change_control
    assert "first applied in Revision 5" in change_control
    assert "first applied in Revision 4" not in change_control
    assert "B10 to B12 were first applied in Revision 4" not in assumptions
    # Compliance notes are checked as a surface; they do not contain the stale history.
    assert "B10 to B12 were first applied in Revision 4" not in "\n".join(
        document["compliance_notes"]
    )
    assert b28.check_b28_history(document, artifact=artifact)["ok"] is True


def test_negative_erroneous_revision_4_for_b10_b12_is_rejected() -> None:
    artifact = _read(CORRECTED_CANDIDATE)
    document = copy.deepcopy(artifact["document"])
    document["assumptions_and_dependencies"][17] = document[
        "assumptions_and_dependencies"
    ][17].replace("Revision 5", "Revision 4")
    result = b28.check_b28_history(document, artifact=artifact)
    assert result["ok"] is False
    assert any(
        finding["code"] == "WRONG_FIRST_APPLIED_REVISION"
        and finding["group"] == "B10 to B12"
        and finding["observed"] == 4
        and finding["expected"] == 5
        for finding in result["findings"]
    )

    schedule_document = copy.deepcopy(artifact["document"])
    history = _schedule_2(schedule_document)["revision_traceability"][
        "decision_application_history"
    ]
    entry = next(item for item in history if item["decision_group"] == "B10 to B12")
    entry["first_applied_revision"] = "Revision 4"
    schedule_result = b28.check_b28_history(schedule_document, artifact=artifact)
    assert schedule_result["ok"] is False
    assert any(
        finding["code"] == "WRONG_FIRST_APPLIED_REVISION"
        and finding["surface"].endswith("decision_application_history[1]")
        for finding in schedule_result["findings"]
    )

    # The stale sentence is rejected in auxiliary text as well (e.g. a review note or PDF).
    aux = b28.check_b28_history(
        artifact["document"],
        artifact=artifact,
        extra_texts={"review_note": "B10 to B12 were first applied in Revision 4."},
    )
    assert aux["ok"] is False
    assert any(
        finding["code"] == "WRONG_AUXILIARY_HISTORY"
        and finding["surface"] == "review_note"
        for finding in aux["findings"]
    )


@pytest.mark.skipif(
    not HAS_GENERATED_WORD,
    reason="NOT RUN: generated DOCX files are gitignored and not available in CI",
)
def test_b28_check_fails_old_revision_8_and_passes_corrected() -> None:
    old = _read(OLD_CANDIDATE)
    old_word = _word_text(DOCS / "phase5.18-revision-8-word.docx")
    old_evidence = sbl.build_evidence(sbl.load_live_inputs())[0]
    old_result = b28.check_b28_history(
        old["document"],
        artifact=old,
        pdf_text=old["pdf"]["text"],
        word_text=old_word,
        evidence_text=old_evidence,
    )
    assert old_result["ok"] is False
    assert old_result["finding_count"] >= 4
    assert {
        finding["surface"]
        for finding in old_result["findings"]
        if finding["code"] == "WRONG_FIRST_APPLIED_REVISION"
        and finding["group"] == "B10 to B12"
    } >= {
        "/assumptions_and_dependencies[17]",
        "/change_control",
        "/clauses[6]/body",
    }
    # The active legacy evidence also carries the stale sentence.
    assert "B10 to B12 were first applied in Revision 4" in old_evidence

    corrected_artifact = _read(CORRECTED_CANDIDATE)
    corrected_evidence = CORRECTED_EVIDENCE.read_text(encoding="utf-8")
    corrected_result = b28.check_b28_history(
        corrected_artifact["document"],
        artifact=corrected_artifact,
        pdf_text=corrected_artifact["pdf"]["text"],
        word_text=_word_text(CORRECTED_WORD),
        evidence_text=corrected_evidence,
    )
    assert corrected_result["ok"] is True
    assert corrected_result["finding_count"] == 0

    active_evidence_result = b28.check_b28_history(
        corrected_artifact["document"],
        artifact=corrected_artifact,
        pdf_text=corrected_artifact["pdf"]["text"],
        word_text=_word_text(CORRECTED_WORD),
        evidence_text=old_evidence,
    )
    assert active_evidence_result["ok"] is False
    assert any(
        finding["code"] == "WRONG_RENDERED_HISTORY"
        and finding["surface"] == "evidence_text"
        and finding["observed"] == 4
        for finding in active_evidence_result["findings"]
    )

    checks = _read(CHECKS)
    assert checks["negative_control"] == {
        "description": (
            "The historical Revision 8 candidate must fail B28 because B10-B12 are stated "
            "as Revision 4."
        ),
        "old_rev8_fails": True,
        "corrected_revision8_passes": True,
        "stale_active_evidence_fails": True,
    }
    assert checks["old_rev8"]["passes"] is False
    assert checks["corrected_candidate"]["passes"] is True


def test_user_facing_revision_numbering_is_consistent_and_off_by_one_is_rejected() -> None:
    artifact = _read(CORRECTED_CANDIDATE)
    document = artifact["document"]
    assert document["revision_number"] == 8
    assert document["revision_index"] == 7
    assert document["revision"] == 7
    assert document["revision_label"] == "Revision 8"
    assert artifact["revision_number"] == 8
    assert artifact["revision_index"] == 7
    assert artifact["revision_label"] == "Revision 8"
    assert artifact["record_revision"] == 8
    assert artifact["document_revision_field"] == 7

    wrong_number = copy.deepcopy(document)
    wrong_number["revision_number"] = 9
    result = b28.check_b28_history(wrong_number, artifact=artifact)
    assert result["ok"] is False
    codes = {finding["code"] for finding in result["findings"]}
    assert "REVISION_NUMBER_MISMATCH" in codes

    off_by_one = copy.deepcopy(document)
    off_by_one["revision"] = 6
    result = b28.check_b28_history(off_by_one, artifact=artifact)
    assert result["ok"] is False
    assert any(
        finding["code"] in {"LEGACY_REVISION_FIELD_MISMATCH", "OFF_BY_ONE_REVISION_FIELD"}
        for finding in result["findings"]
    )

    stale_label = copy.deepcopy(document)
    stale_label["revision_label"] = "Revision 7"
    result = b28.check_b28_history(stale_label, artifact=artifact)
    assert result["ok"] is False
    assert any(finding["code"] == "REVISION_LABEL_MISMATCH" for finding in result["findings"])


@pytest.mark.skipif(
    not HAS_GENERATED_WORD,
    reason="NOT RUN: generated DOCX files are gitignored and not available in CI",
)
def test_rendered_pdf_word_schedule2_and_digests_agree() -> None:
    artifact = _read(CORRECTED_CANDIDATE)
    assert _sha(CORRECTED_CANDIDATE) == CORRECTED_FILE_SHA
    assert canonical_digest(artifact["document"]) == CORRECTED_DOCUMENT_SHA
    assert artifact["document_sha256"] == CORRECTED_DOCUMENT_SHA
    assert artifact["pdf"]["sha256"] == _sha(CORRECTED_PDF)
    assert artifact["word_surface"]["sha256"] == _sha(CORRECTED_WORD)
    assert artifact["audited"] is False
    assert artifact["approved"] is False
    assert artifact["published"] is False
    assert artifact["paid_calls"] == 0
    assert artifact["paid_audits_completed"] == 0
    assert artifact["live_store_revision_row_inserted"] is False
    assert artifact["workspace_revision_pinned"] == 7
    assert artifact["candidate_state"] == (
        "CANDIDATE_PENDING_OWNER_AUTHORIZATION_FOR_PAID_AUDIT"
    )
    assert artifact["owner_authorization_status"] == "PENDING_OWNER_DECISION"

    reader = PdfReader(str(CORRECTED_PDF))
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    word_text = _word_text(CORRECTED_WORD)
    for surface in (pdf_text, word_text):
        assert "B10 to B12 were first applied in Revision 5" in surface
        assert "B10 to B12 were first applied in Revision 4" not in surface
        assert "B10 to B12 are recorded in the Phase 5.15A owner-decision record" in surface
    assert artifact["pdf"]["text"] == pdf_text
    assert artifact["pdf"]["consistency_ok"] is True
    assert artifact["document"]["blueprint_version"] == "1.4.0"
    assert artifact["commercial_record_version"] == "5.18A-1"

    schedule = _schedule_2(artifact["document"])
    history = {
        item["decision_group"]: item["first_applied_revision"]
        for item in schedule["revision_traceability"]["decision_application_history"]
    }
    assert history["B10 to B12"] == "Revision 5"
    assert schedule["owner_decision_record_version"] == "5.18A-1"


def test_diff_contains_only_b28_history_changes_and_preserves_cf01_cf02() -> None:
    diff = _read(DIFF)
    assert diff["old_candidate"]["document_sha256"] == OLD_DOCUMENT_SHA
    assert diff["corrected_candidate"]["document_sha256"] == CORRECTED_DOCUMENT_SHA
    assert diff["old_candidate"]["file_sha256"] == OLD_FILE_SHA
    assert diff["old_candidate"]["file_sha256"] == _sha(OLD_CANDIDATE)
    assert diff["corrected_candidate"]["file_sha256"] == _sha(CORRECTED_CANDIDATE)
    assert diff["only_b28_leaf_changes"] is True
    assert {change["path"] for change in diff["document_leaf_changes"]} == {
        "/assumptions_and_dependencies[17]",
        "/change_control",
        "/clauses[6]/body",
        "/schedules[1]/revision_traceability/decision_application_history[1]/first_applied_revision",
    }
    for change in diff["document_leaf_changes"]:
        if change["path"].endswith("first_applied_revision"):
            assert change["old"] == "Revision 4"
            assert change["new"] == "Revision 5"
        else:
            assert "B10 to B12" in str(change["old"])
            assert "Revision 4" in str(change["old"])
            assert "Revision 5" in str(change["new"])
    assert diff["cf01_cf02"]["all_unchanged"] is True
    assert diff["cf01_cf02"]["statement_counts_equal"] is True
    assert all(diff["protected_invariants"].values())
    assert diff["top_level_unchanged_except_metadata_and_derived"] is True
    assert set(diff["top_level_changed_keys"]) == {
        "candidate_state",
        "correction",
        "document",
        "document_sha256",
        "label",
        "owner_authorization_status",
        "pdf",
        "phase",
        "validation",
        "word_surface",
    }


@pytest.mark.skipif(
    not HAS_GENERATED_WORD,
    reason="NOT RUN: generated DOCX files are gitignored and not available in CI",
)
def test_deterministic_rebuild_reproduces_the_corrected_hashes(tmp_path: Path) -> None:
    old = _read(OLD_CANDIDATE)
    old["_file_sha256"] = _sha(OLD_CANDIDATE)
    inputs = sbl.load_live_inputs()
    rev7 = _read(ROOT / "tests" / "fixtures" / "phase518_rev7" / "revision-7-candidate.json")[
        "document"
    ]
    ordered_old = upgrade.build_scenario_b_revision_8_candidate(
        rev7, live_inputs=inputs
    )["document"]
    assert canonical_digest(ordered_old) == OLD_DOCUMENT_SHA
    assert ordered_old == old["document"]
    rebuilt = correction.make_corrected_artifact(
        old,
        pdf_path=tmp_path / "candidate.pdf",
        word_path=tmp_path / "candidate.docx",
        base_document=ordered_old,
    )
    rebuilt.pop("_file_sha256", None)
    artifact = _read(CORRECTED_CANDIDATE)
    assert rebuilt["document"] == artifact["document"]
    assert rebuilt["document_sha256"] == CORRECTED_DOCUMENT_SHA
    assert rebuilt["pdf"]["sha256"] == _sha(CORRECTED_PDF) == artifact["pdf"]["sha256"]
    assert rebuilt["word_surface"]["sha256"] == _sha(CORRECTED_WORD)
