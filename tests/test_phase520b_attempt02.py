"""Phase 5.20B Attempt 02 preconditions, journal, history and offline dry-run tests.

No test here makes a real model/network call or writes the live store, audit
trail, budget ledger or row 9.  The archived offline dry-run remains the
evidence of the pre-run all-pass/negative matrix; the same matrix is replayed
only against a frozen post-0028 copy reconstructed from the recorded pre-run
commit.  Current-state assertions cover the completed Attempt 02 run.
"""

from __future__ import annotations

import dataclasses
import hashlib
import io
import json
import pathlib
import shutil
import subprocess
import sys
import tarfile

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import phase520b_attempt02_common as a02  # noqa: E402
import phase520b_attempt02_run as runner  # noqa: E402
import phase520b_common as common  # noqa: E402

from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_audit_trail as trail  # noqa: E402
from sowsprint.review import scenario_b_phase520b_attempt02 as attempt  # noqa: E402

ORIGINAL_ROW9_AUDIT_SHA256 = (
    "2934b2e112783767ea60d00c46ce02061eabe00f27cf0d589ee08a01efbcaa3d"
)
# Commit recorded immediately before the live Attempt 02 run.  The pre-run state
# (28 audit records, 15 ledger attempts, row 9 Attempt 01) is frozen there.
PRE_ATTEMPT02_COMMIT = "a62654d9da65434daa8cb573f7ca8916f01f020d"
PRE_RUN_AUDIT_TRAIL = "data/scenario_b_live/audit-trail"
PRE_RUN_STATE_FILES = {
    "data/scenario_b_live/runs.db",
    "data/scenario_b_live/clarifications.db",
    PRE_RUN_AUDIT_TRAIL,
    "docs/fin-509/phase5.12b-budget.json",
    "docs/fin-509/phase5.20b-preflight.json",
    "docs/fin-509/phase5.20b-owner-authorization.json",
    "docs/fin-509/phase5.20b-call-journal.jsonl",
    "docs/fin-509/phase5.20b-attempt02-authorization.json",
}
LOCAL_ONLY_WORD_INPUT = "docs/fin-509/phase5.20a1-revision-9-word.docx"


def _git_commit_available() -> bool:
    return (
        subprocess.run(
            ["git", "-C", str(ROOT), "cat-file", "-e", f"{PRE_ATTEMPT02_COMMIT}^{{commit}}"],
            capture_output=True,
        ).returncode
        == 0
    )


