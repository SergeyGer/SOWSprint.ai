"""Server-issued, session-bound Workspace principals (Issue #449).

Phase 5.17F bound Workspace writes to a trusted *account* resolved from
``SOWSPRINT_AUTH_USERS``, but the service still accepted an ``actor_id`` string supplied by the
caller.  A direct Python caller who knew an Approver's username could invoke the service without
proving that a live, authenticated interactive session existed.

This module closes that gap with a normal server-side session credential:

* on a successful password sign-in the Workspace asks :class:`WorkspaceSessionStore` to issue a
  short-lived, random bearer token; only the SHA-256 digest of the token is kept server-side (memory
  in development, SQLite when a shared store is configured), together with the username, the trusted
  role string read from the server-side account store, a public session id for the audit ledger, and
  an absolute expiry;
* every Workspace write presents that token.  The service validates it against the trusted account
  store and uses the **session's** username and roles, never a caller-supplied username/role claim;
* a role change in the account store invalidates an already issued session (role downgrade or
  upgrade requires a fresh sign-in), and an expired/unknown/tampered token or an account removed
  from the store is rejected;
* the token is never printed, logged or written to the decision ledger.  The ledger stores only the
  public session id and the fact that the write was authorised by a session.

Issue #451 adds a shared SQLite session store (``SOWSPRINT_WORKSPACE_SESSION_DB``) so sessions
survive a process restart and are visible to every replica, plus bounded TTLs.  In the ``production``
environment a missing shared store or shared proof key fails closed; development/test keeps the
historical in-memory store and process-random key.  Bearer tokens remain reusable by the same
principal until expiry (standard bearer semantics); sign-out, a fresh browser sign-in, role changes
and explicit revocation invalidate them.  See ``docs/fin-509/phase5.20a-issue451-progress.md``.
"""

from __future__ import annotations

import hashlib
import math
import os
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from pathlib import Path

from .auth_context import ServerAuthContext, TrustedAuthContextError
from .auth_keys import AuthKeyConfigurationError, is_production_environment, load_keyring
from .roles import WorkspacePermissionError, ensure_permission, parse_workspace_roles

#: Default lifetime of an interactive Workspace session (15 minutes).
DEFAULT_SESSION_TTL_SECONDS = 900
#: Hard upper bound for any session lifetime (8 hours), enforced for both env and explicit overrides.
MAX_SESSION_TTL_SECONDS = 8 * 60 * 60
#: Optional operator override; values that are not a positive integer use the default and values
#: above :data:`MAX_SESSION_TTL_SECONDS` are clamped.
SESSION_TTL_ENV = "SOWSPRINT_WORKSPACE_SESSION_TTL_SECONDS"
#: Shared SQLite session store.  When set, sessions survive restarts and are shared across processes.
SESSION_DB_ENV = "SOWSPRINT_WORKSPACE_SESSION_DB"


class WorkspaceSessionError(WorkspacePermissionError):
    """Base class for session-bound authorization failures."""


class WorkspaceSessionRequiredError(WorkspaceSessionError):
    """A real Workspace write arrived without a server-issued session token."""


class WorkspaceSessionInvalidError(WorkspaceSessionError):
    """The presented token is unknown, tampered with, or no longer valid."""


class WorkspaceSessionExpiredError(WorkspaceSessionInvalidError):
    """The session token expired; the user must sign in again."""


class WorkspaceSessionRoleChangedError(WorkspaceSessionInvalidError):
    """The trusted account's roles changed after the session was issued."""


class WorkspaceSessionIdentityMismatchError(WorkspaceSessionInvalidError):
    """The caller supplied an actor identity different from the session's principal."""


class WorkspaceSessionConfigurationError(WorkspaceSessionError):
    """A required production session store or shared proof key is missing or invalid."""


@dataclass(frozen=True)
class WorkspacePrincipal:
    """The authenticated identity and trusted roles bound to a live session.

    ``session_id`` is a public, non-secret identifier recorded in the decision ledger together with
    ``auth_method="session"``.  The bearer token itself is never stored on this object.
    """

    username: str
    roles: str
    session_id: str
    issued_at: float
    expires_at: float
    auth_source: str = ""

    @property
    def role_names(self) -> tuple[str, ...]:
        return tuple(sorted(role.value for role in parse_workspace_roles(self.roles)))

    def is_expired(self, *, now: float | None = None) -> bool:
        return (time.time() if now is None else now) >= self.expires_at

    def ensure(self, permission: object, *, action: str) -> None:
        ensure_permission(self.roles, permission, action=action)  # type: ignore[arg-type]


