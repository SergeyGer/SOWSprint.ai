"""Phase 5.20A — Issue #451 production auth hardening.

Covers the persistent/shared session store, HMAC keyring (env/file, rotation, retirement), bounded
TTL and replay semantics, revocation, cross-process validation, production fail-closed behaviour and
a service-level revocation path.  All files are temporary; no real secret is committed or printed.
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import os
import sqlite3
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest

from sowsprint.config import reset_settings_cache
from sowsprint.provisioning import ProvisioningLedger
from sowsprint.workspace.auth_context import ServerAuthContext
from sowsprint.workspace.auth_keys import (
    PROOF_KEY_FILE_ENV,
    PROOF_PREVIOUS_SECRETS_ENV,
    PROOF_SECRET_ENV,
    AuthKeyConfigurationError,
    initialize_key_file,
    key_fingerprint,
    read_key_file,
    retire_previous_keys,
    rotate_key_file,
)
from sowsprint.workspace.auth_session import (
    DEFAULT_SESSION_TTL_SECONDS,
    MAX_SESSION_TTL_SECONDS,
    SESSION_DB_ENV,
    SESSION_TTL_ENV,
    WorkspaceSessionConfigurationError,
    WorkspaceSessionExpiredError,
    WorkspaceSessionInvalidError,
    WorkspaceSessionStore,
    default_session_store,
    reset_default_session_store,
)
from sowsprint.workspace.config import SYNTHETIC_MARKER, WorkspaceConfig
from sowsprint.workspace.roles import OWNER_DEMO_ROLES
from sowsprint.workspace.service import WorkspaceService
from sowsprint.workspace.session_proof import sign_session_proof, verify_session_proof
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
)


def _auth() -> ServerAuthContext:
    return ServerAuthContext.from_accounts(
        [
            ("viewer", "viewer"),
            ("reviewer", "reviewer"),
            ("approver", "approver"),
            ("provisioner", "provisioning_authorizer"),
            ("owner", OWNER_DEMO_ROLES),
        ],
        source="issue451-auth-hardening-test",
    )


@pytest.fixture(autouse=True)
def _clean_auth_environment(monkeypatch: pytest.MonkeyPatch):
    for name in _ENV_KEYS:
        monkeypatch.delenv(name, raising=False)
    reset_settings_cache()
    with contextlib.suppress(Exception):
        reset_default_session_store()
    yield
    # Restore a development environment before cleaning the process-wide default store.
    for name in _ENV_KEYS:
        monkeypatch.delenv(name, raising=False)
    reset_settings_cache()
    with contextlib.suppress(Exception):
        reset_default_session_store()
    reset_settings_cache()


def _proof(
    *,
    action: str = "approve",
    run_id: str = "run-1",
    digest: str = "digest-1",
    actor: str = "approver",
    role: str = "approver",
    session_id: str = "session-1",
    destinations: tuple[str, ...] = (),
) -> str:
    now = time.time()
    return sign_session_proof(
        action=action,
        run_id=run_id,
        snapshot_digest=digest,
        actor_id=actor,
        actor_role=role,
        session_id=session_id,
        auth_source="test",
        issued_at=now,
        expires_at=now + 3600,
        destinations=destinations,
    )


def _verify(proof: str, **overrides: object) -> bool:
    values: dict[str, object] = {
        "action": "approve",
        "run_id": "run-1",
        "snapshot_digest": "digest-1",
        "actor_id": "approver",
        "actor_role": "approver",
        "session_id": "session-1",
        "auth_source": "test",
        "destinations": (),
    }
    values.update(overrides)
    return verify_session_proof(proof, **values)


def test_sqlite_session_store_survives_restart_and_is_shared_between_instances(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "sessions.db"
    auth = _auth()
    first = WorkspaceSessionStore(path=db_path)
    issued = first.issue("owner", auth)
    assert db_path.exists()
    assert stat.S_IMODE(db_path.stat().st_mode) == 0o600
    assert first.describe()["persistent"] is True

    # A new process (simulated by an independent store instance on the same file) sees the session.
    second = WorkspaceSessionStore(path=db_path)
    principal = second.validate(issued.token, auth)
    assert principal.username == "owner"
    assert principal.session_id == issued.principal.session_id

    # Revocation from one process is immediately effective in the other; replay is refused.
    assert second.revoke(issued.token) is True
    with pytest.raises(WorkspaceSessionInvalidError):
        first.validate(issued.token, auth)

    # Revoking by username and by public session id also works against the shared store.
    other = first.issue("approver", auth)
    assert second.revoke_user("approver") == 1
    with pytest.raises(WorkspaceSessionInvalidError):
        first.validate(other.token, auth)
    third = first.issue("viewer", auth)
    assert second.revoke_session(third.principal.session_id) == 1
    with pytest.raises(WorkspaceSessionInvalidError):
        first.validate(third.token, auth)


def test_cross_process_session_validation(tmp_path: Path) -> None:
    db_path = tmp_path / "sessions.db"
    auth = _auth()
    store = WorkspaceSessionStore(path=db_path)
    issued = store.issue("owner", auth)
    token_file = tmp_path / "token.txt"
    token_file.write_text(issued.token, encoding="utf-8")
    token_file.chmod(0o600)
    child = (
        "import sys\n"
        "from pathlib import Path\n"
        "from sowsprint.workspace.auth_context import ServerAuthContext\n"
        "from sowsprint.workspace.auth_session import WorkspaceSessionStore\n"
        "ctx = ServerAuthContext.from_accounts(["
        "('owner', 'viewer,reviewer,approver,provisioning_authorizer')])\n"
        "token = Path(sys.argv[1]).read_text(encoding='utf-8').strip()\n"
        "principal = WorkspaceSessionStore(path=sys.argv[2]).validate(token, ctx)\n"
        "assert principal.username == 'owner'\n"
        "print('validated')\n"
    )
    env = os.environ.copy()
    for name in _ENV_KEYS:
        env.pop(name, None)
    env["SOWSPRINT_ENVIRONMENT"] = "development"
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(
        [sys.executable, "-c", child, str(token_file), str(db_path)],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "validated" in result.stdout
    assert issued.token not in result.stdout and issued.token not in result.stderr


def test_session_ttl_is_bounded_and_replay_is_bearer_until_expiry(tmp_path: Path) -> None:
    auth = _auth()
    now = [1000.0]
    store = WorkspaceSessionStore(
        ttl_seconds=MAX_SESSION_TTL_SECONDS * 10,
        clock=lambda: now[0],
        path=tmp_path / "sessions.db",
    )
    assert store.ttl_seconds == float(MAX_SESSION_TTL_SECONDS)
    issued = store.issue("owner", auth)
    assert issued.principal.expires_at == 1000.0 + MAX_SESSION_TTL_SECONDS

    # Standard bearer semantics: the same live token may be presented by the same principal more
    # than once until it expires or is revoked.
    assert store.validate(issued.token, auth).username == "owner"
    assert store.validate(issued.token, auth).username == "owner"
    now[0] = issued.principal.expires_at + 0.001
    with pytest.raises(WorkspaceSessionExpiredError):
        store.validate(issued.token, auth)
    assert store.active_count == 0


def test_session_ttl_env_override_is_clamped_and_invalid_falls_back_to_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(SESSION_TTL_ENV, str(MAX_SESSION_TTL_SECONDS * 100))
    huge = WorkspaceSessionStore(path=tmp_path / "huge.db")
    assert huge.ttl_seconds == float(MAX_SESSION_TTL_SECONDS)
    monkeypatch.setenv(SESSION_TTL_ENV, "not-a-number")
    default = WorkspaceSessionStore(path=tmp_path / "default.db")
    assert default.ttl_seconds == float(DEFAULT_SESSION_TTL_SECONDS)
    monkeypatch.setenv(SESSION_TTL_ENV, "0")
    zero = WorkspaceSessionStore(path=tmp_path / "zero.db")
    assert zero.ttl_seconds == float(DEFAULT_SESSION_TTL_SECONDS)


def test_env_proof_secret_rotation_and_retirement(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(PROOF_SECRET_ENV, "first-secret")
    old_proof = _proof()
    assert _verify(old_proof) is True

    monkeypatch.setenv(PROOF_SECRET_ENV, "second-secret")
    monkeypatch.setenv(PROOF_PREVIOUS_SECRETS_ENV, "first-secret")
    assert _verify(old_proof) is True
    new_proof = _proof(actor="owner", role="approver")
    assert _verify(new_proof, actor_id="owner", actor_role="approver") is True

    monkeypatch.delenv(PROOF_PREVIOUS_SECRETS_ENV, raising=False)
    assert _verify(old_proof) is False
    assert _verify(new_proof, actor_id="owner", actor_role="approver") is True


def test_key_file_rotation_retirement_and_permissions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    key_path = tmp_path / "keys" / "keyring.json"
    monkeypatch.setenv(PROOF_KEY_FILE_ENV, str(key_path))
    old_ring = initialize_key_file(key_path)
    assert read_key_file(key_path).active == old_ring.active
    assert stat.S_IMODE(key_path.stat().st_mode) == 0o600
    old_proof = _proof()

    new_ring, retired = rotate_key_file(key_path, keep_previous=1)
    assert new_ring.active != old_ring.active
    assert new_ring.previous == (old_ring.active,)
    assert retired == ()
    # The retired key remains accepted during the rotation overlap.
    assert _verify(old_proof) is True
    new_proof = _proof(session_id="session-2")
    assert _verify(new_proof, session_id="session-2") is True

    kept, retired = retire_previous_keys(key_path)
    assert retired == (key_fingerprint(old_ring.active),)
    assert kept.previous == ()
    assert _verify(old_proof) is False
    assert _verify(new_proof, session_id="session-2") is True

    # A group/world-readable key file is refused (fail closed), as is a mismatched MAC.
    key_path.chmod(0o644)
    with pytest.raises(AuthKeyConfigurationError):
        read_key_file(key_path)
    with pytest.raises(AuthKeyConfigurationError):
        _proof(session_id="session-3")
    assert _verify(new_proof, session_id="session-2") is False
    key_path.chmod(0o600)
    assert _verify(new_proof, session_id="session-2") is True

    tampered = new_proof.rsplit(".", 1)[0] + "." + "0" * 64
    assert _verify(tampered, session_id="session-2") is False


def _load_admin():
    spec = importlib.util.spec_from_file_location("phase520a_workspace_auth_admin", ADMIN_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_admin_cli_status_rotate_and_revoke_without_printing_secrets(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    admin = _load_admin()
    key_path = tmp_path / "keyring.json"
    db_path = tmp_path / "sessions.db"
    assert admin.main(["init-key", "--key-file", str(key_path)]) == 0
    first_payload = json.loads(key_path.read_text(encoding="utf-8"))
    first_secret = first_payload["active"]

    assert (
        admin.main(
            [
                "rotate-key",
                "--key-file",
                str(key_path),
                "--keep-previous",
                "2",
            ]
        )
        == 0
    )
    rotated_payload = json.loads(key_path.read_text(encoding="utf-8"))
    second_secret = rotated_payload["active"]
    assert second_secret != first_secret
    assert first_secret in rotated_payload["previous"]
    output = capsys.readouterr().out
    assert first_secret not in output and second_secret not in output
    assert "active_fingerprint" in output

    auth = _auth()
    store = WorkspaceSessionStore(path=db_path)
    issued = store.issue("owner", auth)
    assert admin.main(["status", "--session-db", str(db_path), "--key-file", str(key_path), "--json"]) == 0
    status_output = capsys.readouterr().out
    status = json.loads(status_output)
    assert status["session_store"]["active_count"] == 1
    assert status["proof_key"]["previous_count"] == 1
    assert first_secret not in status_output and second_secret not in status_output
    assert issued.token not in status_output

    assert admin.main(["revoke-user", "owner", "--session-db", str(db_path)]) == 0
    revoke_output = capsys.readouterr().out
    assert "revoked=1" in revoke_output
    assert issued.token not in revoke_output
    with pytest.raises(WorkspaceSessionInvalidError):
        store.validate(issued.token, auth)

    key_payload_before = json.loads(key_path.read_text(encoding="utf-8"))
    assert admin.main(["retire-previous-keys", "--key-file", str(key_path)]) == 0
    retire_output = capsys.readouterr().out
    key_payload_after = json.loads(key_path.read_text(encoding="utf-8"))
    assert key_payload_after["previous"] == []
    assert key_payload_after["active"] == key_payload_before["active"]
    assert first_secret not in retire_output
    assert key_payload_before["previous"][0] not in retire_output


def test_production_requires_shared_session_store_and_proof_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SOWSPRINT_ENVIRONMENT", "production")
    reset_settings_cache()
    with pytest.raises(WorkspaceSessionConfigurationError):
        WorkspaceSessionStore()
    with pytest.raises(WorkspaceSessionConfigurationError):
        reset_default_session_store()
    with pytest.raises(AuthKeyConfigurationError):
        _proof()
    assert _verify("sp1.not-a-real-proof.value") is False

    # A key alone does not satisfy the shared session-store requirement.
    monkeypatch.setenv(PROOF_SECRET_ENV, "production-shared-secret")
    with pytest.raises(WorkspaceSessionConfigurationError):
        WorkspaceSessionStore()
    proof = _proof()
    assert _verify(proof) is True

    # A session store alone does not satisfy the shared proof-key requirement.
    monkeypatch.delenv(PROOF_SECRET_ENV)
    with pytest.raises(WorkspaceSessionConfigurationError):
        WorkspaceSessionStore(path=tmp_path / "sessions.db")

    # Both configured: sessions and proofs work; the default store is the shared one.
    monkeypatch.setenv(PROOF_SECRET_ENV, "production-shared-secret")
    monkeypatch.setenv(SESSION_DB_ENV, str(tmp_path / "sessions.db"))
    reset_settings_cache()
    store = WorkspaceSessionStore()
    issued = store.issue("owner", _auth())
    assert store.persistent is True
    assert store.validate(issued.token, _auth()).username == "owner"
    assert _verify(_proof()) is True
    reset_default_session_store()
    assert default_session_store().persistent is True


def _real_like(tmp_path: Path) -> tuple[Path, WorkspaceConfig]:
    target = tmp_path / "real-like"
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
    return target, WorkspaceConfig(
        store_root=target,
        runs_db=target / "runs.db",
        clarifications_db=target / "clarifications.db",
        review_db=target / "review_workflow.db",
        provisioning_db=target / "provisioning.db",
        checkpoint_url=f"sqlite:///{target / 'checkpoints.db'}",
        audit_trail=target / "audit-trail",
        label="TEST",
        synthetic=False,
    )


def test_revoked_persistent_session_cannot_authorize_a_workspace_write(tmp_path: Path) -> None:
    _target, config = _real_like(tmp_path)
    auth = _auth()
    store = WorkspaceSessionStore(path=tmp_path / "sessions.db")
    service = WorkspaceService(config, auth_context=auth, session_store=store)
    case = service.case(READY_C)
    assert case is not None
    approver_token = store.issue("approver", auth).token
    service.approve(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="approver",
        session_token=approver_token,
    )
    provisioner_token = store.issue("provisioner", auth).token
    assert store.revoke(provisioner_token) is True
    with pytest.raises(WorkspaceSessionInvalidError):
        service.confirm_provisioning(
            run_id=READY_C,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="provisioner",
            destinations=["Jira"],
            confirmed=True,
            session_token=provisioner_token,
        )
    assert ProvisioningLedger(config.provisioning_db).latest(READY_C) is None