def _tracked_paths_at_commit() -> set[str]:
    listing = subprocess.run(
        ["git", "-C", str(ROOT), "ls-tree", "-r", "--name-only", PRE_ATTEMPT02_COMMIT],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return set(listing.splitlines())


def _extract_commit_paths(destination: pathlib.Path, paths: set[str]) -> None:
    archive = subprocess.run(
        [
            "git",
            "-C",
            str(ROOT),
            "archive",
            PRE_ATTEMPT02_COMMIT,
            "--",
            *sorted(paths),
        ],
        check=True,
        capture_output=True,
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as bundle:
        bundle.extractall(destination, filter="data")


def _materialize_pre_run_base(root: pathlib.Path) -> None:
    """Rebuild the exact post-0028 store in ``root`` without touching live data."""
    archived_preflight = a02.read_json(a02.ATTEMPT02_PREFLIGHT)
    binding_paths = {
        item["path"]
        for section in ("approved_inputs", "frozen_input_bindings")
        for item in (archived_preflight.get(section) or {}).values()
    }
    wanted = set(PRE_RUN_STATE_FILES) | binding_paths
    tracked = _tracked_paths_at_commit()
    tracked_paths = {
        path
        for path in wanted
        if path in tracked
        or any(entry.startswith(path + "/") for entry in tracked)
    }
    _extract_commit_paths(root, tracked_paths)
    pruned = {"docs/fin-509/phase5.20b-attempt02-call-journal.jsonl"}
    for relative in sorted(wanted - tracked_paths):
        if relative in pruned:
            continue
        source = ROOT / relative
        if source.is_file():
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
    # The archived call journal is append-only: only the frozen header is pre-run.
    live_journal = ROOT / "docs" / "fin-509" / "phase5.20b-attempt02-call-journal.jsonl"
    header = live_journal.read_text(encoding="utf-8").splitlines()[0] + "\n"
    assert hashlib.sha256(header.encode("utf-8")).hexdigest() == (
        (archived_preflight.get("journal_binding") or {}).get("sha256")
    )
    journal = root / "docs" / "fin-509" / "phase5.20b-attempt02-call-journal.jsonl"
    journal.write_text(header, encoding="utf-8")


def _frozen_paths(root: pathlib.Path) -> a02.Attempt02Paths:
    live = a02.live_paths()

    def rebase(path: pathlib.Path) -> pathlib.Path:
        return root / path.resolve().relative_to(ROOT.resolve())

    return dataclasses.replace(
        live,
        state_root=rebase(live.state_root),
        runs_db=rebase(live.runs_db),
        clarifications_db=rebase(live.clarifications_db),
        review_db=rebase(live.review_db),
        provisioning_db=rebase(live.provisioning_db),
        audit_root=rebase(live.audit_root),
        budget_ledger=rebase(live.budget_ledger),
        old_authorization=rebase(live.old_authorization),
        old_journal=rebase(live.old_journal),
        old_preflight=rebase(live.old_preflight),
        new_authorization=rebase(live.new_authorization),
        new_journal=rebase(live.new_journal),
        new_preflight=rebase(live.new_preflight),
        new_result=rebase(live.new_result),
        new_audit_report=rebase(live.new_audit_report),
        new_budget=rebase(live.new_budget),
        new_history=rebase(live.new_history),
        new_workspace_status=rebase(live.new_workspace_status),
        call_captures={key: rebase(value) for key, value in live.call_captures.items()},
        audit_reports={key: rebase(value) for key, value in live.audit_reports.items()},
        freeze_summaries={
            key: rebase(value) for key, value in live.freeze_summaries.items()
        },
        mandate_preflights={
            key: rebase(value) for key, value in live.mandate_preflights.items()
        },
        isolated=False,
    )


@pytest.fixture(scope="module")
def frozen_pre_run(tmp_path_factory):
    if not _git_commit_available():
        pytest.skip(
            "NOT RUN: pre-run git history (pre-Attempt-02 commit) is not available in this checkout; "
            "archived evidence and post-run state are verified by the remaining tests"
        )
    root = tmp_path_factory.mktemp("phase520b-attempt02-pre-run") / "repo"
    root.mkdir(parents=True)
    _materialize_pre_run_base(root)
    paths = _frozen_paths(root)
    archived = a02.read_json(a02.ATTEMPT02_OFFLINE_DRYRUN)
    # The reconstruction must hash-identically to the archived pre-run state.
    assert a02.live_state_hashes(paths) == archived["live_protected_before_sha256"]
    return {"root": root, "paths": paths}


@pytest.fixture(scope="module")
def offline_evidence(frozen_pre_run, tmp_path_factory):
    if not (ROOT / LOCAL_ONLY_WORD_INPUT).is_file():
        pytest.skip("NOT RUN: local-only gitignored DOCX preflight input is absent")
    root = frozen_pre_run["root"]
    paths = frozen_pre_run["paths"]
    workdir = tmp_path_factory.mktemp("phase520b-attempt02-offline")

    def frozen_relative(path: pathlib.Path) -> str:
        resolved = pathlib.Path(path).resolve()
        for base in (root.resolve(), ROOT.resolve()):
            try:
                return str(resolved.relative_to(base))
            except ValueError:
                continue
        raise AssertionError(f"path outside frozen and live roots: {resolved}")

    original_relative = common.relative
    original_runner_root = runner.ROOT
    original_live_paths = a02.live_paths
    try:
        common.relative = frozen_relative
        runner.ROOT = root
        a02.live_paths = lambda: paths
        preflight = runner.build_attempt02_preflight(paths, write=True)
        assert preflight["ready_for_live"] is True, preflight["state_errors"]
        verification = runner.verify_attempt02_preflight(paths)
        assert verification["ok"] is True, verification["errors"]
        summary = runner.run_offline_dryrun(
            workdir=workdir / "run",
            output_path=workdir / "offline-dryrun.json",
        )
    finally:
        common.relative = original_relative
        runner.ROOT = original_runner_root
        a02.live_paths = original_live_paths
    summary["frozen_preflight"] = preflight
    summary["frozen_preflight_verification"] = verification
    return summary


def _scenario_root(summary: dict, name: str) -> pathlib.Path:
    return pathlib.Path(summary["workdir"]) / name


def _live_old_journal_sha() -> str:
    return a02.sha256_file(a02.live_paths().old_journal)


def test_authorization_is_separate_and_closes_attempt_01() -> None:
    new = a02.read_json(a02.ATTEMPT02_AUTHORIZATION)
    validation = attempt.validate_authorization_record(new)
    assert validation["ok"], validation["blocker_codes"]
    inner = new["authorization"]
    assert inner["authorisation_id"] == attempt.ATTEMPT_ID
    assert inner["attempt"] == 2
    assert inner["closes_attempt"]["authorization_id"] == attempt.CLOSED_AUTHORIZATION_ID
    assert inner["closes_attempt"]["authorization_closed"] is True
    assert inner["closes_attempt"]["ordinals_2_3_non_reusable"] is True
    assert inner["cap_usd"] == 3.0
    assert inner["shared_phase_cap_usd"] == 3.0
    assert inner["additional_cap_usd"] == 0.0
    assert inner["does_not_add_phase_cap"] is True
    assert inner["audit_plan"]["session_ids"] == {
        "1": "phase520b-attempt02-live-1",
        "2": "phase520b-attempt02-live-2",
        "3": "phase520b-attempt02-live-3",
    }
    old = a02.read_json(a02.live_paths().old_authorization)
    refused = attempt.validate_authorization_record(old)
    assert refused["blocked"]
    assert "OLD_AUTHORIZATION_NOT_ACCEPTED" in refused["blocker_codes"]
    closed = attempt.validate_closed_attempt(
        old,
        old_journal_path=a02.live_paths().old_journal,
        old_authorization_path=a02.live_paths().old_authorization,
        new_authorization=new,
    )
    assert closed["ok"], closed["blocker_codes"]
    old_usage = attempt.mandate.read_journal(a02.live_paths().old_journal)
    assert old_usage["used_call_ordinals"] == [1]
    assert set(old_usage["used_call_ordinals"]).isdisjoint({2, 3})
    assert old_usage["failed_calls"] == [1]
    assert old_usage["spent_usd"] == 0.0
    assert a02.sha256_file(a02.live_paths().old_journal) == _live_old_journal_sha()


def test_frozen_pre_run_preflight_from_post_0028_state(offline_evidence: dict) -> None:
    generated = offline_evidence["frozen_preflight"]
    assert generated["ready_for_live"] is True
    assert generated["state_errors"] == []
    assert generated["state_checks"]["row9_is_original_attempt_01"] is True
    assert generated["state_checks"]["run_is_post_0028_technical_stop"] is True
    assert generated["state_checks"]["audit_trail_record_count"] is True
    assert generated["state_checks"]["phase_authorisation_rows"] is True
    assert generated["current_counts"]["rows"] == 9
    assert generated["current_counts"]["audit_trail_records"] == 28
    assert generated["current_counts"]["budget_attempts"] == 15
    assert generated["current_counts"]["phase_attempts"] == 1
    assert generated["current_counts"]["clarifications"] == {
        "total": 16,
        "open": 0,
        "statuses": {"answered": 16},
        "error": "",
    }
    assert generated["current_counts"]["attempt_authorizations"] == [
        attempt.CLOSED_AUTHORIZATION_ID,
        attempt.ATTEMPT_ID,
    ]
    assert generated["expected_new_audit_entries"] == list(
        attempt.EXPECTED_NEW_AUDIT_ENTRY_IDS
    )
    assert generated["budget"]["phase_spent_usd"] == 0.0
    assert generated["budget"]["additional_cap_usd"] == 0.0
    assert generated["attempt_01_preservation"]["original_row9_audit_report_sha256"] == (
        ORIGINAL_ROW9_AUDIT_SHA256
    )
    verification = offline_evidence["frozen_preflight_verification"]
    assert verification["ok"], verification["errors"]
    assert verification["checks"]["journal_file"] is True
    assert verification["checks"]["state_fingerprint"] is True
    assert verification["checks"]["base_state_checks"] is True


def test_archived_offline_dryrun_and_readiness_evidence() -> None:
    archived = a02.read_json(a02.ATTEMPT02_OFFLINE_DRYRUN)
    assert archived["ok"] is True
    assert archived["errors"] == []
    assert archived["paid_calls"] == 0
    assert archived["network_calls"] == 0
    assert archived["live_protected_unchanged"] is True
    assert (
        archived["live_protected_before_sha256"]
        == archived["live_protected_after_sha256"]
    )
    scenarios = archived["scenarios"]
    all_pass = scenarios["all_pass"]
    assert all_pass["status"] == "accepted"
    assert all_pass["final_success"] is True
    assert [audit["audit_entry_id"] for audit in all_pass["audits"]] == [
        "0030-audit-354afa7fe7b5483d",
        "0032-audit-354afa7fe7b5483d",
        "0034-audit-354afa7fe7b5483d",
    ]
    assert all_pass["audit_trail_entry_ids"] == list(
        attempt.EXPECTED_NEW_AUDIT_ENTRY_IDS
    )
    assert [item["attempt"] for item in all_pass["attempt_history"]] == [1, 2]
    assert all_pass["attempt_history"][0]["quality"]["quality_assessed"] is False
    assert all_pass["attempt_history"][1]["quality"]["quality_assessed"] is True
    assert all_pass["budget"]["attempt_02_attempts_count"] == 3
    assert all_pass["workspace_status"]["workspace_ready_for_approval"] is True
    technical = scenarios["technical_error_first_call"]
    assert technical["status"] == "rejected"
    assert technical["final_success"] is False
    assert technical["audit_trail_entry_ids"] == list(
        attempt.EXPECTED_NEW_AUDIT_ENTRY_IDS[:2]
    )
    negative = archived["negative_cases"]
    assert negative["ok"] is True
    assert negative["case_count"] == 10
    assert all(item["blocked"] for item in negative["cases"].values())
    readiness = a02.read_json(a02.ATTEMPT02_READINESS_JSON)
    assert readiness["verdict"] == "READY to launch Attempt 02"
    assert readiness["tests"]["attached_test_verbatim"] is True
    assert readiness["dry_run"]["artifact"] == common.relative(
        a02.ATTEMPT02_OFFLINE_DRYRUN
    )
    assert readiness["dry_run"]["all_three_calls_exercised"] is True
    assert readiness["dry_run"]["live_protected_unchanged"] is True
    assert readiness["dry_run"]["negative_cases"]["ok"] is True
    preservation = readiness["history_preservation"]
    assert preservation["attempt_01_original_audit_report_sha256"] == (
        ORIGINAL_ROW9_AUDIT_SHA256
    )
    assert preservation["attempt_01_quality_semantics"]["quality_statement"] == (
        "Audit not completed. Document quality not assessed."
    )
    assert preservation["both_outcomes_visible_in_report_and_workspace"] is True


def test_post_run_live_store_attempt_history_entries_and_budget() -> None:
    paths = a02.live_paths()
    row = attempt.read_revision_row(paths.runs_db)
    assert row["number"] == 9
    assert row["status"] == "rejected"
    assert row["audit_passed"] == 0
    report = row["audit_report"]
    assert report["attempt"] == 2
    assert report["attempt_authorization_id"] == attempt.ATTEMPT_ID
    history = report["attempt_history"]
    assert [item["attempt"] for item in history] == [1, 2]
    attempt1, attempt2 = history
    assert attempt1["authorization_id"] == attempt.CLOSED_AUTHORIZATION_ID
    assert attempt1["status"] == "rejected"
    assert attempt1["audit_passed"] is None
    assert a02.json_sha(attempt1["original_audit_report"]) == (
        ORIGINAL_ROW9_AUDIT_SHA256
    )
    assert attempt1["quality"]["audit_execution_status"] == "ERROR"
    assert attempt1["quality"]["quality_assessed"] is False
    assert attempt1["quality"]["quality_placeholder_excluded"] is True
    assert attempt1["quality"]["quality_statement"] == (
        "Audit not completed. Document quality not assessed."
    )
    assert attempt2["authorization_id"] == attempt.ATTEMPT_ID
    assert attempt2["status"] == "rejected"
    assert attempt2["audit_passed"] is False
    assert attempt2["audit_entry_ids"] == [
        "0030-audit-354afa7fe7b5483d",
        "0032-audit-354afa7fe7b5483d",
        "0034-audit-354afa7fe7b5483d",
    ]
    assert attempt2["quality"]["audit_execution_status"] == "PASS"
    assert attempt2["quality"]["document_quality_display"] == "FAIL"
    assert attempt2["quality"]["quality_assessed"] is True
    assert report["quality_placeholder_excluded_attempts"] == [1]

    records = trail.list_audit_records(paths.audit_root)
    assert len(records) == 34
    assert trail.verify_audit_store(paths.audit_root)["ok"] is True
    assert [record["audit_entry_id"] for record in records[26:]] == [
        f"{index:04d}-"
        + (
            "freeze-audit-354afa7fe7b5483d"
            if index % 2
            else "audit-354afa7fe7b5483d"
        )
        for index in range(27, 35)
    ]
    assert [record["audit_entry_id"] for record in records[28:]] == list(
        attempt.EXPECTED_NEW_AUDIT_ENTRY_IDS
    )
    old_ids = [record["audit_entry_id"] for record in records[:28]]
    assert old_ids[0] == "0001-audit-18f09d8a59c1638e"
    assert old_ids[26:28] == [
        "0027-freeze-audit-354afa7fe7b5483d",
        "0028-audit-354afa7fe7b5483d",
    ]

    file_history = attempt.read_attempt_history(paths.new_history)
    assert [item["attempt"] for item in file_history] == [1, 2]
    assert [item["authorization_id"] for item in file_history] == [
        attempt.CLOSED_AUTHORIZATION_ID,
        attempt.ATTEMPT_ID,
    ]
    assert [item["status"] for item in file_history] == ["rejected", "rejected"]
    assert file_history[1]["audit_entry_ids"] == [
        "0030-audit-354afa7fe7b5483d",
        "0032-audit-354afa7fe7b5483d",
        "0034-audit-354afa7fe7b5483d",
    ]

    ledger = a02.read_json(paths.budget_ledger)
    assert len(ledger["attempts"]) == 18
    assert len(ledger["phase_authorisations"]) == 3
    bases = attempt.ledger_bases(ledger)
    assert bases["phase_attempts"] == 4
    assert bases["attempt01_attempts"] == 1
    assert bases["attempt02_attempts"] == 3
    assert bases["attempt01_spent_usd"] == 0.0
    assert bases["attempt02_ledger_spent_usd"] == 0.089363
    assert round(
        bases["phase_base_spent_usd"] + bases["attempt02_ledger_spent_usd"], 6
    ) == 0.089363
    assert round(3.0 - 0.089363, 6) == 2.910637
    assert ledger["total_approved_spent_usd"] == 15.27633
    assert ledger["total_approved_remaining_usd"] == 8.72367
    assert [item["spent_usd"] for item in ledger["attempts"][15:]] == [
        0.067367,
        0.009913,
        0.012083,
    ]


def test_post_run_live_workspace_revision_9_rejected(tmp_path: pathlib.Path) -> None:
    paths = a02.live_paths()
    workspace = attempt.read_workspace_status(
        runs_db=paths.runs_db,
        clarifications_db=paths.clarifications_db,
        audit_root=paths.audit_root,
        review_db=tmp_path / "review_workflow.db",
        provisioning_db=tmp_path / "provisioning.db",
    )
    assert workspace["available"] is True
    assert workspace["revision_number"] == 9
    assert workspace["revision_status"] == "rejected"
    assert workspace["business_status"] == "Review required"
    assert workspace["approvable"] is False
    assert workspace["decision_required"] is True
    assert workspace["human_approval_status"] == "NOT_REQUESTED"
    assert workspace["publication_eligibility"] == "NOT_ELIGIBLE"
    assert workspace["workspace_ready_for_approval"] is False
    assert workspace["human_approval_requested"] is False
    assert workspace["read_only"] is True
    assert workspace["quality"]["audit_execution_status"] == "PASS"
    assert workspace["quality"]["document_quality_display"] == "FAIL"
    assert workspace["quality"]["quality_assessed"] is True
    assert workspace["quality"]["quality_statement"] == (
        "Audit completed; document quality FAIL."
    )
    assert workspace["quality"]["findings_confirm_quality"] is False
    summary = workspace["audit_summary"]
    assert summary["ok"] is True
    assert summary["primary"]["audit_entry_id"] == "0030-audit-354afa7fe7b5483d"
    assert [item["role"] for item in summary["diagnostics"]] == [
        "diagnostic",
        "diagnostic",
    ]
    assert [item["audit_entry_id"] for item in summary["diagnostics"]] == [
        "0032-audit-354afa7fe7b5483d",
        "0034-audit-354afa7fe7b5483d",
    ]
    assert [item["candidate_acceptance_status"] for item in summary["diagnostics"]] == [
        "REJECTED",
        "ACCEPTED",
    ]
    assert [item["attempt"] for item in workspace["attempt_history"]] == [1, 2]


def test_negative_case_matrix_blocks_every_case(offline_evidence: dict) -> None:
    matrix = offline_evidence["negative_cases"]
    assert matrix["ok"] is True
    assert matrix["case_count"] >= 10
    cases = matrix["cases"]
    for name, item in cases.items():
        assert item["blocked"] is True, name
        assert item["observed"] == "BLOCK", name
        assert item["blocker_codes"], name
    assert "OLD_AUTHORIZATION_NOT_ACCEPTED" in cases["old_authorization"]["blocker_codes"]
    assert "CALL_ORDINAL" in cases["repeated_ordinal"]["blocker_codes"]
    assert (
        "ATTEMPT_AUTHORIZATION_FROZEN_INPUT"
        in cases["request_sha_mismatch"]["blocker_codes"]
    )
    assert "CALL_ORDINAL" in cases[
        "reserved_call_uncertain_next_call_after_restart"
    ]["blocker_codes"]
    assert "BUDGET_EXCEEDED" in cases["budget_exceed"]["blocker_codes"]
    assert "PREVIOUS_CALL_FAILED" in cases["technical_error_first_call"]["blocker_codes"]
    assert "ATTEMPT_NUMBER_MISMATCH" in cases["attempt_membership_mismatch"][
        "blocker_codes"
    ]
    assert "ATTEMPT_AUTHORIZATION_CAP" in cases["extra_phase_cap_rejected"][
        "blocker_codes"
    ]


def test_attached_critic_test_is_verbatim() -> None:
    path = ROOT / "tests" / "test_pr455_critic_offline.py"
    assert a02.sha256_file(path) == a02.ATTEMPT02_ATTACHED_TEST_SHA256 == (
        "c370b3415e327636b33ef9c0836f4caa01497e71e9b4746b101cad7b2c1ae62f"
    )


def test_dryrun_uses_no_network_and_does_not_touch_live_state(
    offline_evidence: dict,
) -> None:
    assert offline_evidence["ok"] is True
    assert offline_evidence["paid_calls"] == 0
    assert offline_evidence["network_calls"] == 0
    assert offline_evidence["network_probe"]["observed_zero"] is True
    assert offline_evidence["network_probe"]["counts"] == {}
    assert offline_evidence["synthetic"] is True
    assert "SYNTHETIC" in offline_evidence["synthetic_label"]
    assert offline_evidence["live_protected_unchanged"] is True
    assert (
        offline_evidence["live_protected_before_sha256"]
        == offline_evidence["live_protected_after_sha256"]
    )


def test_all_pass_cycle_three_calls_and_audit_trail(offline_evidence: dict) -> None:
    result = offline_evidence["scenarios"]["all_pass"]
    scenario_root = _scenario_root(offline_evidence, "all_pass")
    assert result["final_success"] is True
    assert result["status"] == "accepted"
    assert result["synthetic_offline_dry_run"] is True
    assert "SYNTHETIC" in result["synthetic_label"]
    assert result["paid_calls"] == 0
    assert result["network_calls"] == 0
    assert result["external_writes"] == 0
    assert result["synthetic_provider"]["requests"] == 3
    assert [item["mode"] for item in [result["synthetic_provider"]]] == ["all_pass"]
    assert len(result["audits"]) == 3
    for audit in result["audits"]:
        assert audit["audit_execution_status"] == "PASS"
        assert audit["document_quality_status"] == "PASS"
        assert audit["candidate_acceptance_status"] == "ACCEPTED"
        assert audit["findings"] == []
        assert audit["attempt"] == 2
        assert audit["attempt_authorization_id"] == attempt.ATTEMPT_ID
        assert audit["call"]["success"] is True
        assert audit["call"]["model"] == "gpt-6.1-terra"
        assert audit["call"]["cost_usd"] > 0
    assert result["audit_trail_entry_ids"] == list(attempt.EXPECTED_NEW_AUDIT_ENTRY_IDS)
    assert result["audit_entry_ids"] == [
        "0030-audit-354afa7fe7b5483d",
        "0032-audit-354afa7fe7b5483d",
        "0034-audit-354afa7fe7b5483d",
    ]
    audit_root = scenario_root / "state" / "audit-trail"
    records = trail.list_audit_records(audit_root)
    verification = trail.verify_audit_store(audit_root)
    assert verification["ok"] is True
    assert len(records) == 34
    new_records = records[28:]
    assert [record["audit_entry_id"] for record in new_records] == list(
        attempt.EXPECTED_NEW_AUDIT_ENTRY_IDS
    )
    for record in new_records:
        identifiers = record["identifiers"]
        assert identifiers["phase520b_authorisation_id"] == attempt.ATTEMPT_ID
        assert identifiers["audit_group_id"] == attempt.FROZEN_AUDIT_GROUP_ID
        assert identifiers["attempt"] == 2
        assert identifiers["attempt_authorization_id"] == attempt.ATTEMPT_ID
    old_records = {record["audit_entry_id"]: record for record in records[:28]}
    assert old_records["0027-freeze-audit-354afa7fe7b5483d"]["identifiers"][
        "phase520b_authorisation_id"
    ] == attempt.CLOSED_AUTHORIZATION_ID
    assert old_records["0028-audit-354afa7fe7b5483d"]["identifiers"][
        "phase520b_authorisation_id"
    ] == attempt.CLOSED_AUTHORIZATION_ID
    usage = attempt.read_attempt_journal(
        scenario_root / "state" / "attempt02-call-journal.jsonl"
    )
    assert usage["used_call_ordinals"] == [1, 2, 3]
    assert usage["settled_ordinals"] == [1, 2, 3]
    assert usage["failed_calls"] == []
    assert usage["unsettled_ordinals"] == []
    assert usage["spent_usd"] == round(0.070628 * 3, 6)
    assert usage["authorization_ids"] == [attempt.ATTEMPT_ID]
    ledger = a02.read_json(scenario_root / "state" / "phase5.12b-budget.json")
    assert len(ledger["attempts"]) == 18
    assert len(ledger["phase_authorisations"]) == 3
    assert all(
        item.get("authorisation_id") != attempt.ATTEMPT_ID
        for item in ledger["phase_authorisations"]
    )
    assert [
        item for item in ledger["attempts"] if item.get("attempt_authorization_id") == attempt.ATTEMPT_ID
    ]
    budget = result["budget"]
    assert budget["attempt_01_spent_usd"] == 0.0
    assert budget["attempt_02_attempts_count"] == 3
    assert budget["phase_attempts_count"] == 4
    assert budget["phase_spent_usd"] <= 3.0
    assert budget["total_approved_spent_usd"] == round(
        attempt.PRIOR_TOTAL_SPENT_USD + budget["phase_spent_usd"], 6
    )
    assert a02.sha256_file(scenario_root / "state" / "attempt01-call-journal.jsonl") == (
        _live_old_journal_sha()
    )


def test_all_pass_history_and_workspace_status(offline_evidence: dict) -> None:
    result = offline_evidence["scenarios"]["all_pass"]
    scenario_root = _scenario_root(offline_evidence, "all_pass")
    history = result["attempt_history"]
    assert len(history) == 2
    attempt1, attempt2 = history
    assert attempt1["attempt"] == 1
    assert attempt1["authorization_id"] == attempt.CLOSED_AUTHORIZATION_ID
    assert attempt1["status"] == "rejected"
    assert attempt1["audit_passed"] is None
    assert attempt1["row_snapshot"]["audit_report"]["audit_execution_status"] == "ERROR"
    assert a02.json_sha(attempt1["row_snapshot"]["audit_report"]) == (
        ORIGINAL_ROW9_AUDIT_SHA256
    )
    assert attempt1["quality"]["quality_assessed"] is False
    assert attempt1["quality"]["audit_completed"] is False
    assert attempt1["quality"]["quality_placeholder_excluded"] is True
    assert attempt1["quality"]["quality_score_for_statistics"] is None
    assert attempt1["quality"]["findings_confirm_quality"] is False
    assert attempt1["quality"]["quality_statement"] == (
        "Audit not completed. Document quality not assessed."
    )
    assert attempt1["quality"]["quality_statement_ru"] == "Audit not completed. Document quality not assessed."
    assert attempt2["attempt"] == 2
    assert attempt2["authorization_id"] == attempt.ATTEMPT_ID
    assert attempt2["quality"]["quality_assessed"] is True
    assert attempt2["quality"]["outcome"] == "PASS"
    assert attempt2["quality"]["quality_score_for_statistics"] == 1.0
    assert attempt2["quality"]["findings_confirm_quality"] is True
    row = attempt.read_revision_row(scenario_root / "state" / "runs.db")
    assert row["status"] == "accepted"
    assert row["audit_passed"] == 1
    audit_report = row["audit_report"]
    assert audit_report["attempt"] == 2
    assert audit_report["attempt_authorization_id"] == attempt.ATTEMPT_ID
    assert audit_report["attempt_history"][0]["attempt"] == 1
    assert audit_report["attempt_history"][1]["attempt"] == 2
    assert audit_report["attempt_history"][0]["quality"]["quality_assessed"] is False
    assert audit_report["quality_placeholder_excluded_attempts"] == [1]
    assert audit_report["synthetic_offline_dry_run"] is True
    file_history = attempt.read_attempt_history(
        scenario_root / "out" / "phase5.20b-attempt02-attempt-history.jsonl"
    )
    assert [item["attempt"] for item in file_history] == [1, 2]
    assert [item["authorization_id"] for item in file_history] == [
        attempt.CLOSED_AUTHORIZATION_ID,
        attempt.ATTEMPT_ID,
    ]
    workspace = result["workspace_status"]
    assert workspace["business_status"] == "Ready for approval"
    assert workspace["approvable"] is True
    assert workspace["decision_required"] is True
    assert workspace["human_approval_status"] == "NOT_REQUESTED"
    assert workspace["publication_eligibility"] == "NOT_ELIGIBLE"
    assert workspace["workspace_ready_for_approval"] is True
    assert workspace["human_approval_requested"] is False
    assert workspace["read_only"] is True
    assert workspace["audit_summary"]["ok"] is True
    assert workspace["audit_summary"]["primary"]["audit_entry_id"] == (
        "0030-audit-354afa7fe7b5483d"
    )
    assert [item["role"] for item in workspace["audit_summary"]["diagnostics"]] == [
        "diagnostic",
        "diagnostic",
    ]
    assert workspace["audit_summary"]["diagnostics"][0]["audit_execution_status"] == "PASS"
    assert workspace["audit_summary"]["diagnostics"][0]["document_quality_status"] == "PASS"
    assert workspace["audit_summary"]["diagnostics"][0]["candidate_acceptance_status"] == "ACCEPTED"
    assert len(workspace["attempt_history"]) == 2
    assert workspace["quality"]["quality_assessed"] is True


def test_technical_error_stops_after_first_call_and_preserves_history(
    offline_evidence: dict,
) -> None:
    result = offline_evidence["scenarios"]["technical_error_first_call"]
    scenario_root = _scenario_root(offline_evidence, "technical_error_first_call")
    assert result["final_success"] is False
    assert result["status"] == "rejected"
    assert result["paid_calls"] == 0
    assert result["network_calls"] == 0
    assert result["synthetic_provider"]["requests"] == 1
    assert len(result["audits"]) == 1
    assert result["audits"][0]["audit_execution_status"] == "ERROR"
    assert result["audits"][0]["audit_role"] == "primary"
    assert result["audit_trail_entry_ids"] == list(
        attempt.EXPECTED_NEW_AUDIT_ENTRY_IDS[:2]
    )
    assert "0031-freeze-audit-354afa7fe7b5483d" not in result["audit_trail_entry_ids"]
    audit_root = scenario_root / "state" / "audit-trail"
    records = trail.list_audit_records(audit_root)
    assert len(records) == 30
    assert trail.verify_audit_store(audit_root)["ok"] is True
    assert records[-2]["audit_entry_id"] == "0029-freeze-audit-354afa7fe7b5483d"
    assert records[-1]["audit_entry_id"] == "0030-audit-354afa7fe7b5483d"
    usage = attempt.read_attempt_journal(
        scenario_root / "state" / "attempt02-call-journal.jsonl"
    )
    assert usage["used_call_ordinals"] == [1]
    assert usage["settled_ordinals"] == [1]
    assert usage["failed_calls"] == [1]
    assert usage["unsettled_ordinals"] == []
    assert usage["spent_usd"] == 0.0
    ledger = a02.read_json(scenario_root / "state" / "phase5.12b-budget.json")
    assert len(ledger["attempts"]) == 16
    assert result["budget"]["attempt_02_attempts_count"] == 1
    assert result["budget"]["phase_spent_usd"] == 0.0
    row = attempt.read_revision_row(scenario_root / "state" / "runs.db")
    assert row["status"] == "rejected"
    assert row["audit_passed"] is None
    assert row["audit_report"]["attempt_authorization_id"] == attempt.ATTEMPT_ID
    history = result["attempt_history"]
    assert [item["attempt"] for item in history] == [1, 2]
    assert history[0]["row_snapshot"]["status"] == "rejected"
    assert history[0]["quality"]["quality_statement"] == (
        "Audit not completed. Document quality not assessed."
    )
    assert history[1]["quality"]["quality_assessed"] is False
    assert history[1]["quality"]["quality_placeholder_excluded"] is True
    assert history[1]["quality"]["findings_confirm_quality"] is False
    assert result["workspace_status"]["business_status"] == "Review required"
    assert result["workspace_status"]["approvable"] is False
    assert result["workspace_status"]["human_approval_status"] == "NOT_REQUESTED"
    assert result["workspace_status"]["quality"]["quality_assessed"] is False
    assert result["workspace_status"]["quality"]["quality_statement"] == (
        "Audit not completed. Document quality not assessed."
    )
    assert result["workspace_status"]["quality"]["findings_confirm_quality"] is False
    assert len(result["workspace_status"]["attempt_history"]) == 2


def test_attempt01_workspace_semantics_on_isolated_copy(
    frozen_pre_run: dict, tmp_path: pathlib.Path
) -> None:
    isolated = a02.isolated_paths(frozen_pre_run["paths"], tmp_path / "baseline")
    workspace = attempt.read_workspace_status(
        runs_db=isolated.runs_db,
        clarifications_db=isolated.clarifications_db,
        audit_root=isolated.audit_root,
        review_db=isolated.review_db,
        provisioning_db=isolated.provisioning_db,
    )
    assert workspace["business_status"] == "Review required"
    assert workspace["approvable"] is False
    assert workspace["human_approval_status"] == "NOT_REQUESTED"
    assert workspace["publication_eligibility"] == "NOT_ELIGIBLE"
    quality = workspace["quality"]
    assert quality["audit_execution_status"] == "ERROR"
    assert quality["audit_completed"] is False
    assert quality["critic_response_present"] is False
    assert quality["quality_assessed"] is False
    assert quality["quality_placeholder_excluded"] is True
    assert quality["quality_score_raw"] == 0.0
    assert quality["quality_score_display"] is None
    assert quality["quality_score_for_statistics"] is None
    assert quality["quality_comparison_eligible"] is False
    assert quality["correction_statistics_eligible"] is False
    assert quality["findings_confirm_quality"] is False
    assert quality["quality_statement"] == (
        "Audit not completed. Document quality not assessed."
    )
    assert quality["quality_statement_ru"] == "Audit not completed. Document quality not assessed."
    assert workspace["attempt_history"] == []


def test_journal_ambiguity_is_rejected(tmp_path: pathlib.Path) -> None:
    header = json.loads(
        a02.ATTEMPT02_JOURNAL.read_text(encoding="utf-8").splitlines()[0]
    )
    duplicate = tmp_path / "duplicate-header.jsonl"
    duplicate.write_text(
        json.dumps(header) + "\n" + json.dumps(header) + "\n", encoding="utf-8"
    )
    with pytest.raises(attempt.AttemptJournalError):
        attempt.read_attempt_journal(duplicate)
    old_event = tmp_path / "old-authorization-event.jsonl"
    old_event.write_text(
        json.dumps(header)
        + "\n"
        + json.dumps(
            {
                "event": "reserve",
                "phase": attempt.PHASE,
                "attempt": 1,
                "authorization_id": attempt.CLOSED_AUTHORIZATION_ID,
                "call_ordinal": 1,
                "role": "primary",
                "reserved_usd": 0.28657,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    with pytest.raises(attempt.AttemptJournalError):
        attempt.read_attempt_journal(old_event)


def test_technical_error_on_first_call_prevents_second_and_third(
    offline_evidence: dict,
) -> None:
    result = offline_evidence["scenarios"]["technical_error_first_call"]
    assert result["synthetic_provider"]["requests"] == 1
    assert result["audit_trail_entry_ids"] == [
        "0029-freeze-audit-354afa7fe7b5483d",
        "0030-audit-354afa7fe7b5483d",
    ]
    assert result["audit_entry_ids"] == ["0030-audit-354afa7fe7b5483d"]
    assert "0031-freeze-audit-354afa7fe7b5483d" not in result[
        "audit_trail_entry_ids"
    ]
    assert "0034-audit-354afa7fe7b5483d" not in result["audit_trail_entry_ids"]


def test_attempt02_row_cannot_be_overwritten_twice(offline_evidence: dict) -> None:
    scenario_root = _scenario_root(offline_evidence, "all_pass")
    with pytest.raises(attempt.AttemptHistoryError):
        attempt.save_attempt_outcome(
            runs_db=scenario_root / "state" / "runs.db",
            run_id=sb.LIVE_RUN_ID,
            revision_number=9,
            audit_report={},
            status="rejected",
            reason="should not overwrite",
            audit_passed=None,
            run_status="failed",
            stage="critic",
            cost_usd=0.0,
            halt_reason="should not overwrite",
            history_path=scenario_root / "out" / "second-history.jsonl",
            attempt01_record={
                "attempt": 1,
                "authorization_id": attempt.CLOSED_AUTHORIZATION_ID,
            },
            attempt02_inline={},
            attempt02_audit_entry_ids=[],
        )
