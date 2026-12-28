"""Server-issued, session-bound Workspace principals (Issue #449).

Phase 5.17F bound Workspace writes to a trusted *account* resolved from
``SOWSPRINT_AUTH_USERS``, but the service still accepted an ``actor_id`` string supplied by the
caller.  A direct Python caller who knew an Approver's username could invoke the service without
proving that a live, authenticated interactive session existed.

This module closes that gap with a normal server-side session credential:

* on a successful password sign-in the Workspace asks :class:`WorkspaceSessionStore` to issue a
  short-lived, random bearer token; only the SHA-256 digest of the token is kept in memory, together
  with the username, the trusted role string read from the server-side account store, a public
  session id for the audit ledger, and an absolute expiry;
* every Workspace write presents that token.  The service validates it against the trusted account
  store and uses the **session's** username and roles, never a caller-supplied username/role claim;
* a role change in the account store invalidates an already issued session (role downgrade or
  upgrade requires a fresh sign-in), and an expired/unknown/tampered token or an account removed
  from the store is rejected;
* the token is never printed, logged or written to the decision ledger.  The ledger stores only the
  public session id and the fact that the write was authorised by a session.

The store is deliberately process-local.  A multi-replica deployment would need a shared server-side
session store (or signed tokens with a shared key); this single-process deployment fails closed
because a token issued by another process is simply unknown here.  The residual limitations are
documented in ``docs/fin-509/phase5.19-issue449-auth.md``.
"""

from __future__ import annotations

import hashlib
import os
import secrets
import threading
import time
from dataclasses import dataclass, field

from .auth_context import ServerAuthContext, TrustedAuthContextError
from .roles import WorkspacePermissionError, ensure_permission, parse_workspace_roles

#: Default lifetime of an interactive Workspace session (15 minutes).
DEFAULT_SESSION_TTL_SECONDS = 900
#: Optional operator override; values that are not a positive integer use the default.
SESSION_TTL_ENV = "SOWSPRINT_WORKSPACE_SESSION_TTL_SECONDS"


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


def _ttl_from_env() -> int:
    raw = (os.environ.get(SESSION_TTL_ENV) or "").strip()
    if raw:
        try:
            value = int(raw)
        except ValueError:
            value = 0
        if value > 0:
            return value
    return DEFAULT_SESSION_TTL_SECONDS


class WorkspaceSessionStore:
    """Thread-safe in-memory store of short-lived authenticated Workspace sessions."""

    def __init__(
        self,
        *,
        ttl_seconds: float | None = None,
        clock: object | None = None,
    ) -> None:
        self.ttl_seconds = float(ttl_seconds if ttl_seconds is not None else _ttl_from_env())
        if self.ttl_seconds <= 0:
            raise ValueError("the Workspace session lifetime must be positive")
        self._clock = clock or time.time
        self._sessions: dict[str, _SessionRecord] = {}
        self._lock = threading.Lock()

    def _now(self) -> float:
        return float(self._clock())  # type: ignore[operator]

    def _purge_locked(self, now: float) -> None:
        expired = [key for key, record in self._sessions.items() if now >= record.expires_at]
        for key in expired:
            self._sessions.pop(key, None)

    @staticmethod
    def _require_context(auth_context: ServerAuthContext, *, action: str) -> None:
        if auth_context is None or not auth_context.configured or auth_context.error:
            detail = getattr(auth_context, "error", "") or "the account store is not configured"
            raise TrustedAuthContextError(
                f"A trusted server-side account context is required to {action} "
                f"({detail}). No session was issued and no action was authorised."
            )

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
        that store and are the only roles the session will ever carry.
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
        lifetime = float(ttl_seconds if ttl_seconds is not None else self.ttl_seconds)
        if lifetime <= 0:
            raise ValueError("the Workspace session lifetime must be positive")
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
            self._sessions[_token_digest(token)] = record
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
            record = self._sessions.get(digest)
            if record is None:
                raise WorkspaceSessionInvalidError(
                    "The Workspace session is unknown or has been revoked. Sign in again."
                )
            if now >= record.expires_at:
                self._sessions.pop(digest, None)
                raise WorkspaceSessionExpiredError(
                    "The Workspace session has expired. Sign in again to continue."
                )
            trusted_roles = auth_context.roles_for(record.username)
            if trusted_roles is None:
                self._sessions.pop(digest, None)
                raise WorkspaceSessionRoleChangedError(
                    "The signed-in account is no longer present in the trusted account store. "
                    "Sign in again."
                )
            if parse_workspace_roles(trusted_roles) != parse_workspace_roles(record.roles):
                self._sessions.pop(digest, None)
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
        candidate = (token or "").strip()
        if not candidate:
            return False
        with self._lock:
            return self._sessions.pop(_token_digest(candidate), None) is not None

    def revoke_user(self, username: str) -> int:
        target = (username or "").strip()
        if not target:
            return 0
        with self._lock:
            keys = [key for key, record in self._sessions.items() if record.username == target]
            for key in keys:
                self._sessions.pop(key, None)
        return len(keys)

    def clear(self) -> None:
        with self._lock:
            self._sessions.clear()

    @property
    def active_count(self) -> int:
        now = self._now()
        with self._lock:
            self._purge_locked(now)
            return len(self._sessions)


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
    "SESSION_TTL_ENV",
    "IssuedWorkspaceSession",
    "WorkspacePrincipal",
    "WorkspaceSessionError",
    "WorkspaceSessionExpiredError",
    "WorkspaceSessionIdentityMismatchError",
    "WorkspaceSessionInvalidError",
    "WorkspaceSessionRequiredError",
    "WorkspaceSessionRoleChangedError",
    "WorkspaceSessionStore",
    "default_session_store",
    "reset_default_session_store",
]
