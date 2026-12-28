"""Phase 5.17 UAT remediation unit tests (independent UAT P0-01..P1-07).

All mutations happen in pytest temporary copies; the frozen a4edd08 fixture and the repository's
working stores are read only.  The independent UAT file ``test_uat_workspace_516.py`` remains the
acceptance gate; these tests add the server-side, conflict, migration and report details it does
not pin directly.
"""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import sqlite3
from pathlib import Path

import pytest

from sowsprint.models import SOWDocument
from sowsprint.review.clarification_workflow import ClarificationStore
from sowsprint.review.report import docx_bytes, pdf_bytes
from sowsprint.workspace.auth_context import ServerAuthContext
from sowsprint.workspace.config import READ_ONLY_COPY_MARKER, WorkspaceConfig
from sowsprint.workspace.decisions import ApprovalBlockedError, WorkspaceDecisionError
from sowsprint.workspace.export import review_export_content, revision_diff_markdown
from sowsprint.workspace.publication import evaluate_workspace_publication
from sowsprint.workspace.refresh import WorkspaceRefreshError, refresh_real_workspace
from sowsprint.workspace.roles import WorkspacePermissionError
from sowsprint.workspace.service import WorkspaceService
from sowsprint.workspace.synthetic import READY_A, build_workspace

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "uat_workspace_516" / "scenario_b_live"
RUN = "run-scenario-b-live-001"


def settings(folder: Path, *, synthetic: bool = False) -> WorkspaceConfig:
    return WorkspaceConfig(
        store_root=folder,
        runs_db=folder / "runs.db",
        clarifications_db=folder / "clarifications.db",
        review_db=folder / "review_workflow.db",
        provisioning_db=folder / "provisioning.db",
        checkpoint_url=f"sqlite:///{folder / 'checkpoints.db'}",
        audit_trail=folder / "audit-trail",
        label="SYNTHETIC TEST STATE" if synthetic else "UAT local",
        synthetic=synthetic,
    )


def frozen_scenario(tmp_path: Path) -> tuple[Path, Path, WorkspaceService]:
    source = tmp_path / "source"
    target = tmp_path / "target"
    source.mkdir()
    for name in ("runs.db", "clarifications.db"):
        shutil.copy2(FIXTURE / name, source / name)
    shutil.copytree(FIXTURE / "audit-trail", source / "audit-trail")
    refresh_real_workspace(target, live_root=source)
    # Phase 5.17F: a real contour resolves write permissions from a trusted server-side account
    # context.  This fixture injects the same role set the browser owner account holds.
    auth = ServerAuthContext.from_accounts(
        [
            ("reviewer", "reviewer"),
            ("approver", "approver"),
            ("owner", "viewer,reviewer,approver,provisioning_authorizer"),
        ]
    )
    return source, target, WorkspaceService(settings(target), auth_context=auth)


def _session_token(service: WorkspaceService, username: str) -> str:
    """Test-side session issuance through the service's trusted store (Issue #449)."""
    return service.session_store().issue(username, service.auth_context()).token


def synthetic_ready(tmp_path: Path) -> tuple[Path, WorkspaceService]:
    target = tmp_path / "synthetic"
    build_workspace(target, copy_live=False, live_root=FIXTURE)
    return target, WorkspaceService(settings(target, synthetic=True))


def _add_question(
    path: Path, request_id: str, *, answer: str = "", run_id: str = "run-uat-test"
) -> None:
    with sqlite3.connect(path) as db:
        db.execute(
            "INSERT INTO clarification_requests "
            "(request_id,run_id,finding_key,category,location,question,why,status,answer,"
            "answered_by,created_at,answered_at,source_revision,origin) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                request_id,
                run_id,
                "test-only",
                "commercial",
                "4, 5, Schedule 2 payment_schedule",
                "UAT test question about P6?",
                "test",
                "answered" if answer else "open",
                answer,
                "local" if answer else "",
                "2026-12-20",
                "2026-12-21" if answer else "",
                5,
                "synthetic",
            ),
        )


# --- P0-01: server-side answer permission -------------------------------------------------
def test_viewer_answer_is_refused_and_row_is_unchanged(tmp_path: Path) -> None:
    target, service = synthetic_ready(tmp_path)
    with sqlite3.connect(target / "clarifications.db") as db:
        before = db.execute(
            "SELECT status, answer, answered_by, source_revision, origin FROM "
            "clarification_requests ORDER BY request_id LIMIT 1"
        ).fetchone()
        request_id = db.execute(
            "SELECT request_id FROM clarification_requests ORDER BY request_id LIMIT 1"
        ).fetchone()[0]
    with pytest.raises(WorkspacePermissionError):
        service.answer_clarification(
            request_id, "viewer must not save", actor_id="viewer", actor_role="viewer"
        )
    with sqlite3.connect(target / "clarifications.db") as db:
        after = db.execute(
            "SELECT status, answer, answered_by, source_revision, origin FROM "
            "clarification_requests WHERE request_id = ?",
            (request_id,),
        ).fetchone()
    assert after == before
    assert after[0] == "open"


