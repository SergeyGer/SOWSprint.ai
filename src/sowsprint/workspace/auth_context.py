"""Trusted server-side authentication context for Workspace write actions (Phase 5.17F).

Phase 5.17F P1: the Workspace service must not trust an ``actor_role`` string supplied by a caller
on its own.  Permissions for a write action are derived from the **server-side authenticated account
configuration** (``SOWSPRINT_AUTH_USERS`` / the existing :class:`sowsprint.security.Authenticator`
store) and bound to the authenticated user identity.  A caller-supplied role claim may only be a
subset of the account's trusted roles; a forged or mismatched claim (for example a Viewer claiming
``approver`` or an Approver claiming ``provisioning_authorizer``) is rejected.

Compatibility rules and fail-closed boundaries
----------------------------------------------
* A configured trusted account store is always authoritative.  Unknown identities and claimed roles
  the account does not hold are rejected; the service uses the trusted roles for the permission
  check and records the trusted role string.
* A non-synthetic (real) Workspace contour **requires** a configured trusted context for approval,
  rejection, clarification answers and provisioning confirmation.  Without one those writes fail
  closed with a clear message.
* Synthetic test fixtures keep their historical local demonstration behaviour when no trusted store
  exists (the caller's explicit test role is used).  The independent follow-up acceptance tests
  approve a synthetic fixture with ``actor_role="approver"``, so that documented fallback stays.
* A synthetic contour that *does* have a configured trusted store is also bound to it: forged
  claims and unknown identities are rejected there too.

This module never reads, stores or prints a password or password hash.  It keeps only the public
username, display name and role string.  The residual limitation (the service API itself cannot
prove that a direct caller holds a live interactive session; only the UI session and the account
store are bound here) is tracked in the separate authorization task documented in
``docs/fin-509/phase5.17f-authorization-task.md``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from ..config import get_settings
from .roles import WorkspacePermissionError


class TrustedAuthContextError(WorkspacePermissionError):
    """A write was refused because the trusted server-side identity context is missing."""


class TrustedRoleClaimError(WorkspacePermissionError):
    """The caller-supplied role claim exceeds the trusted server-side account roles."""


@dataclass(frozen=True)
class TrustedAccount:
    """Public, secret-free view of one server-side account."""

    username: str
    display_name: str = ""
    roles: str = ""


@dataclass(frozen=True)
class ServerAuthContext:
    """Roles resolved from the server-side account store, bound to a username."""

    accounts: tuple[TrustedAccount, ...] = ()
    configured: bool = False
    source: str = ""
    error: str = ""

    @property
    def known_usernames(self) -> tuple[str, ...]:
        return tuple(account.username for account in self.accounts)

    def roles_for(self, username: str) -> str | None:
        """Return the trusted role string for ``username`` or ``None`` when unknown."""
        target = (username or "").strip()
        if not target or not self.configured or self.error:
            return None
        for account in self.accounts:
            if account.username == target:
                return account.roles
        return None

    @classmethod
    def from_raw_users(
        cls, raw: str, *, source: str = "SOWSPRINT_AUTH_USERS", enabled: bool = True
    ) -> ServerAuthContext:
        """Parse the existing ``SOWSPRINT_AUTH_USERS`` JSON account configuration."""
        text = (raw or "").strip()
        if not text:
            return cls(configured=False, source=source, error="no server-side account store configured")
        if not enabled:
            return cls(
                configured=False,
                source=source,
                error="authentication is disabled, so no trusted identity context exists",
            )
        if not text.startswith("["):
            return cls(
                configured=True,
                source=source,
                error="the server-side account store is not the supported JSON array form",
            )
        try:
            payload = json.loads(text)
        except ValueError:
            return cls(
                configured=True,
                source=source,
                error="the server-side account store is not valid JSON",
            )
        if not isinstance(payload, list):
            return cls(
                configured=True,
                source=source,
                error="the server-side account store must be a JSON array",
            )
        accounts: list[TrustedAccount] = []
        seen: set[str] = set()
        duplicates: list[str] = []
        for entry in payload:
            if not isinstance(entry, dict):
                continue
            username = str(entry.get("username") or "").strip()
            if not username:
                continue
            if username in seen and username not in duplicates:
                duplicates.append(username)
            seen.add(username)
            accounts.append(
                TrustedAccount(
                    username=username,
                    display_name=str(entry.get("display_name") or ""),
                    roles=str(entry.get("role") or ""),
                )
            )
        if duplicates:
            # F-5: fail closed on a malformed duplicate-username store instead of resolving the
            # first role while a different parser resolves the last password entry.
            return cls(
                accounts=(),
                configured=True,
                source=source,
                error=(
                    "SOWSPRINT_AUTH_USERS contains duplicate username(s): "
                    + ", ".join(sorted(duplicates))
                ),
            )
        return cls(accounts=tuple(accounts), configured=True, source=source)

    @classmethod
    def from_settings(cls) -> ServerAuthContext:
        settings = get_settings()
        return cls.from_raw_users(
            str(settings.auth_users or ""),
            source="SOWSPRINT_AUTH_USERS",
            enabled=bool(settings.auth_enabled),
        )

    @classmethod
    def from_accounts(
        cls, accounts: list[tuple[str, str]] | tuple[tuple[str, str], ...], *, source: str = "test"
    ) -> ServerAuthContext:
        """Build a context explicitly (used by tests and injectable server wiring)."""
        normalized = [
            TrustedAccount(username=str(username).strip(), roles=str(roles))
            for username, roles in accounts
        ]
        seen: set[str] = set()
        duplicates: list[str] = []
        for account in normalized:
            if account.username in seen and account.username not in duplicates:
                duplicates.append(account.username)
            seen.add(account.username)
        if duplicates:
            return cls(
                accounts=(),
                configured=True,
                source=source,
                error=(
                    "the trusted account store contains duplicate username(s): "
                    + ", ".join(sorted(duplicates))
                ),
            )
        return cls(accounts=tuple(normalized), configured=True, source=source)


__all__ = [
    "ServerAuthContext",
    "TrustedAccount",
    "TrustedAuthContextError",
    "TrustedRoleClaimError",
]
