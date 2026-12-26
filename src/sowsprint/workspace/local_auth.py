"""Local-only account for the isolated synthetic Workspace (Phase 5.15C).

The running demonstration needs a *local* human identity for browser automation and for the owner to look
at the synthetic screens.  It uses the existing ``SOWSPRINT_AUTH_USERS`` / :class:`sowsprint.security.
Authenticator` mechanism; nothing new is invented here.  The generated password is written only to a
local, permission-restricted file inside the isolated workspace directory and is never printed by the
setup/launch/screenshot scripts, included in screenshots, or recorded in the report.
"""

from __future__ import annotations

import contextlib
import json
import os
import secrets
from pathlib import Path

from ..security.auth import hash_password

DEFAULT_LOCAL_USERNAME = "synthetic-reviewer"
DEFAULT_DISPLAY_NAME = "Synthetic Reviewer — SYNTHETIC TEST STATE"
DEFAULT_ROLE = "approver"
#: The personal owner account for the Phase 5.16D demo.  A single account may hold several
#: Workspace roles; these are the demo roles the owner asked for (D3).  The password is only ever
#: written to the mode-600 local credentials file.
DEFAULT_OWNER_USERNAME = "sergey"
DEFAULT_OWNER_DISPLAY_NAME = "Sergey — Workspace Owner (personal account)"
DEFAULT_OWNER_ROLE = "viewer,reviewer,approver,provisioning_authorizer"


