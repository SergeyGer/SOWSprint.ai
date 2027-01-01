"""Phase 5.20B Attempt 02 — attempt-aware Workspace selection and display data.

These tests read the real post-Attempt-02 store read-only.  They use temporary review and
provisioning ledgers, so no real decision, confirmation, paid call or file write can occur.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from sowsprint.review.report import _lines
from sowsprint.workspace.attempts import (
    NOT_ASSESSED_TEXT,
    build_attempt_outcomes,
    load_attempt_finalization,
)
from sowsprint.workspace.config import WorkspaceConfig
from sowsprint.workspace.export import review_export_content
from sowsprint.workspace.insights import (
    consolidate_findings,
    load_audit_bundle,
    load_plan_binding,
)
from sowsprint.workspace.service import WorkspaceService

ROOT = Path(__file__).resolve().parents[1]
LIVE = ROOT / "data" / "scenario_b_live"
DOCS = ROOT / "docs" / "fin-509"
PREFIX = "phase5.20b-attempt02"
PRIMARY = "0030-audit-354afa7fe7b5483d"
DIAGNOSTIC_1 = "0032-audit-354afa7fe7b5483d"
DIAGNOSTIC_2 = "0034-audit-354afa7fe7b5483d"


def _live_config(tmp_path: Path) -> WorkspaceConfig:
    return WorkspaceConfig(
        store_root=LIVE,
        runs_db=LIVE / "runs.db",
        clarifications_db=LIVE / "clarifications.db",
        review_db=tmp_path / "review_workflow.db",
        provisioning_db=tmp_path / "provisioning.db",
        checkpoint_url=f"sqlite:///{tmp_path / 'checkpoints.db'}",
        audit_trail=LIVE / "audit-trail",
        label="REAL SCENARIO B REVIEW CONTOUR",
        synthetic=False,
    )


def _live_case(tmp_path: Path):
    config = _live_config(tmp_path)
    service = WorkspaceService(config)
    case = service.case("run-scenario-b-live-001")
    assert case is not None
    return config, service, case


def test_attempt_02_workspace_selects_exact_attempt_entries_and_both_outcomes(
    tmp_path: Path,
) -> None:
    config, _, case = _live_case(tmp_path)
    bundle = load_audit_bundle(config, case)
    outcomes = build_attempt_outcomes(case, bundle)
    assert [outcome.attempt for outcome in outcomes] == [1, 2]

    attempt_01, attempt_02 = outcomes
    assert attempt_01.quality_assessed is False
    assert attempt_01.quality_statement == NOT_ASSESSED_TEXT
    assert attempt_01.audit_entry_ids == ("0028-audit-354afa7fe7b5483d",)
    assert [audit.entry_id for audit in attempt_01.audits] == ["0028-audit-354afa7fe7b5483d"]
    assert attempt_01.occurrences == 0
    assert attempt_01.cost_usd == 0.0

    assert attempt_02.current is True
    assert attempt_02.audit_entry_ids == (PRIMARY, DIAGNOSTIC_1, DIAGNOSTIC_2)
    assert "0028-audit-354afa7fe7b5483d" not in attempt_02.audit_entry_ids
    assert [audit.execution_status for audit in attempt_02.audits] == ["PASS"] * 3
    assert [audit.quality_display for audit in attempt_02.audits] == ["FAIL"] * 3
    assert [audit.candidate_acceptance_status for audit in attempt_02.audits] == [
        "REJECTED",
        "REJECTED",
        "ACCEPTED",
    ]
    assert [audit.findings_count for audit in attempt_02.audits] == [1, 1, 2]
    assert [audit.blocking_count for audit in attempt_02.audits] == [1, 1, 0]
    assert attempt_02.cost_usd == pytest.approx(0.089363)
    assert attempt_02.prompt_tokens == 174621
    assert attempt_02.completion_tokens == 5066
    assert attempt_02.cached_tokens == 116408
    assert bundle.binding_primary_freeze_entry_id == "0029-freeze-audit-354afa7fe7b5483d"
    assert bundle.binding_diagnostic_freeze_entry_ids == (
        "0031-freeze-audit-354afa7fe7b5483d",
        "0033-freeze-audit-354afa7fe7b5483d",
    )


def test_consolidated_findings_are_deduplicated_with_three_sources(tmp_path: Path) -> None:
    config, _, case = _live_case(tmp_path)
    bundle = load_audit_bundle(config, case)
    findings = consolidate_findings(bundle)
    assert [finding.finding_id for finding in findings] == ["CF-01", "CF-02"]
    assert findings[0].coverage == 3
    assert findings[0].severity == "high"
    assert findings[0].sources == ("Primary", "Diagnostic 1", "Diagnostic 2")
    assert findings[1].coverage == 1
    assert findings[1].sources == ("Diagnostic 2",)
    assert findings[1].severity == "medium"


def test_plan_binding_uses_attempt_02_freeze_entry_not_attempt_01(tmp_path: Path) -> None:
    config, _, case = _live_case(tmp_path)
    bundle = load_audit_bundle(config, case)
    plan = load_plan_binding(config, case, bundle)
    assert plan.available and plan.bound
    assert plan.freeze_entry_id == "0029-freeze-audit-354afa7fe7b5483d"
    assert plan.freeze_entry_id != "0027-freeze-audit-354afa7fe7b5483d"
    assert plan.attempt_authorization_id == "SCENARIO-B-PHASE520B-REV9A1-ATTEMPT-02"


def test_review_export_lists_both_attempts(tmp_path: Path) -> None:
    _, _, case = _live_case(tmp_path)
    content = review_export_content(case)
    lines = "\n".join(_lines(content))
    assert "Audit attempt history — all attempts retained" in lines
    assert "Attempt 01" in lines
    assert "Attempt 02" in lines
    assert "Audit not completed. Document quality not assessed." in lines
    assert "0030-audit-354afa7fe7b5483d" in lines
    assert content.revision == "Revision 9"


def test_finalization_package_loads_ids_sources_quotes_and_origins(tmp_path: Path) -> None:
    store_root = tmp_path / "workspace"
    analysis = store_root / "attempt-analysis"
    analysis.mkdir(parents=True)
    for filename in (
        f"{PREFIX}-findings-consolidated.json",
        f"{PREFIX}-audit-comparison.json",
        f"{PREFIX}-discrepancy-analysis.json",
    ):
        (analysis / filename).write_bytes((DOCS / filename).read_bytes())
    config = _live_config(tmp_path)
    config = WorkspaceConfig(
        store_root=store_root,
        runs_db=config.runs_db,
        clarifications_db=config.clarifications_db,
        review_db=config.review_db,
        provisioning_db=config.provisioning_db,
        checkpoint_url=config.checkpoint_url,
        audit_trail=config.audit_trail,
        label=config.label,
        synthetic=False,
    )
    finalization = load_attempt_finalization(config)
    assert finalization.available
    assert finalization.finding_count == 2
    assert [finding["finding_id"] for finding in finalization.findings] == [
        "REV9-A2-FINDING-01",
        "REV9-A2-FINDING-02",
    ]
    shared, unique = finalization.findings
    assert {source["audit_entry_id"] for source in shared["sources"]} == {
        PRIMARY,
        DIAGNOSTIC_1,
        DIAGNOSTIC_2,
    }
    assert unique["sources"][0]["audit_entry_id"] == DIAGNOSTIC_2
    assert shared["severity"] == "high" and shared["classification"].startswith("Common to all 3")
    assert "Revision 8" in shared["contract_quotes"][0]["quote"]
    assert "Revision 9" in shared["contract_quotes"][2]["quote"]
    assert "new regression" in shared["origin"]["classification"]
    assert "newly detected existing" in unique["origin"]["classification"]
    comparison = finalization.comparison
    assert comparison["normalized_issue_family_jaccard"] == {
        "1-2": 1.0,
        "1-3": 0.5,
        "2-3": 0.5,
    }
    assert comparison["literal_finding_jaccard"] == {"1-2": 0.0, "1-3": 0.0, "2-3": 0.0}
    assert comparison["cost_and_tokens"]["totals"] == {
        "prompt_tokens": 174621,
        "completion_tokens": 5066,
        "cached_tokens": 116408,
        "cost_usd": 0.089363,
        "paid_calls": 3,
    }
    assert comparison["attempt_01_excluded_from_statistics"]["document_quality_status"] == (
        "NOT_ASSESSED"
    )
    discrepancy = finalization.discrepancy
    assert discrepancy["categories"]["possible_false_positives"] == []
    assert len(discrepancy["categories"]["owner_legal_questions"]) == 3
    assert discrepancy["next_cycle"]["automatic"] is False


def test_rejected_pdf_and_word_are_the_frozen_audited_candidate() -> None:
    binding = json.loads((DOCS / f"{PREFIX}-rejected-artifacts.json").read_text(encoding="utf-8"))
    assert binding["no_new_document_content"] is True
    rejected_pdf = DOCS / f"{PREFIX}-revision-9-rejected-candidate.pdf"
    rejected_word = DOCS / f"{PREFIX}-revision-9-rejected-candidate.docx"
    candidate_pdf = DOCS / "phase5.20a1-revision-9-candidate.pdf"
    candidate_word = DOCS / "phase5.20a1-revision-9-word.docx"
    assert hashlib.sha256(rejected_pdf.read_bytes()).hexdigest() == hashlib.sha256(
        candidate_pdf.read_bytes()
    ).hexdigest()
    # DOCX files are gitignored; the tracked candidate artifact records the exact Word
    # surface hash. Verify the binding against it and compare the files when present.
    candidate = json.loads(
        (DOCS / "phase5.20a1-revision-9-candidate.json").read_text(encoding="utf-8")
    )
    assert binding["artifacts"]["rejected_word"]["sha256"] == candidate["word_surface"]["sha256"]
    if rejected_word.is_file() and candidate_word.is_file():
        assert hashlib.sha256(rejected_word.read_bytes()).hexdigest() == hashlib.sha256(
            candidate_word.read_bytes()
        ).hexdigest()
    assert binding["artifacts"]["rejected_pdf"]["sha256"] == hashlib.sha256(
        candidate_pdf.read_bytes()
    ).hexdigest()