def test_reviewer_and_approver_can_answer_with_applied_revision(tmp_path: Path) -> None:
    target, service = synthetic_ready(tmp_path)
    with sqlite3.connect(target / "clarifications.db") as db:
        request_id = db.execute(
            "SELECT request_id FROM clarification_requests LIMIT 1"
        ).fetchone()[0]
    for actor, role in (("reviewer", "reviewer"), ("approver", "approver")):
        updated = service.answer_clarification(
            request_id, f"answer by {actor}", actor_id=actor, actor_role=role
        )
        assert updated.answered_by == actor
        assert updated.source_revision == 5 and updated.origin == "synthetic"
        store = ClarificationStore(target / "clarifications.db")
        try:
            assert store.applied_revision_of(request_id) == 5
        finally:
            store.close()


def test_read_only_copy_refuses_answers_server_side(tmp_path: Path) -> None:
    target, _ = synthetic_ready(tmp_path)
    (target / READ_ONLY_COPY_MARKER).write_text("read only", encoding="utf-8")
    read_only_service = WorkspaceService(settings(target, synthetic=True))
    allowed, reason = read_only_service.clarification_write_status()
    assert not allowed and "read-only" in reason
    with sqlite3.connect(target / "clarifications.db") as db:
        request_id, status_before = db.execute(
            "SELECT request_id, status FROM clarification_requests LIMIT 1"
        ).fetchone()
    with pytest.raises(WorkspaceDecisionError):
        read_only_service.answer_clarification(
            request_id, "not saved", actor_id="owner", actor_role="reviewer,approver"
        )
    with sqlite3.connect(target / "clarifications.db") as db:
        assert db.execute(
            "SELECT status FROM clarification_requests WHERE request_id = ?", (request_id,)
        ).fetchone()[0] == status_before


# --- P0-02: status allow-list and re-checks ------------------------------------------------
def test_audited_ready_revision_is_not_approvable_after_requirement_change(
    tmp_path: Path,
) -> None:
    """Phase 5.17F P0: only ACCEPTED is approvable; AUDITED is insufficient.

    This supersedes the Phase 5.17 expectation (PR #447) that an audited revision was ready for
    approval when every other gate passed.  All other gates still pass here; only the status
    differs from the accepted positive control below.
    """
    target, service = synthetic_ready(tmp_path)
    with sqlite3.connect(target / "runs.db") as db:
        db.execute(
            "UPDATE revisions SET status = 'audited' WHERE run_id = ?", (READY_A,)
        )
    case = service.case(READY_A)
    assert case is not None and not case.approvable
    assert "revision_status" in [check.code for check in case.gate.failed]
    with pytest.raises(ApprovalBlockedError):
        service.approve(
            run_id=READY_A,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="approver",
            actor_role="approver",
        )
    assert service.decision_history(READY_A) == ()
    # Positive control: the same fixture with ACCEPTED remains approvable.
    with sqlite3.connect(target / "runs.db") as db:
        db.execute(
            "UPDATE revisions SET status = 'accepted' WHERE run_id = ?", (READY_A,)
        )
    accepted = service.case(READY_A)
    assert accepted is not None and accepted.approvable
    approved = service.approve(
        run_id=READY_A,
        revision_number=accepted.revision_number,
        snapshot_digest=accepted.snapshot_digest,
        actor_id="approver",
        actor_role="approver",
    )
    assert approved.is_approved


@pytest.mark.parametrize(
    "status", ["paused", "rejected", "audited", "unrecognised_state", ""]
)
def test_status_change_between_show_and_click_blocks_approval(
    tmp_path: Path, status: str
) -> None:
    target, service = synthetic_ready(tmp_path)
    shown = service.case(READY_A)
    assert shown is not None and shown.approvable
    with sqlite3.connect(target / "runs.db") as db:
        db.execute(
            "UPDATE revisions SET status = ? WHERE run_id = ? AND number = ?",
            (status, READY_A, shown.revision_number),
        )
    with pytest.raises(ApprovalBlockedError):
        service.approve(
            run_id=READY_A,
            revision_number=shown.revision_number,
            snapshot_digest=shown.snapshot_digest,
            actor_id="approver",
            actor_role="approver",
        )
    assert service.decision_history(READY_A) == ()
    assert not service.case(READY_A).approvable


