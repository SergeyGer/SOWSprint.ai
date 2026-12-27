"""Phase 5.17E — Workspace audit insights, PDF/Word contract export and checks."""

from __future__ import annotations

import hashlib
import io
import shutil
from pathlib import Path

import pytest

from sowsprint.review.scenario_b_audit_trail import list_audit_records
from sowsprint.workspace.config import WorkspaceConfig
from sowsprint.workspace.export import (
    contract_docx_bytes,
    revision_diff_markdown,
)
from sowsprint.workspace.insights import (
    build_checks_dashboard,
    build_document_consistency,
    clarification_decision_mapping,
    consolidate_findings,
    load_audit_bundle,
    load_plan_binding,
)
from sowsprint.workspace.refresh import (
    refresh_real_workspace,
    refresh_synthetic_workspace,
)
from sowsprint.workspace.service import WorkspaceService
from sowsprint.workspace.synthetic import READY_A, READY_C, build_workspace

ROOT = Path(__file__).resolve().parents[1]
# Frozen Revision 7 fixture from 8071198 (kept on Rev7 while Phase 5.18 advances the live store).
LIVE = ROOT / "tests" / "fixtures" / "uat_workspace_517" / "scenario_b_live"


def _config(target: Path, *, synthetic: bool = False) -> WorkspaceConfig:
    return WorkspaceConfig(
        store_root=target,
        runs_db=target / "runs.db",
        clarifications_db=target / "clarifications.db",
        review_db=target / "review_workflow.db",
        provisioning_db=target / "provisioning.db",
        checkpoint_url=f"sqlite:///{target / 'checkpoints.db'}",
        audit_trail=target / "audit-trail",
        label="SYNTHETIC TEST STATE" if synthetic else "REAL SCENARIO B REVIEW CONTOUR",
        synthetic=synthetic,
    )


def _real_case(tmp_path: Path):
    target = tmp_path / "real"
    refresh_real_workspace(target, live_root=LIVE)
    config = _config(target)
    service = WorkspaceService(config)
    run = service.runs()[0]
    case = service.case(run.run_id)
    assert case is not None
    return target, config, service, case


def _audit_record_for(case, *, ordinal: int) -> dict:
    records = list_audit_records(LIVE / "audit-trail")
    for record in records:
        if record.get("record_type") == "input_freeze":
            continue
        identifiers = record.get("identifiers") or {}
        if (
            record.get("run_id") == case.run_id
            and int(record.get("revision_number") or 0) == case.revision_number
            and record.get("snapshot_digest") == case.snapshot_digest
            and int(identifiers.get("audit_ordinal") or 0) == ordinal
        ):
            return record
    raise AssertionError(f"no audit record for ordinal {ordinal}")


def test_primary_audit_is_selected_by_role_and_ordinal_not_by_latest_entry(tmp_path: Path) -> None:
    _, _, _, case = _real_case(tmp_path)
    bundle = load_audit_bundle(_config(tmp_path / "real"), case)
    primary_record = _audit_record_for(case, ordinal=1)
    assert bundle.primary.role == "primary"
    assert bundle.primary.ordinal == 1
    assert bundle.primary.entry_id == primary_record["audit_entry_id"]
    assert bundle.primary.audit_id == primary_record["audit_id"]
    assert bundle.primary.entry_id != _audit_record_for(case, ordinal=3)["audit_entry_id"]
    assert bundle.primary_mismatch == ""


def test_three_audits_expose_separate_verdicts_scores_findings_and_cost(tmp_path: Path) -> None:
    _, config, _, case = _real_case(tmp_path)
    bundle = load_audit_bundle(config, case)
    assert bundle.present_count == 3
    assert [view.ordinal for view in bundle.audits[:3]] == [1, 2, 3]
    assert [view.role for view in bundle.audits[:3]] == ["primary", "diagnostic", "diagnostic"]
    for view in bundle.audits[:3]:
        assert view.found
        assert view.raw_quality_score is not None
        assert view.calibrated_quality_score is not None
        assert view.deterministic_label in {"PASS", "FAIL", "UNVERIFIED"}
        assert view.audit_execution_status
        assert view.document_quality_status
        assert view.final_findings_count == len(view.findings)
        assert view.cost_usd > 0
        assert view.entry_id
    assert bundle.total_cost == pytest.approx(sum(view.cost_usd for view in bundle.audits[:3]))
    assert bundle.diagnostic_findings == sum(
        view.final_findings_count for view in bundle.diagnostics if view.found
    )