@dataclass(frozen=True)
class IssuedWorkspaceSession:
    """Result of issuing a session.  ``token`` is secret; ``repr`` never shows it."""

    principal: WorkspacePrincipal
    token: str = field(repr=False)


@dataclass(frozen=True)
class _SessionRecord:
    username: str
    roles: str
    session_id: str
    issued_at: float
    expires_at: float
    auth_source: str = ""


def _token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _bounded_ttl(seconds: object) -> float:
    """Validate and clamp a session lifetime to the documented hard upper bound.

    Issue #454 (L-3): NaN, infinity, zero, negative, boolean and non-numeric values are refused
    for every in-memory and persistent construction/issue path.  A NaN expiry would otherwise
    never compare as expired and produce a non-expiring session; non-finite values are never
    clamped into a valid lifetime.
    """
    if isinstance(seconds, bool):
        raise ValueError("the Workspace session lifetime must be a finite positive number")
    try:
        lifetime = float(seconds)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(
            "the Workspace session lifetime must be a finite positive number"
        ) from exc
    if not math.isfinite(lifetime):
        raise ValueError("the Workspace session lifetime must be a finite positive number")
    if lifetime <= 0:
        raise ValueError("the Workspace session lifetime must be positive")
    return min(lifetime, float(MAX_SESSION_TTL_SECONDS))


def _ttl_from_env() -> float:
    raw = (os.environ.get(SESSION_TTL_ENV) or "").strip()
    if raw:
        try:
            value = int(raw)
        except ValueError:
            value = 0
        if value > 0:
            return _bounded_ttl(value)
    return float(DEFAULT_SESSION_TTL_SECONDS)


