"""Issue #456 — R-454-A/B/C follow-up hardening tests.

All keys, sessions, stores and key files are synthetic temporary values.  No real Workspace,
Scenario B live store, fixture, external system, credential or paid model is touched.  No secret
material is printed by the code under test or asserted into output.
"""

from __future__ import annotations

import base64
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from sowsprint.config import Settings, reset_settings_cache
from sowsprint.provisioning import ProvisioningLedger
from sowsprint.tools.executor import (
    TOOL_EXECUTOR_MODE_MISMATCH,
    ToolExecutor,
    ToolExecutorConfigurationError,
    registry_has_live_adapters,
)
from sowsprint.tools.planner import PlannedToolCall, ToolCallPlan
from sowsprint.tools.registry import ToolRegistry, ToolSpec, build_default_registry
from sowsprint.tools.types import ToolExecutionResult
from sowsprint.workspace.auth_keys import (
    PROOF_KEY_FILE_ENV,
    PROOF_PREVIOUS_SECRETS_ENV,
    PROOF_SECRET_ENV,
    AuthKeyConfigurationError,
    keyring_status,
    load_keyring,
    read_key_file,
)
from sowsprint.workspace.auth_session import (
    SESSION_DB_ENV,
    SESSION_TTL_ENV,
    WorkspaceSessionConfigurationError,
    WorkspaceSessionStore,
)
from sowsprint.workspace.session_proof import (
    decode_session_proof,
    sign_session_proof,
    verify_session_proof,
)

ROOT = Path(__file__).resolve().parents[1]
ADMIN_SCRIPT = ROOT / "scripts" / "workspace_auth_admin.py"
REHEARSAL_SCRIPT = ROOT / "scripts" / "provisioning_resume_rehearsal.py"

_ENV_KEYS = (
    "SOWSPRINT_ENVIRONMENT",
    SESSION_DB_ENV,
    SESSION_TTL_ENV,
    PROOF_KEY_FILE_ENV,
    PROOF_PREVIOUS_SECRETS_ENV,
    PROOF_SECRET_ENV,
    "SOWSPRINT_ENABLE_LEGACY_RAW_PROVISIONING_CONFIRMATION",
    "SOWSPRINT_PROVISIONING_DB",
    "SOWSPRINT_RUN_STORE_DB",
    "SOWSPRINT_REVIEW_WORKFLOW_DB",
    "SOWSPRINT_WORKSPACE_STORE_ROOT",
    "SOWSPRINT_WORKSPACE_RUNS_DB",
    "SOWSPRINT_WORKSPACE_CLARIFICATIONS_DB",
    "SOWSPRINT_WORKSPACE_REVIEW_DB",
    "SOWSPRINT_WORKSPACE_PROVISIONING_DB",
    "SOWSPRINT_WORKSPACE_CHECKPOINT_URL",
    "SOWSPRINT_WORKSPACE_AUDIT_TRAIL",
)


@pytest.fixture(autouse=True)
def _clean_issue456_environment(monkeypatch: pytest.MonkeyPatch):
    for name in _ENV_KEYS:
        monkeypatch.delenv(name, raising=False)
    reset_settings_cache()
    yield
    for name in _ENV_KEYS:
        monkeypatch.delenv(name, raising=False)
    reset_settings_cache()


def _production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SOWSPRINT_ENVIRONMENT", "production")
    reset_settings_cache()


def _load_script(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _sign(**overrides: object) -> str:
    arguments = {
        "action": "approve",
        "run_id": "run-1",
        "snapshot_digest": "digest-1",
        "actor_id": "approver",
        "actor_role": "approver",
        "session_id": "session-1",
        "issued_at": 1.0,
        "expires_at": 2.0,
    }
    arguments.update(overrides)
    return sign_session_proof(**arguments)  # type: ignore[arg-type]


def _verify(proof: str, **overrides: object) -> bool:
    arguments = {
        "action": "approve",
        "run_id": "run-1",
        "snapshot_digest": "digest-1",
        "actor_id": "approver",
        "actor_role": "approver",
        "session_id": "session-1",
        "now": 1.5,
    }
    arguments.update(overrides)
    return verify_session_proof(proof, **arguments)  # type: ignore[arg-type]


def _write_keyring(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload), encoding="utf-8")
    path.chmod(0o600)


def _keyring_payload(*, previous: object = (), include_previous: bool = True) -> dict[str, object]:
    payload: dict[str, object] = {"version": 1, "active": _b64(b"a" * 32)}
    if include_previous:
        payload["previous"] = previous
    return payload


