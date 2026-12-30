"""Issue #454 — low auth/provisioning residuals (L-1..L-5) and provisioning-history reads.

All stores, key files and session databases are temporary.  No real Workspace, Scenario B live
store, frozen fixture, external system, real credential or paid model is used.  No secret or bearer
token is printed by the tests; the admin CLI assertions check that it is absent from output.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import importlib.util
import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest

from sowsprint.config import Settings, reset_settings_cache
from sowsprint.provisioning import (
    ProvisioningLedger,
    has_valid_session_proof,
    read_provisioning_history,
)
from sowsprint.tools.executor import (
    LEGACY_RAW_PROVISIONING_ENV,
    TOOL_EXECUTOR_MODE_MISMATCH,
    ToolExecutor,
    ToolExecutorConfigurationError,
    registry_has_live_adapters,
)
from sowsprint.tools.planner import PlannedToolCall, ToolCallPlan
from sowsprint.tools.registry import ToolRegistry, ToolSpec, build_default_registry
from sowsprint.tools.types import ToolExecutionResult
from sowsprint.workspace.auth_context import ServerAuthContext
from sowsprint.workspace.auth_keys import (
    PROOF_KEY_FILE_ENV,
    PROOF_PREVIOUS_SECRETS_ENV,
    PROOF_SECRET_ENV,
    AuthKeyConfigurationError,
    initialize_key_file,
    keyring_status,
    load_keyring,
    read_key_file,
)
from sowsprint.workspace.auth_session import (
    SESSION_DB_ENV,
    SESSION_TTL_ENV,
    WorkspaceSessionConfigurationError,
    WorkspaceSessionInvalidError,
    WorkspaceSessionStore,
)
from sowsprint.workspace.config import SYNTHETIC_MARKER, WorkspaceConfig
from sowsprint.workspace.publication import evaluate_workspace_publication
from sowsprint.workspace.roles import OWNER_DEMO_ROLES
from sowsprint.workspace.service import WorkspaceService
from sowsprint.workspace.session_proof import (
    PROOF_PREFIX,
    decode_session_proof,
    sign_session_proof,
    verify_session_proof,
)
from sowsprint.workspace.synthetic import READY_C, build_workspace

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "uat_workspace_517" / "scenario_b_live"
ADMIN_SCRIPT = ROOT / "scripts" / "workspace_auth_admin.py"

_ENV_KEYS = (
    "SOWSPRINT_ENVIRONMENT",
    SESSION_DB_ENV,
    SESSION_TTL_ENV,
    PROOF_KEY_FILE_ENV,
    PROOF_PREVIOUS_SECRETS_ENV,
    PROOF_SECRET_ENV,
    LEGACY_RAW_PROVISIONING_ENV,
    "SOWSPRINT_PROVISIONING_DB",
    "SOWSPRINT_WORKSPACE_RUNS_DB",
    "SOWSPRINT_WORKSPACE_PROVISIONING_DB",
)


@pytest.fixture(autouse=True)
def _clean_issue454_environment(monkeypatch: pytest.MonkeyPatch):
    for name in _ENV_KEYS:
        monkeypatch.delenv(name, raising=False)
    reset_settings_cache()
    yield
    for name in _ENV_KEYS:
        monkeypatch.delenv(name, raising=False)
    reset_settings_cache()


def _auth() -> ServerAuthContext:
    return ServerAuthContext.from_accounts(
        [
            ("viewer", "viewer"),
            ("reviewer", "reviewer"),
            ("approver", "approver"),
            ("provisioner", "provisioning_authorizer"),
            ("owner", OWNER_DEMO_ROLES),
        ],
        source="issue454-test",
    )


def _load_admin():
    spec = importlib.util.spec_from_file_location("issue454_workspace_auth_admin", ADMIN_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SOWSPRINT_ENVIRONMENT", "production")
    reset_settings_cache()


# --------------------------------------------------------------------------------------
# L-1: revocation works without the proof key; production still fails closed for writes
# --------------------------------------------------------------------------------------


def test_production_revocation_cli_works_without_proof_key_and_invalidates_sessions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    admin = _load_admin()
    db_path = tmp_path / "sessions.db"
    auth = _auth()
    store = WorkspaceSessionStore(path=db_path)
    owner = store.issue("owner", auth)
    approver = store.issue("approver", auth)
    viewer = store.issue("viewer", auth)

    _production(monkeypatch)
    # The production store still requires a shared proof key; revocation must not construct it.
    with pytest.raises(WorkspaceSessionConfigurationError, match="session proof key"):
        WorkspaceSessionStore(path=db_path)
    # The documented production setup can also select the store through the environment.
    monkeypatch.setenv(SESSION_DB_ENV, str(db_path))

    assert admin.main(["revoke-user", "owner", "--session-db", str(db_path)]) == 0
    assert "revoked=1" in capsys.readouterr().out
    with pytest.raises(WorkspaceSessionInvalidError):
        store.validate(owner.token, auth)

    assert (
        admin.main(["revoke-session", approver.principal.session_id, "--session-db", str(db_path)])
        == 0
    )
    assert "revoked=1" in capsys.readouterr().out
    with pytest.raises(WorkspaceSessionInvalidError):
        store.validate(approver.token, auth)

    assert admin.main(["revoke-all"]) == 0
    output = capsys.readouterr().out
    assert "revoked=1" in output
    assert owner.token not in output and approver.token not in output and viewer.token not in output
    with pytest.raises(WorkspaceSessionInvalidError):
        store.validate(viewer.token, auth)

    # Missing store gives a clear operator error rather than a crash.
    missing = tmp_path / "missing.db"
    assert admin.main(["revoke-all", "--session-db", str(missing)]) == 2
    captured = capsys.readouterr()
    assert "does not exist" in captured.err


@pytest.mark.parametrize("mode", ["key-file", "env-secret"])
def test_production_revocation_cli_still_works_with_configured_proof_key(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    mode: str,
) -> None:
    admin = _load_admin()
    db_path = tmp_path / "sessions.db"
    if mode == "key-file":
        key_path = tmp_path / "keyring.json"
        initialize_key_file(key_path)
        monkeypatch.setenv(PROOF_KEY_FILE_ENV, str(key_path))
    else:
        monkeypatch.setenv(PROOF_SECRET_ENV, "issue454-fake-production-secret")
    _production(monkeypatch)
    auth = _auth()
    store = WorkspaceSessionStore(path=db_path)
    issued = store.issue("owner", auth)
    assert (
        admin.main(["revoke-session", issued.principal.session_id, "--session-db", str(db_path)])
        == 0
    )
    output = capsys.readouterr().out
    assert "revoked=1" in output and issued.token not in output
    with pytest.raises(WorkspaceSessionInvalidError):
        store.validate(issued.token, auth)


# --------------------------------------------------------------------------------------
# L-2: malformed keyring/proof inputs fail closed cleanly
# --------------------------------------------------------------------------------------


def _write_keyring(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload), encoding="utf-8")
    path.chmod(0o600)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


@pytest.mark.parametrize(
    "payload",
    [
        {"version": "1", "active": _b64(b"x" * 32)},
        {"version": True, "active": _b64(b"x" * 32)},
        {"version": None, "active": _b64(b"x" * 32)},
        {"version": 2, "active": _b64(b"x" * 32)},
        {"version": 1},
        {"version": 1, "active": "not base64 @@@@"},
        {"version": 1, "active": _b64(b"short")},
        {"version": 1, "active": _b64(b"x" * 32), "previous": "not-a-list"},
        {"version": 1, "active": _b64(b"x" * 32), "previous": [123]},
        {"version": 1, "active": "\u00e9"},
    ],
)
def test_malformed_keyring_fails_closed_with_structured_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, payload: dict
) -> None:
    key_path = tmp_path / "keyring.json"
    _write_keyring(key_path, payload)
    monkeypatch.setenv(PROOF_KEY_FILE_ENV, str(key_path))

    with pytest.raises(AuthKeyConfigurationError):
        read_key_file(key_path)
    with pytest.raises(AuthKeyConfigurationError):
        load_keyring()
    status = keyring_status()
    assert status["configured"] is False and status["valid"] is False
    assert isinstance(status["error"], str) and status["error"]
    with pytest.raises(AuthKeyConfigurationError):
        sign_session_proof(
            action="approve",
            run_id="run-1",
            snapshot_digest="digest-1",
            actor_id="approver",
            actor_role="approver",
            session_id="session-1",
            issued_at=1.0,
            expires_at=2.0,
        )
    assert decode_session_proof("sp1.x.y") is None
    assert (
        verify_session_proof(
            "sp1.x.y",
            action="approve",
            run_id="run-1",
            snapshot_digest="digest-1",
            actor_id="approver",
            actor_role="approver",
            session_id="session-1",
        )
        is False
    )

    # Production session-store construction fails closed with the configuration error, not a
    # raw ValueError from version parsing.
    _production(monkeypatch)
    with pytest.raises(WorkspaceSessionConfigurationError):
        WorkspaceSessionStore(path=tmp_path / "sessions.db")


def test_malformed_session_proof_inputs_return_false_without_raising(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(PROOF_SECRET_ENV, "issue454-proof-fuzz-secret")
    malformed = [
        "",
        "not-a-proof",
        PROOF_PREFIX,
        f"{PROOF_PREFIX}.only-two",
        f"{PROOF_PREFIX}.x.y.z",
        f"{PROOF_PREFIX}.@@@.bad",
        f"{PROOF_PREFIX}.{_b64(b'not json')}.bad",
        f"{PROOF_PREFIX}.\u00e9.\u00e9",
        f"{PROOF_PREFIX}.x.\u00e9",
        f"{PROOF_PREFIX}.x",
        "sp1.." + "0" * 64,
    ]
    for proof in malformed:
        assert decode_session_proof(proof) is None
        assert (
            verify_session_proof(
                proof,
                action="approve",
                run_id="run-1",
                snapshot_digest="digest-1",
                actor_id="approver",
                actor_role="approver",
                session_id="session-1",
            )
            is False
        )
    for wrong_type in (None, 123, b"sp1.x.y", {}, [], True):
        assert decode_session_proof(wrong_type) is None  # type: ignore[arg-type]
        assert (
            verify_session_proof(
                wrong_type,
                action="approve",
                run_id="run-1",
                snapshot_digest="digest-1",
                actor_id="approver",
                actor_role="approver",
                session_id="session-1",
            )
            is False
        )


def test_valid_mac_over_malformed_proof_payload_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(PROOF_SECRET_ENV, "issue454-valid-mac-malformed-payload")
    ring = load_keyring()
    assert ring is not None

    def _sign_payload(payload: dict) -> str:
        encoded = _b64(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8"))
        mac = hmac.new(ring.active, encoded.encode("ascii"), hashlib.sha256).hexdigest()
        return f"{PROOF_PREFIX}.{encoded}.{mac}"

    base = {
        "v": 1,
        "action": "approve",
        "run_id": "run-1",
        "revision_number": 1,
        "snapshot_digest": "digest-1",
        "actor_id": "approver",
        "actor_role": "approver",
        "session_id": "session-1",
        "auth_source": "",
        "issued_at": 1.0,
        "expires_at": 2.0,
        "destinations": [],
    }
    bad_version = _sign_payload({**base, "v": "1"})
    assert decode_session_proof(bad_version) is None
    bad_revision = _sign_payload({**base, "revision_number": "not-an-int"})
    bad_destinations = _sign_payload({**base, "destinations": "Jira"})
    bad_expiry = _sign_payload({**base, "expires_at": "nan"})
    assert (
        verify_session_proof(
            bad_revision,
            action="approve",
            run_id="run-1",
            snapshot_digest="digest-1",
            actor_id="approver",
            actor_role="approver",
            session_id="session-1",
            revision_number=1,
            now=1.5,
        )
        is False
    )
    assert (
        verify_session_proof(
            bad_destinations,
            action="approve",
            run_id="run-1",
            snapshot_digest="digest-1",
            actor_id="approver",
            actor_role="approver",
            session_id="session-1",
            revision_number=1,
            destinations=("Jira",),
            now=1.5,
        )
        is False
    )
    assert (
        verify_session_proof(
            bad_expiry,
            action="approve",
            run_id="run-1",
            snapshot_digest="digest-1",
            actor_id="approver",
            actor_role="approver",
            session_id="session-1",
            revision_number=1,
            now=1.5,
        )
        is False
    )
    with pytest.raises(ValueError):
        sign_session_proof(
            action="approve",
            run_id="run-1",
            snapshot_digest="digest-1",
            actor_id="approver",
            actor_role="approver",
            session_id="session-1",
            issued_at=float("nan"),
            expires_at=2.0,
        )


# --------------------------------------------------------------------------------------
# L-3: invalid/NaN/inf/negative TTLs are rejected everywhere
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_ttl",
    [float("nan"), float("inf"), float("-inf"), 0, -1, -0.5, "not-a-number", "", True, object()],
)
def test_invalid_ttl_is_rejected_for_memory_persistent_and_issue_paths(
    tmp_path: Path, bad_ttl: object
) -> None:
    with pytest.raises(ValueError):
        WorkspaceSessionStore(ttl_seconds=bad_ttl)  # type: ignore[arg-type]
    db_path = tmp_path / "sessions.db"
    with pytest.raises(ValueError):
        WorkspaceSessionStore(ttl_seconds=bad_ttl, path=db_path)  # type: ignore[arg-type]
    assert not db_path.exists()

    auth = _auth()
    for store in (
        WorkspaceSessionStore(),
        WorkspaceSessionStore(path=tmp_path / "valid-sessions.db"),
    ):
        with pytest.raises(ValueError):
            store.issue("owner", auth, ttl_seconds=bad_ttl)  # type: ignore[arg-type]
        assert store.active_count == 0


def test_invalid_ttl_in_production_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(PROOF_SECRET_ENV, "issue454-ttl-production-secret")
    _production(monkeypatch)
    with pytest.raises(ValueError):
        WorkspaceSessionStore(ttl_seconds=float("nan"))
    with pytest.raises(ValueError):
        WorkspaceSessionStore(
            ttl_seconds=float("inf"), path=tmp_path / "production-sessions.db"
        )
    with pytest.raises(ValueError):
        WorkspaceSessionStore(ttl_seconds=-1, path=tmp_path / "production-sessions.db")


# --------------------------------------------------------------------------------------
# L-4: service and publication agree on normalized auth_method
# --------------------------------------------------------------------------------------


def _config(folder: Path, *, synthetic: bool = False) -> WorkspaceConfig:
    return WorkspaceConfig(
        store_root=folder,
        runs_db=folder / "runs.db",
        clarifications_db=folder / "clarifications.db",
        review_db=folder / "review_workflow.db",
        provisioning_db=folder / "provisioning.db",
        checkpoint_url=f"sqlite:///{folder / 'checkpoints.db'}",
        audit_trail=folder / "audit-trail",
        label="TEST",
        synthetic=synthetic,
    )


def _real_like(tmp_path: Path, name: str) -> tuple[Path, WorkspaceConfig]:
    target = tmp_path / name
    build_workspace(target, copy_live=False, live_root=FIXTURE)
    with sqlite3.connect(target / "runs.db") as db:
        db.execute("UPDATE runs SET title=? WHERE run_id=?", ("Scenario B test review", READY_C))
        row = db.execute(
            "SELECT document FROM revisions WHERE run_id=? AND number=5", (READY_C,)
        ).fetchone()
        document = json.loads(row[0])
        document["title"] = "Scenario B test review"
        db.execute(
            "UPDATE revisions SET document=? WHERE run_id=? AND number=5",
            (json.dumps(document), READY_C),
        )
    marker = target / SYNTHETIC_MARKER
    if marker.exists():
        marker.unlink()
    return target, _config(target)


def _approved_and_confirmed(
    tmp_path: Path, name: str
) -> tuple[WorkspaceConfig, WorkspaceSessionStore, ServerAuthContext, int, str]:
    _target, config = _real_like(tmp_path, name)
    auth = _auth()
    store = WorkspaceSessionStore()
    service = WorkspaceService(config, auth_context=auth, session_store=store)
    case = service.case(READY_C)
    assert case is not None
    service.approve(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="approver",
        session_token=store.issue("approver", auth).token,
    )
    service.confirm_provisioning(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="provisioner",
        destinations=["Jira"],
        confirmed=True,
        session_token=store.issue("provisioner", auth).token,
    )
    return config, store, auth, case.revision_number, case.snapshot_digest


@pytest.mark.parametrize(
    ("auth_method", "trusted"),
    [
        ("session", True),
        (" session ", True),
        ("SESSION", True),
        ("\tSession\n", True),
        ("explicit_test", False),
        ("raw", False),
        ("sessionx", False),
        ("", False),
    ],
)
def test_confirmation_auth_method_is_consistent_between_service_and_publication(
    tmp_path: Path, auth_method: str, trusted: bool
) -> None:
    config, _store, auth, _revision, digest = _approved_and_confirmed(
        tmp_path, f"l4-confirmation-{abs(hash(auth_method))}"
    )
    with sqlite3.connect(config.provisioning_db) as db:
        db.execute(
            "UPDATE provisioning_confirmations SET auth_method=? WHERE run_id=? AND revision=?",
            (auth_method, READY_C, digest),
        )
    service = WorkspaceService(config, auth_context=auth)
    case = service.case(READY_C)
    assert case is not None
    confirmation = case.provisioning_confirmation
    assert confirmation is not None
    assert service.confirmation_is_trusted(confirmation) is trusted
    assert has_valid_session_proof(confirmation) is trusted
    publication = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=True, auth_context=auth
    )
    assert publication.provisioning_trusted is trusted
    assert publication.allowed is trusted


@pytest.mark.parametrize(
    ("auth_method", "trusted"),
    [
        ("session", True),
        (" session ", True),
        ("SESSION", True),
        ("explicit_test", False),
        ("raw", False),
        ("", False),
    ],
)
def test_decision_auth_method_is_consistent_between_service_and_publication(
    tmp_path: Path, auth_method: str, trusted: bool
) -> None:
    config, _store, auth, _revision, digest = _approved_and_confirmed(
        tmp_path, f"l4-decision-{abs(hash(auth_method))}"
    )
    with sqlite3.connect(config.review_db) as db:
        db.execute(
            "UPDATE workspace_decisions SET auth_method=? WHERE run_id=? AND snapshot_digest=? "
            "AND decision='approve'",
            (auth_method, READY_C, digest),
        )
    service = WorkspaceService(config, auth_context=auth)
    case = service.case(READY_C)
    assert case is not None
    assert (service.decision_remediation_reason(case) == "") is trusted
    publication = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=True, auth_context=auth
    )
    assert publication.approval_eligible is trusted
    assert publication.allowed is trusted


# --------------------------------------------------------------------------------------
# L-5: direct live registries cannot bypass the gate with dry_run=True
# --------------------------------------------------------------------------------------


class _FakeConnector:
    def __init__(self, *, dry_run: bool) -> None:
        self.dry_run = dry_run
        self.calls: list[dict] = []

    def handler(self, arguments: dict) -> ToolExecutionResult:
        self.calls.append(dict(arguments))
        return ToolExecutionResult(tool="probe_tool", ok=True, dry_run=False)


def _probe_plan() -> ToolCallPlan:
    return ToolCallPlan(
        summary="issue454 probe",
        calls=[PlannedToolCall(tool="probe_tool", arguments={"x": 1})],
    )


def _probe_registry(connector: _FakeConnector) -> ToolRegistry:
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


def _live_default_registry():
    settings = Settings(
        _env_file=None,
        dry_run_integrations=False,
        jira_base_url="https://jira.example.invalid",
        jira_email="nobody@example.invalid",
        jira_api_token="not-a-real-token",
        notion_api_key="not-a-real-key",
        notion_parent_page_id="not-a-real-page",
    )
    return build_default_registry(settings)


def test_direct_live_registry_with_dry_run_true_is_rejected_at_construction() -> None:
    connector = _FakeConnector(dry_run=False)
    registry = _probe_registry(connector)
    assert registry_has_live_adapters(registry) is True
    with pytest.raises(ToolExecutorConfigurationError):
        ToolExecutor(registry, dry_run=True)
    with pytest.raises(ToolExecutorConfigurationError):
        ToolExecutor(registry)  # default dry_run=True
    assert connector.calls == []

    # The real connector wiring (live settings) is detected too; no network call is made.
    live_registry = _live_default_registry()
    assert registry_has_live_adapters(live_registry) is True
    with pytest.raises(ToolExecutorConfigurationError):
        ToolExecutor(live_registry, dry_run=True)


def test_dry_run_executor_refuses_if_registry_becomes_live_after_construction() -> None:
    connector = _FakeConnector(dry_run=True)
    executor = ToolExecutor(_probe_registry(connector), dry_run=True)
    assert connector.dry_run is True
    connector.dry_run = False
    report = executor.execute(_probe_plan())
    assert report.refused is True
    assert report.refused_code == TOOL_EXECUTOR_MODE_MISMATCH
    assert connector.calls == []


def test_live_executor_without_a_decision_cannot_call_a_live_connector(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SOWSPRINT_WORKSPACE_RUNS_DB", str(tmp_path / "absent-runs.db"))
    connector = _FakeConnector(dry_run=False)
    executor = ToolExecutor(
        _probe_registry(connector),
        dry_run=False,
        workspace_config=_config(tmp_path / "empty-workspace"),
        auth_context=_auth(),
    )
    report = executor.execute(_probe_plan())
    assert report.refused is True
    assert connector.calls == []


def test_historical_scenario_a_legacy_opt_in_still_works(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    provisioning_db = tmp_path / "legacy-provisioning.db"
    monkeypatch.setenv("SOWSPRINT_PROVISIONING_DB", str(provisioning_db))
    ProvisioningLedger(provisioning_db).confirm(
        run_id="legacy-run", revision="snap-1", reviewer="Maya", destinations=["Jira"]
    )
    connector = _FakeConnector(dry_run=False)
    executor = ToolExecutor(
        _probe_registry(connector),
        dry_run=False,
        run_id="legacy-run",
        workspace_config=_config(tmp_path / "empty-workspace"),
        auth_context=_auth(),
        allow_legacy_raw_confirmation=True,
    )
    report = executor.execute(
        _probe_plan(), decision=SimpleNamespace(allowed=True), run_id="legacy-run", revision="snap-1"
    )
    assert report.refused is False
    assert connector.calls == [{"x": 1}]


# --------------------------------------------------------------------------------------
# UI gap support: read-only provisioning history preserves archived rows
# --------------------------------------------------------------------------------------


def test_provisioning_history_read_is_read_only_and_preserves_archived_rows(
    tmp_path: Path,
) -> None:
    missing = tmp_path / "missing-provisioning.db"
    assert read_provisioning_history(missing, READY_C) == ()
    assert not missing.exists()

    _target, config = _real_like(tmp_path, "history")
    auth = _auth()
    store = WorkspaceSessionStore()
    service = WorkspaceService(config, auth_context=auth, session_store=store)
    case = service.case(READY_C)
    assert case is not None
    service.approve(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="approver",
        session_token=store.issue("approver", auth).token,
    )
    legacy = ProvisioningLedger(config.provisioning_db).confirm(
        run_id=READY_C,
        revision=case.snapshot_digest,
        reviewer="legacy-provisioner",
        destinations=["Jira"],
        actor_role="provisioning_authorizer",
    )
    assert service.provisioning_history(READY_C) == ()
    updated = service.confirm_provisioning(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="provisioner",
        destinations=["Jira"],
        confirmed=True,
        session_token=store.issue("provisioner", auth).token,
    )
    assert updated.provisioning_confirmation is not None
    history = service.provisioning_history(READY_C, case.snapshot_digest)
    assert len(history) == 1
    assert history[0].reviewer == legacy.reviewer
    assert history[0].destinations == ("Jira",)
    assert history[0].session_proof == ""
    assert history[0].auth_method == ""