class WorkspaceSessionStore:
    """Thread-safe store of short-lived authenticated Workspace sessions.

    The default development/test store is in-memory.  Setting ``path`` (or
    ``SOWSPRINT_WORKSPACE_SESSION_DB``) uses a SQLite store shared by every process that points at
    the same file, so sessions survive restarts and replicas.  Only SHA-256 token digests are
    persisted; the bearer token itself is never stored by the server.
    """

    def __init__(
        self,
        *,
        ttl_seconds: float | None = None,
        clock: object | None = None,
        path: str | Path | None = None,
    ) -> None:
        configured = ttl_seconds if ttl_seconds is not None else _ttl_from_env()
        self.ttl_seconds = _bounded_ttl(configured)
        self._clock = clock or time.time
        self._sessions: dict[str, _SessionRecord] = {}
        self._lock = threading.Lock()
        env_path = (os.environ.get(SESSION_DB_ENV) or "").strip()
        if path is not None:
            resolved = str(path).strip()
        else:
            resolved = env_path
        self.path: Path | None = Path(resolved) if resolved else None
        if is_production_environment():
            if self.path is None:
                raise WorkspaceSessionConfigurationError(
                    "production requires the shared Workspace session store; set "
                    f"{SESSION_DB_ENV} to a SQLite file visible to every process. Refusing to use "
                    "an in-memory session store."
                )
            try:
                load_keyring()
            except AuthKeyConfigurationError as exc:
                raise WorkspaceSessionConfigurationError(
                    "production requires a shared Workspace session proof key: " + str(exc)
                ) from exc
        if self.path is not None:
            self._init_persistent()

    # -- storage backends ---------------------------------------------------------------
    def _now(self) -> float:
        return float(self._clock())  # type: ignore[operator]

    @property
    def persistent(self) -> bool:
        return self.path is not None

    @contextmanager
    def _connection(self):
        assert self.path is not None
        connection = sqlite3.connect(self.path, timeout=5.0)
        try:
            connection.execute("PRAGMA busy_timeout = 5000")
            yield connection
        finally:
            connection.close()

    @contextmanager
    def _transaction(self):
        with self._connection() as connection:
            try:
                yield connection
                connection.commit()
            except BaseException:
                connection.rollback()
                raise

    def _init_persistent(self) -> None:
        assert self.path is not None
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with self._transaction() as connection:
                connection.execute(
                    "CREATE TABLE IF NOT EXISTS workspace_sessions ("
                    "token_digest TEXT PRIMARY KEY, username TEXT NOT NULL, roles TEXT NOT NULL, "
                    "session_id TEXT NOT NULL, issued_at REAL NOT NULL, expires_at REAL NOT NULL, "
                    "auth_source TEXT NOT NULL DEFAULT '')"
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS workspace_sessions_username "
                    "ON workspace_sessions (username)"
                )
        except sqlite3.Error as exc:
            raise WorkspaceSessionConfigurationError(
                "the shared Workspace session store could not be initialised"
            ) from exc
        with suppress(OSError):  # database holds token digests; keep it private if POSIX modes exist
            self.path.chmod(0o600)

    def _get_locked(self, digest: str) -> _SessionRecord | None:
        if self.path is None:
            return self._sessions.get(digest)
        try:
            with self._connection() as connection:
                row = connection.execute(
                    "SELECT username, roles, session_id, issued_at, expires_at, auth_source "
                    "FROM workspace_sessions WHERE token_digest = ?",
                    (digest,),
                ).fetchone()
        except sqlite3.Error as exc:
            raise WorkspaceSessionError(
                "the shared Workspace session store is unavailable; no session was validated"
            ) from exc
        if row is None:
            return None
        return _SessionRecord(
            username=str(row[0]),
            roles=str(row[1]),
            session_id=str(row[2]),
            issued_at=float(row[3]),
            expires_at=float(row[4]),
            auth_source=str(row[5] or ""),
        )

    def _store_locked(self, digest: str, record: _SessionRecord) -> None:
        if self.path is None:
            self._sessions[digest] = record
            return
        try:
            with self._transaction() as connection:
                connection.execute(
                    "INSERT INTO workspace_sessions (token_digest, username, roles, session_id, "
                    "issued_at, expires_at, auth_source) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        digest,
                        record.username,
                        record.roles,
                        record.session_id,
                        record.issued_at,
                        record.expires_at,
                        record.auth_source,
                    ),
                )
        except sqlite3.Error as exc:
            raise WorkspaceSessionError(
                "the shared Workspace session store could not issue a session"
            ) from exc

    def _remove_locked(self, digest: str) -> bool:
        if self.path is None:
            return self._sessions.pop(digest, None) is not None
        try:
            with self._transaction() as connection:
                cursor = connection.execute(
                    "DELETE FROM workspace_sessions WHERE token_digest = ?", (digest,)
                )
                return cursor.rowcount > 0
        except sqlite3.Error as exc:
            raise WorkspaceSessionError(
                "the shared Workspace session store could not revoke the session"
            ) from exc

    def _remove_user_locked(self, username: str) -> int:
        if self.path is None:
            keys = [key for key, record in self._sessions.items() if record.username == username]
            for key in keys:
                self._sessions.pop(key, None)
            return len(keys)
        try:
            with self._transaction() as connection:
                cursor = connection.execute(
                    "DELETE FROM workspace_sessions WHERE username = ?", (username,)
                )
                return int(cursor.rowcount or 0)
        except sqlite3.Error as exc:
            raise WorkspaceSessionError(
                "the shared Workspace session store could not revoke the user's sessions"
            ) from exc

    def _remove_session_locked(self, session_id: str) -> int:
        if self.path is None:
            keys = [key for key, record in self._sessions.items() if record.session_id == session_id]
            for key in keys:
                self._sessions.pop(key, None)
            return len(keys)
        try:
            with self._transaction() as connection:
                cursor = connection.execute(
                    "DELETE FROM workspace_sessions WHERE session_id = ?", (session_id,)
                )
                return int(cursor.rowcount or 0)
        except sqlite3.Error as exc:
            raise WorkspaceSessionError(
                "the shared Workspace session store could not revoke the session"
            ) from exc

    def _clear_locked(self) -> int:
        if self.path is None:
            count = len(self._sessions)
            self._sessions.clear()
            return count
        try:
            with self._transaction() as connection:
                cursor = connection.execute("DELETE FROM workspace_sessions")
                return int(cursor.rowcount or 0)
        except sqlite3.Error as exc:
            raise WorkspaceSessionError(
                "the shared Workspace session store could not be cleared"
            ) from exc

    def _purge_locked(self, now: float) -> None:
        if self.path is None:
            expired = [key for key, record in self._sessions.items() if now >= record.expires_at]
            for key in expired:
                self._sessions.pop(key, None)
            return
        try:
            with self._transaction() as connection:
                connection.execute(
                    "DELETE FROM workspace_sessions WHERE expires_at <= ?", (float(now),)
                )
        except sqlite3.Error as exc:
            raise WorkspaceSessionError(
                "the shared Workspace session store could not purge expired sessions"
            ) from exc

    def _count_locked(self) -> int:
        if self.path is None:
            return len(self._sessions)
        try:
            with self._connection() as connection:
                row = connection.execute("SELECT COUNT(*) FROM workspace_sessions").fetchone()
        except sqlite3.Error as exc:
            raise WorkspaceSessionError(
                "the shared Workspace session store could not be read"
            ) from exc
        return int(row[0]) if row is not None else 0

    @staticmethod
    def _require_context(auth_context: ServerAuthContext, *, action: str) -> None:
        if auth_context is None or not auth_context.configured or auth_context.error:
            detail = getattr(auth_context, "error", "") or "the account store is not configured"
            raise TrustedAuthContextError(
                f"A trusted server-side account context is required to {action} "
                f"({detail}). No session was issued and no action was authorised."
            )

    # -- public API ---------------------------------------------------------------------
    def issue(
        self,
        username: str,
        auth_context: ServerAuthContext,
        *,
        ttl_seconds: float | None = None,
    ) -> IssuedWorkspaceSession:
        """Issue a session for an already-authenticated ``username``.

        The UI calls this only after :class:`sowsprint.security.Authenticator` accepted the
        password.  The account must exist in the trusted server-side store; its roles are read from
        that store and are the only roles the session will ever carry.  The lifetime is bounded by
        :data:`MAX_SESSION_TTL_SECONDS`.
        """
        target = (username or "").strip()
        if not target:
            raise WorkspaceSessionInvalidError("A Workspace session needs an authenticated username.")
        self._require_context(auth_context, action="issue a Workspace session")
        roles = auth_context.roles_for(target)
        if roles is None:
            raise WorkspaceSessionInvalidError(
                "The authenticated account is not present in the trusted server-side account store."
            )
        lifetime = _bounded_ttl(ttl_seconds if ttl_seconds is not None else self.ttl_seconds)
        now = self._now()
        token = secrets.token_urlsafe(32)
        session_id = secrets.token_hex(8)
        record = _SessionRecord(
            username=target,
            roles=roles,
            session_id=session_id,
            issued_at=now,
            expires_at=now + lifetime,
            auth_source=auth_context.source,
        )
        principal = WorkspacePrincipal(
            username=target,
            roles=roles,
            session_id=session_id,
            issued_at=record.issued_at,
            expires_at=record.expires_at,
            auth_source=record.auth_source,
        )
        with self._lock:
            self._purge_locked(now)
            self._store_locked(_token_digest(token), record)
        return IssuedWorkspaceSession(token=token, principal=principal)

    def validate(self, token: str, auth_context: ServerAuthContext) -> WorkspacePrincipal:
        """Validate a presented token and re-resolve its roles from the trusted store."""
        candidate = (token or "").strip()
        if not candidate:
            raise WorkspaceSessionRequiredError(
                "A server-issued Workspace session is required for this action."
            )
        self._require_context(auth_context, action="validate a Workspace session")
        digest = _token_digest(candidate)
        now = self._now()
        with self._lock:
            record = self._get_locked(digest)
            if record is None:
                raise WorkspaceSessionInvalidError(
                    "The Workspace session is unknown or has been revoked. Sign in again."
                )
            if now >= record.expires_at:
                self._remove_locked(digest)
                raise WorkspaceSessionExpiredError(
                    "The Workspace session has expired. Sign in again to continue."
                )
            trusted_roles = auth_context.roles_for(record.username)
            if trusted_roles is None:
                self._remove_locked(digest)
                raise WorkspaceSessionRoleChangedError(
                    "The signed-in account is no longer present in the trusted account store. "
                    "Sign in again."
                )
            if parse_workspace_roles(trusted_roles) != parse_workspace_roles(record.roles):
                self._remove_locked(digest)
                raise WorkspaceSessionRoleChangedError(
                    "The account's Workspace roles changed after this session was issued. "
                    "Sign in again."
                )
            return WorkspacePrincipal(
                username=record.username,
                roles=record.roles,
                session_id=record.session_id,
                issued_at=record.issued_at,
                expires_at=record.expires_at,
                auth_source=record.auth_source,
            )

    def revoke(self, token: str) -> bool:
        """Revoke one bearer token.  The raw token is never stored, only matched by digest."""
        candidate = (token or "").strip()
        if not candidate:
            return False
        with self._lock:
            return self._remove_locked(_token_digest(candidate))

    def revoke_user(self, username: str) -> int:
        target = (username or "").strip()
        if not target:
            return 0
        with self._lock:
            return self._remove_user_locked(target)

    def revoke_session(self, session_id: str) -> int:
        """Revoke by the public audit ``session_id`` (the admin CLI cannot know raw tokens)."""
        target = (session_id or "").strip()
        if not target:
            return 0
        with self._lock:
            return self._remove_session_locked(target)

    def revoke_all(self) -> int:
        with self._lock:
            return self._clear_locked()

    def clear(self) -> None:
        with self._lock:
            self._clear_locked()

    @property
    def active_count(self) -> int:
        now = self._now()
        with self._lock:
            self._purge_locked(now)
            return self._count_locked()

    def describe(self) -> dict[str, object]:
        """Secret-free status for diagnostics and the admin CLI."""
        return {
            "persistent": self.persistent,
            "path": str(self.path) if self.path is not None else "",
            "ttl_seconds": self.ttl_seconds,
            "max_ttl_seconds": float(MAX_SESSION_TTL_SECONDS),
            "active_count": self.active_count,
        }


