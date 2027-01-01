"""Offline boundary tests for SOWSprint.ai PR #455 (a62654d).

Copy to tests/ and run python -m pytest -q tests/test_pr455_critic_offline.py
in an isolated checkout with the frozen Rev9 JSON/config/evidence.
No live launch, authorisation, journal writes, remote API or real verdict.
The SDK is replaced before client construction. The sentinel stops execution
at the SDK boundary. These tests cover _call_critic, not the full orchestrator.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import phase520b_common as common  # noqa: E402
import phase520b_run as runner  # noqa: E402

from sowsprint.config import Settings  # noqa: E402
from sowsprint.llm import openai_client  # noqa: E402
from sowsprint.review.scenario_b_dryrun_probe import RuntimeNetworkProbe  # noqa: E402

DOCUMENT = "6896fba83059bc202a3c32791977a00b76dab9ec65ecd3cc68d77783eae3c7dc"
SNAPSHOT = "d61262794521a6cd3c266f4dbe693add299ec5638f2aec21c22f8f9d0bfb5e85"
REQUEST = "1d455c9ea375cb29e8760bcbe48ae8a16cfe51466f2d4252e7bec949cbd7870e"


class ReachedFakeSDKError(BaseException):
    """Stop before generating any response, including synthetic verdicts."""


@pytest.fixture(scope="module")
def inputs_for_critic():
    with RuntimeNetworkProbe() as guard:
        inputs = common.a1.build_inputs(config_path=common.CONFIG_PATH)
        doc = common.upgrade.load_candidate_artifact(common.CANDIDATE_JSON)["document"]
        evidence = common.EVIDENCE_PATH.read_text(encoding="utf-8")
        assert common.sb.canonical_digest(doc) == DOCUMENT
        assert common.a1.snapshot_for_current(inputs, doc, evidence)["digest"] == SNAPSHOT
        _, result, _ = common.sbl.build_evidence(inputs)
        data = {
            "deep_inputs": common.a1.deep_sorted(inputs),
            "deep_candidate": common.a1.deep_sorted(doc),
            "evidence_block": evidence,
            "evidence_result": result,
        }
    assert guard.observed_zero()
    return data


@pytest.mark.parametrize("ordinal", [1, 2, 3])
@pytest.mark.parametrize("mismatch", [False, True], ids=["matches", "wrong-hash"])
def test_critic_at_sdk_boundary(inputs_for_critic, ordinal, mismatch, monkeypatch, tmp_path):
    seen = []
    clients = []

    def intercept(**data):
        seen.append(data)
        raise ReachedFakeSDKError

    def offline_client(**kwargs):
        clients.append(kwargs["max_retries"])
        return SimpleNamespace(
            timeout=httpx.Timeout(1.0),
            chat=SimpleNamespace(completions=SimpleNamespace(create=intercept)),
        )

    monkeypatch.setattr(openai_client, "OpenAI", offline_client)
    monkeypatch.setattr(common, "RUNS_DB", tmp_path / "offline.db")
    monkeypatch.setattr(runner, "tempfile", SimpleNamespace(gettempdir=lambda: str(tmp_path)))
    monkeypatch.setattr(runner, "_save_call_capture", lambda *args, **kwargs: None)
    base = Settings(_env_file=None, openai_api_key="offline-test-only", dry_run_integrations=True)
    monkeypatch.setattr(common, "get_settings", lambda: base)
    preflight = {"critic_prompt": {"request_sha256": "0" * 64 if mismatch else REQUEST}}
    expected = (
        pytest.raises(RuntimeError, match="does not match the frozen request SHA")
        if mismatch
        else pytest.raises(ReachedFakeSDKError)
    )
    try:
        with RuntimeNetworkProbe() as guard, expected:
            runner._call_critic(
                copy.deepcopy(inputs_for_critic),
                preflight,
                {"summary": {}},
                audit_ordinal=ordinal,
                audit_role=common.AUDIT_ROLES[ordinal],
                session_budget_usd=3.0,
            )
    finally:
        runner.tracker.drop_ledger(common.CRITIC_SESSION_IDS[ordinal])
    assert guard.observed_zero()
    assert all(retries == 0 for retries in clients)
    if mismatch:
        assert not seen
        return
    assert clients == [0]
    assert len(seen) == 1
    payload = seen[0]
    assert payload["model"] == "gpt-6.1-terra"
    assert payload["max_completion_tokens"] == 12000
    request = {
        "schema": "CritiqueReport",
        "node": "critic",
        "model_requested": None,
        "max_tokens_requested": payload["max_completion_tokens"],
        "messages": payload["messages"],
    }
    assert common.canonical(request) == REQUEST