def test_publication_rechecks_status_after_approval(tmp_path: Path) -> None:
    target, service = synthetic_ready(tmp_path)
    case = service.case(READY_A)
    service.approve(
        run_id=READY_A,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="approver",
        actor_role="approver",
    )
    with sqlite3.connect(target / "runs.db") as db:
        db.execute("UPDATE revisions SET status = 'paused' WHERE run_id = ?", (READY_A,))
    decision = evaluate_workspace_publication(
        settings(target, synthetic=True), run_id=READY_A, require_provisioning=False
    )
    assert not decision.allowed
    assert "approval gate is blocked" in decision.reason


# --- P0-03: refresh preserves answers and stops on conflict --------------------------------
def test_refresh_conflict_stops_and_keeps_local_copy_intact(tmp_path: Path) -> None:
    source, target, _ = frozen_scenario(tmp_path)
    request_id = "clar-uat-conflict-only"
    _add_question(source / "clarifications.db", request_id)
    refresh_real_workspace(target, live_root=source)
    local_store = ClarificationStore(target / "clarifications.db")
    local_store.answer(request_id, "local answer", answered_by="local-owner", applied_revision=6)
    local_store.close()
    source_store = ClarificationStore(source / "clarifications.db")
    source_store.answer(request_id, "source answer", answered_by="source-owner", applied_revision=5)
    source_store.close()
    before = hashlib.sha256((target / "clarifications.db").read_bytes()).hexdigest()
    with pytest.raises(WorkspaceRefreshError, match="conflict"):
        refresh_real_workspace(target, live_root=source)
    after = hashlib.sha256((target / "clarifications.db").read_bytes()).hexdigest()
    assert after == before, "a conflicting refresh must not touch the local clarification store"
    with sqlite3.connect(target / "clarifications.db") as db:
        row = db.execute(
            "SELECT status, answer, answered_by FROM clarification_requests WHERE request_id = ?",
            (request_id,),
        ).fetchone()
    assert row == ("answered", "local answer", "local-owner")


def test_refresh_preserves_metadata_and_adds_new_source_questions(tmp_path: Path) -> None:
    source, target, service = frozen_scenario(tmp_path)
    request_id = "clar-uat-preserve-only"
    _add_question(source / "clarifications.db", request_id, run_id=RUN)
    refresh_real_workspace(target, live_root=source)
    service.answer_clarification(
        request_id,
        "local workspace answer",
        actor_id="reviewer",
        session_token=_session_token(service, "reviewer"),
    )
    new_question = "clar-uat-new-source-only"
    _add_question(source / "clarifications.db", new_question)
    refresh_real_workspace(target, live_root=source)
    with sqlite3.connect(target / "clarifications.db") as db:
        preserved = db.execute(
            "SELECT status, answer, answered_by, source_revision, origin, applied_revision "
            "FROM clarification_requests WHERE request_id = ?",
            (request_id,),
        ).fetchone()
        new_row = db.execute(
            "SELECT status FROM clarification_requests WHERE request_id = ?",
            (new_question,),
        ).fetchone()
    assert preserved[:5] == ("answered", "local workspace answer", "reviewer", 5, "synthetic")
    assert preserved[5] == 6
    assert new_row == ("open",)


# --- P1-04: legacy primary audit display and publication basis -----------------------------
def test_frozen_rev6_primary_audit_is_0010_and_legacy_binding_stays_blocked(
    tmp_path: Path,
) -> None:
    _, target, service = frozen_scenario(tmp_path)
    case = service.case(RUN)
    assert case is not None
    assert case.audit_trail_entry["entry_id"] == "0010-audit-14a898e3385500ea"
    binding = case.audit_binding
    assert binding is not None
    assert not binding.binding_ok and not binding.ok
    assert binding.primary_entry_id == "0010-audit-14a898e3385500ea"
    assert binding.primary is not None and binding.primary.role == "primary"
    assert {item.audit_entry_id for item in binding.diagnostics} == {
        "0012-audit-14a898e3385500ea",
        "0014-audit-14a898e3385500ea",
    }
    assert "audit_binding" in [check.code for check in case.gate.failed]
    publication = evaluate_workspace_publication(
        settings(target), run_id=RUN, require_provisioning=True
    )
    assert publication.audit_trail is not None
    assert publication.audit_trail.entry_id == "0010-audit-14a898e3385500ea"
    assert not publication.audit_trail.ok and not publication.approval_eligible