def revoke_session_store(
    path: str | Path,
    *,
    username: str = "",
    session_id: str = "",
    revoke_all: bool = False,
) -> int:
    """Revoke sessions directly in a persistent session store (Issue #454 L-1).

    This is the DB-only administrative revocation path used by
    ``scripts/workspace_auth_admin.py revoke-*``.  It intentionally does **not** construct a
    :class:`WorkspaceSessionStore`, because that store requires the shared proof key in production
    and revocation neither signs nor verifies anything.  It only deletes session rows (token
    digests) and therefore cannot grant access or weaken authentication; sign-in and writes still
    require the production session store and proof key.  The raw bearer token is never read or
    printed.
    """
    text = str(path or "").strip()
    if not text:
        raise WorkspaceSessionConfigurationError("no session store path was provided")
    target = Path(text)
    if not target.exists():
        raise WorkspaceSessionConfigurationError(
            f"the session store does not exist at {target}"
        )
    criteria = int(bool(username)) + int(bool(session_id)) + int(bool(revoke_all))
    if criteria != 1:
        raise ValueError(
            "revocation needs exactly one of a username, a session id, or revoke_all"
        )
    try:
        connection = sqlite3.connect(target, timeout=5.0)
    except sqlite3.Error as exc:
        raise WorkspaceSessionError(
            "the shared Workspace session store could not be opened for revocation"
        ) from exc
    try:
        connection.execute("PRAGMA busy_timeout = 5000")
        exists = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'workspace_sessions'"
        ).fetchone()
        if exists is None:
            raise WorkspaceSessionConfigurationError(
                f"the session store at {target} has no workspace_sessions table"
            )
        with connection:
            if revoke_all:
                cursor = connection.execute("DELETE FROM workspace_sessions")
            elif username:
                cursor = connection.execute(
                    "DELETE FROM workspace_sessions WHERE username = ?", (username,)
                )
            else:
                cursor = connection.execute(
                    "DELETE FROM workspace_sessions WHERE session_id = ?", (session_id,)
                )
            count = int(cursor.rowcount or 0)
        return count
    except sqlite3.Error as exc:
        raise WorkspaceSessionError(
            "the shared Workspace session store could not revoke the session(s)"
        ) from exc
    finally:
        connection.close()