def test_consolidated_findings_cover_every_audit_occurrence(tmp_path: Path) -> None:
    _, config, _, case = _real_case(tmp_path)
    bundle = load_audit_bundle(config, case)
    findings = consolidate_findings(bundle)
    assert [finding.finding_id for finding in findings] == [
        f"CF-{index:02d}" for index in range(1, len(findings) + 1)
    ]
    source_findings = sum(view.final_findings_count for view in bundle.audits if view.found)
    consolidated_occurrences = sum(
        count for finding in findings for _, count in finding.per_audit
    )
    assert consolidated_occurrences == source_findings
    for finding in findings:
        assert finding.title.strip()
        assert finding.severity
        assert finding.sources
        assert finding.acceptance_classes
        coverage = sum(1 for _, count in finding.per_audit if count)
        assert coverage == len(finding.sources)
        if coverage == 3:
            assert finding.classification == "Common to all 3 audits"
        elif coverage == 2:
            assert finding.classification == "Shared by 2 audits"
        else:
            assert finding.classification == "Found by 1 audit"
    if case.revision_number == 7:
        # Primary + diagnostic 3 both report the repeated-rejection contradiction; diagnostic 3
        # additionally reports the SOWB-9 external-calls issue.  The semantic consolidation must
        # therefore produce exactly two unique findings.
        assert len(findings) == 2
        assert findings[0].coverage == 2
        assert findings[0].classification == "Shared by 2 audits"
        assert findings[1].coverage == 1
        assert findings[1].occurrences == ("Diagnostic 2 ×1",)


def test_jira_notion_plan_is_bound_to_the_exact_revision_digest(tmp_path: Path) -> None:
    target, config, _, case = _real_case(tmp_path)
    bundle = load_audit_bundle(config, case)
    plan = load_plan_binding(config, case, bundle)
    assert plan.available and plan.bound
    assert plan.snapshot_digest == case.snapshot_digest
    assert plan.plan.get("dry_run") is True
    assert plan.plan.get("external_calls_executed") == 0
    assert plan.plan.get("live_execution_allowed") is False
    assert plan.calls
    records = list_audit_records(target / "audit-trail")
    freeze = next(
        record
        for record in records
        if record.get("audit_entry_id") == plan.freeze_entry_id
        and record.get("record_type") == "input_freeze"
    )
    assert freeze["snapshot_digest"] == case.snapshot_digest
    expected = freeze["files"]["jira-notion-test-plan.json"]
    assert hashlib.sha256(
        (target / "audit-trail" / "audits" / plan.freeze_entry_id / "jira-notion-test-plan.json").read_bytes()
    ).hexdigest() == expected
    assert plan.plan_sha256 == expected


def test_pdf_and_word_contract_are_complete_and_consistent(tmp_path: Path) -> None:
    from docx import Document

    _, _, _, case = _real_case(tmp_path)
    assert isinstance(case.revision.document, dict)
    status_note = (
        f"{case.revision_label} · {case.business_status} · REAL SCENARIO B copy — "
        "not approved for publication; no real human approval recorded"
    )
    consistency = build_document_consistency(
        case.revision.document,
        revision_label=case.revision_label,
        status_note=status_note,
    )
    assert consistency.status == "PASS", consistency.detail
    assert consistency.ok
    assert consistency.pdf_bytes > 10_000
    assert consistency.word_bytes > 10_000
    assert consistency.pdf_sha256 and consistency.word_sha256
    assert len(consistency.checks) >= 10
    word = Document(io.BytesIO(contract_docx_bytes(
        case.revision.document,
        revision_label=case.revision_label,
        status_note=status_note,
    )))
    text = "\n".join(paragraph.text for paragraph in word.paragraphs)
    assert f"User-facing Workspace revision: {case.revision_label}" in text
    assert status_note in text
    for clause in (case.revision.document.get("clauses") or []):
        assert str(clause.get("heading") or "")[:40] in text
    assert str(case.revision.document.get("title") or "") in text


def test_mandatory_checks_dashboard_has_every_required_row(tmp_path: Path) -> None:
    _, config, _, case = _real_case(tmp_path)
    bundle = load_audit_bundle(config, case)
    consistency = build_document_consistency(
        case.revision.document or {},
        revision_label=case.revision_label,
        status_note=f"{case.revision_label} · {case.business_status} · TEST ONLY",
    )
    checks = build_checks_dashboard(case, bundle, document_consistency=consistency)
    by_key = {check.key: check for check in checks}
    assert set(by_key) == {
        "deterministic",
        "semantic_evidence",
        "audit_trail",
        "commercial_integrity",
        "pdf_word",
        "approval_gates",
    }
    assert by_key["audit_trail"].status == "PASS"
    assert by_key["approval_gates"].ok == case.gate.allowed
    assert by_key["approval_gates"].detail == case.gate.reason
    assert by_key["pdf_word"].status == "PASS"
    assert by_key["deterministic"].status in {"PASS", "FAIL", "UNVERIFIED"}
    for check in checks:
        assert check.label
        assert check.status in {"PASS", "FAIL", "UNVERIFIED", "NOT APPLICABLE"}


