"""Phase 5.20A1 canonical Critic request reproducibility and pre-call verification."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from sowsprint.review import scenario_b_revision9 as r9
from sowsprint.review import scenario_b_revision9_a1 as a1

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
CANDIDATE = DOCS / "phase5.20a1-revision-9-candidate.json"
REQUEST = DOCS / "phase5.20a1-critic-request.json"
CONFIG = DOCS / "scenario-b" / "controlled-live-config-v1.9.0-pending.json"
EVIDENCE = DOCS / "phase5.20a1-evidence.txt"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _reverse_dict_keys(value):
    if isinstance(value, dict):
        return {key: _reverse_dict_keys(value[key]) for key in reversed(list(value))}
    if isinstance(value, list):
        return [_reverse_dict_keys(item) for item in value]
    return value


def test_request_hash_is_frozen_and_reproducible_from_candidate() -> None:
    artifact = _read(REQUEST)
    request = artifact["request"]
    assert artifact["critic_request_sha256"] == a1.canonical_sha(request)
    inputs = a1.build_inputs(config_path=CONFIG)
    _prepared, rebuilt = a1.build_critic_request(
        inputs, _read(CANDIDATE)["document"], EVIDENCE.read_text(encoding="utf-8")
    )
    assert rebuilt == request
    assert a1.canonical_sha(rebuilt) == artifact["critic_request_sha256"]
    assert a1.verify_prepared_request(rebuilt, artifact["critic_request_sha256"])["ok"]


def test_request_hash_is_independent_of_document_and_input_key_order() -> None:
    candidate = _read(CANDIDATE)
    inputs = a1.build_inputs(config_path=CONFIG)
    evidence = EVIDENCE.read_text(encoding="utf-8")
    _prepared, normal = a1.build_critic_request(inputs, candidate["document"], evidence)
    shuffled_document = _reverse_dict_keys(copy.deepcopy(candidate["document"]))
    shuffled_inputs = _reverse_dict_keys(copy.deepcopy(inputs))
    _prepared2, shuffled = a1.build_critic_request(
        shuffled_inputs, shuffled_document, evidence
    )
    assert a1.canonical_sha(shuffled) == a1.canonical_sha(normal)
    assert shuffled == normal


def test_precall_verifier_checks_hash_and_model_provider_limits_separately() -> None:
    artifact = _read(REQUEST)
    config = _read(CONFIG)
    request = artifact["request"]
    frozen = artifact["critic_request_sha256"]
    ok = a1.verify_pre_call(request, frozen, config=config)
    assert ok["ok"] is True
    assert ok["provider"] == "openai"
    assert ok["model"] == "gpt-6.1-terra"
    assert ok["max_tokens"] == 12000
    wrong_hash = a1.verify_pre_call(request, "0" * 64, config=config)
    assert wrong_hash["ok"] is False
    wrong_model_config = copy.deepcopy(config)
    wrong_model_config["models"]["critic"]["model"] = "some-other-model"
    assert a1.verify_pre_call(request, frozen, config=wrong_model_config)["ok"] is False
    wrong_provider_config = copy.deepcopy(config)
    wrong_provider_config["models"]["critic"]["provider"] = "other"
    assert a1.verify_pre_call(request, frozen, config=wrong_provider_config)["ok"] is False
    wrong_request = copy.deepcopy(request)
    wrong_request["max_tokens_requested"] = 1
    assert a1.verify_pre_call(wrong_request, frozen, config=config)["ok"] is False


def test_request_has_current_decisions_no_stale_wording_and_no_session_ids() -> None:
    artifact = _read(REQUEST)
    request = artifact["request"]
    text = "\n".join(message["content"] for message in request["messages"])
    assert r9.OD3_TEXT in text
    assert "The six payment triggers P1 to P6 govern ordinary scheduled payments." in text
    assert "Clauses 15.3 to 15.6" in text
    assert "B10 to B12 were first applied in Revision 5" in text
    for phrase in (
        "B10 to B12 were first applied in Revision 4",
        "by written notice after a 30-day cure period",
        *r9.STALE_COMMERCIAL_FORMULATIONS,
    ):
        assert phrase not in text
    assert artifact["stale_commercial_formulations"] == []
    assert artifact["checks"]["ok"] is True
    for session_id in ("phase520b-live-1", "phase520b-live-2", "phase520b-live-3"):
        assert session_id not in text
    check = a1.check_request(_read(CANDIDATE)["document"], request)
    assert check["ok"] is True