_DEFAULT_STORE: WorkspaceSessionStore | None = None
_DEFAULT_STORE_LOCK = threading.Lock()


def default_session_store() -> WorkspaceSessionStore:
    """The process-wide store used by the running Workspace Streamlit app."""
    global _DEFAULT_STORE
    with _DEFAULT_STORE_LOCK:
        if _DEFAULT_STORE is None:
            _DEFAULT_STORE = WorkspaceSessionStore()
        return _DEFAULT_STORE


def reset_default_session_store() -> WorkspaceSessionStore:
    """Replace the process-wide store (test/diagnostic use only)."""
    global _DEFAULT_STORE
    with _DEFAULT_STORE_LOCK:
        _DEFAULT_STORE = WorkspaceSessionStore()
        return _DEFAULT_STORE


__all__ = [
    "DEFAULT_SESSION_TTL_SECONDS",
    "MAX_SESSION_TTL_SECONDS",
    "SESSION_DB_ENV",
    "SESSION_TTL_ENV",
    "IssuedWorkspaceSession",
    "WorkspacePrincipal",
    "WorkspaceSessionConfigurationError",
    "WorkspaceSessionError",
    "WorkspaceSessionExpiredError",
    "WorkspaceSessionIdentityMismatchError",
    "WorkspaceSessionInvalidError",
    "WorkspaceSessionRequiredError",
    "WorkspaceSessionRoleChangedError",
    "WorkspaceSessionStore",
    "default_session_store",
    "reset_default_session_store",
    "revoke_session_store",
]