def test_clarification_history_exists_and_decision_mapping_is_explicit(tmp_path: Path) -> None:
    _, _, service, case = _real_case(tmp_path)
    requests, error = service.clarifications(case.run_id)
    assert error == ""
    assert requests, "the real review contour should expose its clarification history"
    statuses = {str(item.get("status") or "").lower() for item in requests}
    assert statuses <= {"open", "answered", "closed", "partially_answered"}
    assert any(
        clarification_decision_mapping(item)
        for item in requests
    ), "at least one recorded answer should map to a named owner decision"
    assert clarification_decision_mapping(
        {"origin": "B13 owner decision; applied deterministically in Scenario B Revision 6"}
    ) == ("B13",)
    assert clarification_decision_mapping(
        {"answer": "Resolved from OD-7 and B22 owner decisions."}
    ) == ("OD-7", "B22")


def test_synthetic_three_audits_are_exposed_and_plan_is_not_fabricated(tmp_path: Path) -> None:
    target = tmp_path / "synthetic"
    build_workspace(target, copy_live=False, live_root=LIVE)
    config = _config(target, synthetic=True)
    service = WorkspaceService(config)
    case = service.case(READY_A)
    assert case is not None
    assert case.audit_binding is not None
    assert case.audit_binding.ok
    bundle = load_audit_bundle(config, case)
    assert bundle.primary.found
    assert bundle.primary.source == "audit_trail"
    assert bundle.audit_group_id == case.audit_binding.audit_group_id
    assert bundle.binding_ok
    assert len(bundle.diagnostics) == 2
    assert all(view.found for view in bundle.diagnostics)
    assert not bundle.missing_diagnostics
    # The synthetic contour has no immutable real audit input freeze, so no plan is invented.
    plan = load_plan_binding(config, case, bundle)
    assert not plan.available
    consistency = build_document_consistency(
        case.revision.document or {},
        revision_label=case.revision_label,
        status_note="SYNTHETIC TEST STATE — fixture",
    )
    checks = build_checks_dashboard(case, bundle, document_consistency=consistency)
    by_key = {check.key: check for check in checks}
    assert by_key["audit_trail"].status == "PASS"
    assert by_key["approval_gates"].ok == case.gate.allowed
    assert case.gate.allowed, "the synthetic Ready A fixture should be approvable"


def test_synthetic_refresh_copies_the_audit_group_and_preserves_its_decisions(
    tmp_path: Path,
) -> None:
    target = tmp_path / "synthetic"
    build_workspace(target, copy_live=False, live_root=LIVE)
    service = WorkspaceService(_config(target, synthetic=True))
    case = service.case(READY_C)
    assert case is not None
    service.approve(
        run_id=READY_C,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="synthetic-owner",
        actor_role="viewer,reviewer,approver,provisioning_authorizer",
    )
    # Simulate an older synthetic target without the new explicit audit-group entries; the
    # refresh must restore them from the regenerated fixtures while keeping the decision ledger.
    shutil.rmtree(target / "audit-trail")
    meta = refresh_synthetic_workspace(target, live_root=LIVE)
    assert meta["decisions"]["preserved"]
    config = _config(target, synthetic=True)
    refreshed = WorkspaceService(config)
    ready = refreshed.case(READY_A)
    assert ready is not None and ready.gate.allowed
    assert ready.audit_binding is not None and ready.audit_binding.ok
    bundle = load_audit_bundle(config, ready)
    assert bundle.present_count == 3
    assert bundle.binding_ok
    assert bundle.primary_source == "audit_trail"
    assert len(list_audit_records(target / "audit-trail")) == 24
    history = refreshed.decision_history(READY_C)
    assert len(history) == 1 and history[0].decision == "approve"


def test_contract_word_export_uses_canonical_revision_diff_labels(tmp_path: Path) -> None:
    _, _, service, case = _real_case(tmp_path)
    revisions = service.revisions(case.run_id)
    assert len(revisions) >= 2
    previous = revisions[-2]
    current = revisions[-1]
    from sowsprint.models import SOWDocument

    rendered = revision_diff_markdown(
        SOWDocument.model_validate(previous.document or {}),
        SOWDocument.model_validate(current.document or {}),
        previous_label=previous.revision_label,
        current_label=current.revision_label,
    )
    assert rendered.startswith(
        f"# {previous.revision_label} → {current.revision_label}"
    )
    assert "internal index" not in rendered.splitlines()[0]