def _write_private(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(payload)
    with contextlib.suppress(OSError):  # pragma: no cover - file systems without POSIX modes
        path.chmod(0o600)


def create_local_account(
    credentials_path: str | Path,
    users_path: str | Path,
    *,
    username: str = DEFAULT_LOCAL_USERNAME,
    display_name: str = DEFAULT_DISPLAY_NAME,
    role: str = DEFAULT_ROLE,
) -> dict[str, str]:
    """Create (or reuse) the local synthetic account.

    Returns public metadata only: username, role, and the two file paths.  The password lives solely in
    the restricted credentials file.
    """
    credentials = Path(credentials_path)
    users = Path(users_path)
    password = ""
    if credentials.exists():
        try:
            stored = json.loads(credentials.read_text(encoding="utf-8"))
            if stored.get("username") == username and stored.get("password"):
                password = str(stored["password"])
        except (ValueError, OSError):
            password = ""
    if not password:
        password = secrets.token_urlsafe(18)
    entry = {
        "username": username,
        "display_name": display_name,
        "role": role,
        "password_hash": hash_password(password),
    }
    _write_private(
        credentials,
        json.dumps(
            {
                "username": username,
                "password": password,
                "display_name": display_name,
                "role": role,
                "note": "Local-only SYNTHETIC TEST STATE account; never commit or share.",
            },
            indent=2,
        )
        + "\n",
    )
    _write_private(users, json.dumps([entry], indent=2) + "\n")
    return {
        "username": username,
        "display_name": display_name,
        "role": role,
        "credentials_path": str(credentials),
        "users_path": str(users),
    }


def create_owner_account(
    credentials_path: str | Path,
    users_path: str | Path,
    *,
    username: str = DEFAULT_OWNER_USERNAME,
    display_name: str = DEFAULT_OWNER_DISPLAY_NAME,
    role: str = DEFAULT_OWNER_ROLE,
) -> dict[str, str]:
    """Create (or reuse) the personal owner account.  Public metadata only is returned."""
    return create_local_account(
        credentials_path,
        users_path,
        username=username,
        display_name=display_name,
        role=role,
    )


def create_local_accounts(
    credentials_path: str | Path,
    users_path: str | Path,
    accounts: list[dict[str, str]],
) -> list[dict[str, str]]:
    """Create several local-only accounts (used by mode/RBAC browser tests).

    The credentials file keeps its Phase 5.15C single-account shape for the first account and adds an
    ``accounts`` array with every account, so existing readers and the new multi-account tests can
    share one permission-restricted file.  Passwords are never printed.
    """
    if not accounts:
        raise ValueError("at least one local account is required")
    credentials = Path(credentials_path)
    users = Path(users_path)
    existing: dict[str, dict[str, str]] = {}
    if credentials.exists():
        try:
            stored = json.loads(credentials.read_text(encoding="utf-8"))
            for item in stored.get("accounts") or []:
                if isinstance(item, dict) and item.get("username"):
                    existing[str(item["username"])] = dict(item)
        except (ValueError, OSError):
            existing = {}
    records: list[dict[str, str]] = []
    users_entries: list[dict[str, str]] = []
    for spec in accounts:
        username = str(spec.get("username") or "").strip()
        if not username:
            raise ValueError("each local account needs a username")
        password = str((existing.get(username) or {}).get("password") or "")
        if not password:
            password = secrets.token_urlsafe(18)
        display_name = str(spec.get("display_name") or username)
        role = str(spec.get("role") or DEFAULT_ROLE)
        records.append(
            {
                "username": username,
                "password": password,
                "display_name": display_name,
                "role": role,
            }
        )
        users_entries.append(
            {
                "username": username,
                "display_name": display_name,
                "role": role,
                "password_hash": hash_password(password),
            }
        )
    first = records[0]
    _write_private(
        credentials,
        json.dumps(
            {
                "username": first["username"],
                "password": first["password"],
                "display_name": first["display_name"],
                "role": first["role"],
                "accounts": records,
                "note": "Local-only Workspace account(s); never commit or share.",
            },
            indent=2,
        )
        + "\n",
    )
    _write_private(users, json.dumps(users_entries, indent=2) + "\n")
    return [
        {
            "username": record["username"],
            "display_name": record["display_name"],
            "role": record["role"],
            "credentials_path": str(credentials),
            "users_path": str(users),
        }
        for record in records
    ]


def load_local_accounts(credentials_path: str | Path) -> list[dict[str, str]]:
    """Read the credentials for browser automation.  Never log the returned passwords."""
    payload = json.loads(Path(credentials_path).read_text(encoding="utf-8"))
    accounts = payload.get("accounts") if isinstance(payload.get("accounts"), list) else []
    if accounts:
        result = []
        for item in accounts:
            if not isinstance(item, dict):
                continue
            if not str(item.get("username") or "").strip() or not str(item.get("password") or "").strip():
                continue
            result.append(
                {key: str(value) for key, value in item.items() if key != "accounts"}
            )
        if result:
            return result
    return [load_local_account(credentials_path)]


def load_local_account(credentials_path: str | Path) -> dict[str, str]:
    """Read the local credentials for browser automation.  Never log the returned password."""
    payload = json.loads(Path(credentials_path).read_text(encoding="utf-8"))
    for key in ("username", "password"):
        if not str(payload.get(key) or "").strip():
            raise ValueError(f"local credentials file is missing {key}")
    return {key: str(value) for key, value in payload.items()}


def local_user_entries(users_path: str | Path) -> list[dict]:
    payload = json.loads(Path(users_path).read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError("the local users file must contain a JSON array")
    return [entry for entry in payload if isinstance(entry, dict) and entry.get("username")]


def merge_auth_users(existing_raw: str, local_entries: list[dict]) -> str:
    """Merge the local account into the existing JSON ``SOWSPRINT_AUTH_USERS`` configuration.

    The existing accounts (including their password hashes) are kept in memory only; nothing is printed
    or written back.  A non-JSON legacy configuration is not guessed at: the local account is used on
    its own and the caller can point the operator at the restriction.
    """
    entries: list[dict] = []
    raw = (existing_raw or "").strip()
    if raw:
        try:
            parsed = json.loads(raw)
        except ValueError as exc:
            raise ValueError("SOWSPRINT_AUTH_USERS is not JSON; cannot merge the local account") from exc
        if not isinstance(parsed, list):
            raise ValueError("SOWSPRINT_AUTH_USERS must be a JSON array")
        entries = [entry for entry in parsed if isinstance(entry, dict) and entry.get("username")]
    local_usernames = {str(entry.get("username")) for entry in local_entries}
    merged = [entry for entry in entries if str(entry.get("username")) not in local_usernames]
    merged.extend(local_entries)
    return json.dumps(merged, separators=(",", ":"))