# --------------------------------------------------------------------------------------
# R-454-A: invalid UTF-8 env secret / malformed key-file bytes fail closed cleanly
# --------------------------------------------------------------------------------------


def test_invalid_utf8_env_secret_fails_closed_on_sign_verify_store_and_status(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    healthy = "issue456-healthy-secret"
    sentinel = "issue456-env-secret-\udcff"
    monkeypatch.setenv(PROOF_SECRET_ENV, healthy)
    good_proof = _sign()
    assert _verify(good_proof) is True

    monkeypatch.setenv(PROOF_SECRET_ENV, sentinel)

    status = keyring_status()
    assert status["configured"] is False
    assert status["valid"] is False
    assert "UTF-8" in str(status["error"])

    with pytest.raises(AuthKeyConfigurationError) as load_error:
        load_keyring()
    with pytest.raises(AuthKeyConfigurationError) as sign_error:
        _sign()

    # The error text is structured and must not contain the secret or the raw surrogate.
    for text in (str(load_error.value), str(sign_error.value), str(status["error"])):
        assert "issue456-env-secret" not in text
        assert sentinel not in text
        assert "\udcff" not in text
    assert decode_session_proof(good_proof) is None
    assert _verify(good_proof) is False

    _production(monkeypatch)
    session_path = tmp_path / "sessions.db"
    with pytest.raises(WorkspaceSessionConfigurationError) as store_error:
        WorkspaceSessionStore(path=session_path)
    assert "UTF-8" in str(store_error.value)
    assert "issue456-env-secret" not in str(store_error.value)
    assert not session_path.exists()

    production_status = keyring_status()
    assert production_status["configured"] is False
    assert production_status["valid"] is False
    assert "UTF-8" in str(production_status["error"])


def test_invalid_utf8_previous_env_secret_does_not_fall_back_to_active_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(PROOF_SECRET_ENV, "issue456-active-secret")
    monkeypatch.setenv(PROOF_PREVIOUS_SECRETS_ENV, "issue456-previous-\udcff")

    status = keyring_status()
    assert status["configured"] is False and status["valid"] is False
    assert "UTF-8" in str(status["error"])
    assert "issue456-active-secret" not in str(status["error"])
    assert "issue456-previous" not in str(status["error"])
    with pytest.raises(AuthKeyConfigurationError):
        load_keyring()
    with pytest.raises(AuthKeyConfigurationError):
        _sign()
    assert decode_session_proof("sp1.e30.AAAA") is None
    assert _verify("sp1.e30.AAAA") is False


@pytest.mark.parametrize(
    "raw",
    [
        b"\xff\xfe",
        b'{"version": 1, "active": "\xff"}',
    ],
    ids=["raw-invalid-utf8", "invalid-utf8-inside-json"],
)
def test_malformed_key_file_bytes_fail_closed_with_structured_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, raw: bytes
) -> None:
    key_path = tmp_path / "keyring.json"
    key_path.write_bytes(raw)
    key_path.chmod(0o600)
    monkeypatch.setenv(PROOF_KEY_FILE_ENV, str(key_path))

    with pytest.raises(AuthKeyConfigurationError) as read_error:
        read_key_file(key_path)
    with pytest.raises(AuthKeyConfigurationError):
        load_keyring()
    status = keyring_status()
    assert status["configured"] is False and status["valid"] is False
    assert "UTF-8" in str(read_error.value)
    assert "UTF-8" in str(status["error"])
    with pytest.raises(AuthKeyConfigurationError):
        _sign()
    assert decode_session_proof("sp1.e30.AAAA") is None
    assert _verify("sp1.e30.AAAA") is False

    _production(monkeypatch)
    with pytest.raises(WorkspaceSessionConfigurationError):
        WorkspaceSessionStore(path=tmp_path / "sessions.db")


@pytest.mark.parametrize("production", [False, True], ids=["development", "production"])
def test_admin_status_handles_invalid_utf8_env_secret_without_leaking_it(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    production: bool,
) -> None:
    admin = _load_script("issue456_workspace_auth_admin", ADMIN_SCRIPT)
    monkeypatch.setenv(PROOF_SECRET_ENV, "issue456-admin-secret-\udcff")
    if production:
        _production(monkeypatch)

    assert admin.main(["status", "--json"]) == 0
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["proof_key"]["configured"] is False
    assert payload["proof_key"]["valid"] is False
    assert "UTF-8" in payload["proof_key"]["error"]
    assert "issue456-admin-secret" not in captured.out
    assert "\udcff" not in captured.out
    assert "Traceback" not in captured.err