# --- P1-05: full findings and system/human separation --------------------------------------
def test_review_export_is_untruncated_and_separates_system_from_human(tmp_path: Path) -> None:
    _, _, service = frozen_scenario(tmp_path)
    case = service.case(RUN)
    content = review_export_content(case)
    assert content.extra == ()  # no human decision has been recorded
    assert "Approval blocked" in content.system_status
    for finding, row in zip(case.revision.findings, content.rows, strict=True):
        assert row.claim == finding["description"]
        assert row.location == finding.get("location")
    for blob in (pdf_bytes(content), docx_bytes(content)):
        if blob.startswith(b"%PDF"):
            import pymupdf

            with pymupdf.open(stream=blob, filetype="pdf") as document:
                text = " ".join(page.get_text() for page in document)
        else:
            from docx import Document

            doc = Document(io.BytesIO(blob))
            text = " ".join(
                [paragraph.text for paragraph in doc.paragraphs]
                + [cell.text for table in doc.tables for row in table.rows for cell in row.cells]
            )
        joined = " ".join(text.split())
        assert "System status (automated gate — not a human reviewer decision)" in joined
        assert "Reviewer decisions recorded" not in joined
        for finding in case.revision.findings:
            assert " ".join(finding["description"].split()) in joined


# --- P1-06: provenance preserved, applied revision separate --------------------------------
def test_answer_preserves_provenance_and_records_applied_revision(tmp_path: Path) -> None:
    path = tmp_path / "clarifications.db"
    initial = ClarificationStore(path)
    initial.close()
    _add_question(path, "clar-applied-rev")
    store = ClarificationStore(path)
    try:
        first = store.answer(
            "clar-applied-rev", "first answer", answered_by="reviewer", applied_revision=7
        )
        assert (first.source_revision, first.origin) == (5, "synthetic")
        assert store.applied_revision_of("clar-applied-rev") == 7
        second = store.answer(
            "clar-applied-rev", "revised answer", answered_by="approver", applied_revision=8
        )
        assert (second.source_revision, second.origin) == (5, "synthetic")
        assert store.applied_revision_of("clar-applied-rev") == 8
    finally:
        store.close()


def test_legacy_clarification_table_gains_applied_revision(tmp_path: Path) -> None:
    path = tmp_path / "legacy.db"
    with sqlite3.connect(path) as db:
        db.execute(
            """CREATE TABLE clarification_requests (
                request_id TEXT PRIMARY KEY, run_id TEXT NOT NULL, finding_key TEXT NOT NULL,
                category TEXT NOT NULL, location TEXT NOT NULL, question TEXT NOT NULL,
                why TEXT NOT NULL, status TEXT NOT NULL, answer TEXT NOT NULL DEFAULT '',
                answered_by TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
                answered_at TEXT NOT NULL DEFAULT '', source_revision INTEGER NOT NULL DEFAULT 0,
                origin TEXT NOT NULL DEFAULT '')"""
        )
        db.execute(
            "INSERT INTO clarification_requests (request_id,run_id,finding_key,category,location,"
            "question,why,status,created_at,source_revision,origin) "
            "VALUES ('clar-legacy','run-legacy','key','commercial','Clause 4','Q?','why','open',"
            "'2026-12-20',5,'synthetic')"
        )
    store = ClarificationStore(path)
    try:
        columns = {
            row[1] for row in store._db.execute("PRAGMA table_info(clarification_requests)")
        }
        assert "applied_revision" in columns
        updated = store.answer("clar-legacy", "legacy answer", applied_revision=9)
        assert (updated.source_revision, updated.origin) == (5, "synthetic")
        assert store.applied_revision_of("clar-legacy") == 9
    finally:
        store.close()


# --- P1-07: revision diff includes appendices, structured fields and payment focus ----------
def test_rev5_to_rev6_diff_covers_appendices_structured_fields_and_payment(tmp_path: Path) -> None:
    with sqlite3.connect(f"file:{FIXTURE / 'runs.db'}?mode=ro", uri=True) as db:
        documents = {
            number: json.loads(
                db.execute(
                    "SELECT document FROM revisions WHERE number = ?", (number,)
                ).fetchone()[0]
            )
            for number in (5, 6)
        }
    rendered = revision_diff_markdown(
        SOWDocument.model_validate(documents[5]),
        SOWDocument.model_validate(documents[6]),
        previous_label="Revision 5",
        current_label="Revision 6",
    )
    assert rendered.startswith("# Revision 5 → Revision 6")
    assert "## Structured fields changed" in rendered
    assert "## Appendices and schedules changed" in rendered
    assert "## Payment and acceptance changes (highlighted separately)" in rendered
    assert "blueprint_version" in rendered and "1.2.0" in rendered
    assert "schedule_basis" in rendered
    assert "Schedule 1" in rendered and "Schedule 2" in rendered
    assert "SOWB-13" in rendered
    assert "final_acceptance_definition" in rendered
    assert "payment_schedule" in rendered and "P6" in rendered
    assert "Comparison boundaries" in rendered
