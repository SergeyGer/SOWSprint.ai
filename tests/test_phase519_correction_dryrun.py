"""Phase 5.19 addendum: runtime evidence for zero SOWB-9 external calls."""

from __future__ import annotations

import json
import socket
import subprocess
from pathlib import Path

import pytest

from sowsprint.review import scenario_b_dryrun_probe as probe

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
EVIDENCE = DOCS / "phase5.19-correction-sowb9-dryrun-evidence.json"
RAW_LOG = DOCS / "phase5.19-correction-sowb9-dryrun.log"


def _read() -> dict:
    return json.loads(EVIDENCE.read_text(encoding="utf-8"))


def test_saved_dryrun_evidence_distinguishes_text_claim_from_runtime_observation() -> None:
    evidence = _read()
    assert evidence["phase"] == "5.19-correction"
    text = evidence["text_claim"]
    runtime = evidence["runtime_observation"]
    assert text["kind"] == "declared_by_fixture_text"
    assert text["values"]["external_calls_executed"] == 0
    assert text["values"]["external_read_calls_executed"] == 0
    assert text["values"]["external_writes_executed"] == 0
    assert text["values"]["dry_run"] is True
    assert text["values"]["live_execution_allowed"] is False
    assert text["values"]["credentials_used"] is False
    assert runtime["kind"] == "observed_at_runtime"
    assert runtime["observed_zero"] is True
    assert runtime["observed_external_calls"] == 0
    assert runtime["observed_external_writes"] == 0
    assert runtime["events"] == []
    assert all(value == 0 for value in runtime["counts"].values())
    assert evidence["checks"]["plan_valid"] is True
    assert evidence["checks"]["preview_count_matches_plan_calls"] is True
    assert evidence["checks"]["adapter_executed_matches_plan_calls"] is True
    assert evidence["checks"]["adapter_all_ok"] is True
    assert evidence["checks"]["adapter_all_dry_run"] is True
    assert evidence["checks"]["declared_zero"] is True
    assert evidence["checks"]["runtime_observed_zero"] is True
    assert evidence["passed"] is True
    assert evidence["paid_calls"] == 0
    assert evidence["external_writes"] == 0
    adapter = runtime["adapter_dry_run"]
    assert adapter["executed"] == 19
    assert adapter["succeeded"] == 19
    assert adapter["failed"] == 0
    assert adapter["all_dry_run"] is True
    assert adapter["report_dry_run"] is True
    assert adapter["report_target"] == "jira+notion"
    assert runtime["preview_count"] == 19
    assert evidence["plan_binding"]["plan_calls"] == 19
    assert evidence["plan_binding"]["tools"] == {
        "create_jira_issue": 17,
        "create_jira_project_workspace": 1,
        "create_notion_page": 1,
    }
    assert "subprocess (audit hook)" in runtime["guard"]["instrumented"]
    assert "httpx" in runtime["guard"]["instrumented"]
    assert "requests" in runtime["guard"]["instrumented"]
    assert "playwright (import observation; browser launch is a subprocess)" in runtime[
        "guard"
    ]["instrumented"]
    # The raw run log is gitignored; the tracked JSON evidence is authoritative in CI.
    if RAW_LOG.is_file():
        log_text = RAW_LOG.read_text(encoding="utf-8")
        assert "runtime_observed_zero: True" in log_text
        assert "observed_external_calls: 0" in log_text
        assert "observed_external_writes: 0" in log_text


def test_fresh_dryrun_executes_the_real_paths_and_observes_zero() -> None:
    result = probe.run_sowb9_dry_run()
    assert result["passed"] is True
    assert result["runtime_observation"]["observed_zero"] is True
    assert result["runtime_observation"]["observed_external_calls"] == 0
    assert result["runtime_observation"]["observed_external_writes"] == 0
    assert result["runtime_observation"]["events"] == []
    adapter = result["runtime_observation"]["adapter_dry_run"]
    assert adapter["executed"] == 19
    assert adapter["all_dry_run"] is True
    assert adapter["report_target"] == "jira+notion"
    assert result["checks"]["runtime_observed_zero"] is True


def test_runtime_guard_actually_blocks_network_and_subprocess_attempts() -> None:
    with probe.RuntimeNetworkProbe() as guarded:
        with pytest.raises(probe.ExternalCallBlocked) as blocked:
            socket.create_connection(("127.0.0.1", 9), timeout=0.1)
        assert blocked.value.kind == "socket_create_connection"
    assert guarded.counts["socket_create_connection"] == 1
    assert guarded.observed_zero() is False

    with probe.RuntimeNetworkProbe() as guarded, pytest.raises(probe.ExternalCallBlocked):
        subprocess.run(["/bin/true"], check=False)
    assert guarded.counts["subprocess"] == 1
    assert guarded.observed_zero() is False