def test_admin_status_and_rotation_reject_malformed_key_file_bytes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    admin = _load_script("issue456_workspace_auth_admin", ADMIN_SCRIPT)
    key_path = tmp_path / "keyring.json"
    key_path.write_bytes(b"\xff\xfe")
    key_path.chmod(0o600)

    assert admin.main(["status", "--key-file", str(key_path), "--json"]) == 0
    captured = capsys.readouterr()
    status = json.loads(captured.out)
    assert status["proof_key"]["configured"] is False
    assert status["proof_key"]["valid"] is False
    assert "UTF-8" in status["proof_key"]["error"]
    assert "Traceback" not in captured.err

    assert admin.main(["rotate-key", "--key-file", str(key_path)]) == 2
    captured = capsys.readouterr()
    assert "error:" in captured.err
    assert "UTF-8" in captured.err
    assert "Traceback" not in captured.err


# --------------------------------------------------------------------------------------
# R-454-C: strict previous-key type validation
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "previous",
    ["", 0, False, None, {}, 1.5, "not-a-list"],
    ids=["empty-string", "zero", "false", "null", "object", "float", "text"],
)
def test_wrong_type_previous_key_is_rejected_not_treated_as_empty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, previous: object
) -> None:
    key_path = tmp_path / "keyring.json"
    _write_keyring(key_path, _keyring_payload(previous=previous))
    monkeypatch.setenv(PROOF_KEY_FILE_ENV, str(key_path))

    with pytest.raises(AuthKeyConfigurationError, match="malformed previous keys"):
        read_key_file(key_path)
    status = keyring_status()
    assert status["configured"] is False and status["valid"] is False
    assert "malformed previous keys" in str(status["error"])
    assert _b64(b"a" * 32) not in str(status["error"])
    with pytest.raises(AuthKeyConfigurationError):
        _sign()
    assert decode_session_proof("sp1.e30.AAAA") is None
    assert _verify("sp1.e30.AAAA") is False


@pytest.mark.parametrize(
    ("include_previous", "previous", "expected"),
    [
        (False, (), ()),
        (True, [], ()),
        (True, [_b64(b"b" * 32)], (b"b" * 32,)),
    ],
    ids=["absent", "empty-list", "valid-list"],
)
def test_absent_empty_and_valid_previous_lists_are_accepted(
    tmp_path: Path, include_previous: bool, previous: object, expected: tuple[bytes, ...]
) -> None:
    key_path = tmp_path / "keyring.json"
    _write_keyring(
        key_path,
        _keyring_payload(previous=previous, include_previous=include_previous),
    )
    ring = read_key_file(key_path)
    assert ring.active == b"a" * 32
    assert ring.previous == expected


# --------------------------------------------------------------------------------------
# R-454-B: live/unproven registry detection is conservative and fails closed
# --------------------------------------------------------------------------------------


class _FakeConnector:
    def __init__(self, *, dry_run: bool) -> None:
        self.dry_run = dry_run
        self.calls: list[dict] = []

    def handler(self, arguments: dict) -> ToolExecutionResult:
        self.calls.append(dict(arguments))
        return ToolExecutionResult(
            tool="probe_tool",
            ok=True,
            dry_run=bool(self.dry_run),
            request=dict(arguments),
        )


def _probe_plan() -> ToolCallPlan:
    return ToolCallPlan(
        summary="issue456 probe",
        calls=[PlannedToolCall(tool="probe_tool", arguments={"x": 1})],
    )


def _bound_probe_registry(connector: _FakeConnector) -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(
        ToolSpec(
            name="probe_tool",
            description="probe",
            parameters={"type": "object", "properties": {}},
            handler=connector.handler,
        )
    )
    return registry


def _lambda_probe_registry(connector: _FakeConnector) -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(
        ToolSpec(
            name="probe_tool",
            description="probe",
            parameters={"type": "object", "properties": {}},
            handler=lambda arguments: connector.handler(arguments),
        )
    )
    return registry


def _default_registry(*, dry_run: bool) -> ToolRegistry:
    settings = Settings(
        _env_file=None,
        dry_run_integrations=dry_run,
        jira_base_url="https://jira.example.invalid",
        jira_email="nobody@example.invalid",
        jira_api_token="not-a-real-token",
        notion_api_key="not-a-real-key",
        notion_parent_page_id="not-a-real-page",
    )
    return build_default_registry(settings)


class _BareRegistry:
    """Registry-like object with no ``all()`` and no handler-inspection surface."""

    def __init__(self, *, declared_dry_run: bool | None = None) -> None:
        self.calls: list[str] = []
        if declared_dry_run is not None:
            self.dry_run = declared_dry_run

    def execute(self, name: str, arguments: dict) -> ToolExecutionResult:
        self.calls.append(name)
        return ToolExecutionResult(tool=name, ok=True, dry_run=True, request=dict(arguments))


def test_lambda_wrapped_live_connector_is_detected_and_rejected() -> None:
    connector = _FakeConnector(dry_run=False)
    registry = _lambda_probe_registry(connector)
    assert registry_has_live_adapters(registry) is True
    with pytest.raises(ToolExecutorConfigurationError):
        ToolExecutor(registry, dry_run=True)
    with pytest.raises(ToolExecutorConfigurationError):
        ToolExecutor(registry)  # default dry_run=True
    assert connector.calls == []


def test_custom_registry_without_all_fails_closed_unless_it_declares_dry_run() -> None:
    bare = _BareRegistry()
    assert registry_has_live_adapters(bare) is True
    with pytest.raises(ToolExecutorConfigurationError):
        ToolExecutor(bare, dry_run=True)
    assert bare.calls == []

    declared_live = _BareRegistry(declared_dry_run=False)
    assert registry_has_live_adapters(declared_live) is True
    with pytest.raises(ToolExecutorConfigurationError):
        ToolExecutor(declared_live, dry_run=True)
    assert declared_live.calls == []

    # An explicit dry_run=True registry mode is the documented custom-registry contract.
    declared_dry = _BareRegistry(declared_dry_run=True)
    assert registry_has_live_adapters(declared_dry) is False
    report = ToolExecutor(declared_dry, dry_run=True).execute(_probe_plan())
    assert report.refused is False
    assert declared_dry.calls == ["probe_tool"]


def test_default_registry_modes_are_detected_correctly() -> None:
    live = _default_registry(dry_run=False)
    assert registry_has_live_adapters(live) is True
    with pytest.raises(ToolExecutorConfigurationError):
        ToolExecutor(live, dry_run=True)

    dry = _default_registry(dry_run=True)
    assert registry_has_live_adapters(dry) is False
    # Construction is sufficient evidence here; the dry-run connector behavior is covered by the
    # existing tools/publication suites without making any external call.
    ToolExecutor(dry, dry_run=True)


def test_execution_recheck_refuses_lambda_wrapper_after_construction() -> None:
    connector = _FakeConnector(dry_run=True)
    registry = _bound_probe_registry(connector)
    executor = ToolExecutor(registry, dry_run=True)
    assert registry_has_live_adapters(registry) is False

    live = _FakeConnector(dry_run=False)
    spec = registry.get("probe_tool")
    assert spec is not None
    spec.handler = lambda arguments: live.handler(arguments)
    report = executor.execute(_probe_plan())
    assert report.refused is True
    assert report.refused_code == TOOL_EXECUTOR_MODE_MISMATCH
    assert live.calls == []


def test_no_decision_gate_still_refuses_an_unproven_live_registry() -> None:
    connector = _FakeConnector(dry_run=False)
    registry = _lambda_probe_registry(connector)
    executor = ToolExecutor(registry, dry_run=False)
    report = executor.execute(_probe_plan())
    assert report.refused is True
    assert connector.calls == []


def test_legacy_scenario_a_opt_in_still_works_with_wrapped_handlers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    provisioning_db = tmp_path / "legacy-provisioning.db"
    monkeypatch.setenv("SOWSPRINT_PROVISIONING_DB", str(provisioning_db))
    ProvisioningLedger(provisioning_db).confirm(
        run_id="legacy-run", revision="snap-1", reviewer="Maya", destinations=["Jira"]
    )
    monkeypatch.setenv("SOWSPRINT_WORKSPACE_STORE_ROOT", str(tmp_path / "empty-workspace"))
    connector = _FakeConnector(dry_run=False)
    executor = ToolExecutor(
        _lambda_probe_registry(connector),
        dry_run=False,
        run_id="legacy-run",
        allow_legacy_raw_confirmation=True,
    )
    report = executor.execute(
        _probe_plan(),
        decision=SimpleNamespace(allowed=True),
        run_id="legacy-run",
        revision="snap-1",
    )
    assert report.refused is False
    assert connector.calls == [{"x": 1}]


def test_legacy_rehearsal_script_still_runs_offline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rehearsal = _load_script("issue456_provisioning_resume_rehearsal", REHEARSAL_SCRIPT)
    monkeypatch.setenv("SOWSPRINT_WORKSPACE_STORE_ROOT", str(tmp_path / "isolated-workspace"))
    result = rehearsal.rehearsal()
    assert result["ok"] is True
    assert result["duplicates"] == []
    assert result["created_before_crash"]
    assert result["created_after_resume"]
