#!/usr/bin/env python
"""Offline administration for Workspace auth sessions and signing keys (Issue #451).

This CLI is local-only and never calls an external service.  It manages the server-side session
store (revocation) and the shared proof-key keyring (rotation/retirement).  It prints fingerprints,
counts, paths and status only — never a secret, bearer token, password or HMAC key.

Examples::

    .venv/bin/python scripts/workspace_auth_admin.py status
    .venv/bin/python scripts/workspace_auth_admin.py status --json
    .venv/bin/python scripts/workspace_auth_admin.py init-key --key-file /secure/ws-keyring.json
    .venv/bin/python scripts/workspace_auth_admin.py rotate-key --key-file /secure/ws-keyring.json
    .venv/bin/python scripts/workspace_auth_admin.py retire-previous-keys --key-file /secure/ws-keyring.json
    .venv/bin/python scripts/workspace_auth_admin.py revoke-user alice --session-db /secure/sessions.db
    .venv/bin/python scripts/workspace_auth_admin.py revoke-session SESSION_ID --session-db /secure/sessions.db
    .venv/bin/python scripts/workspace_auth_admin.py revoke-all --session-db /secure/sessions.db

Defaults come from ``SOWSPRINT_WORKSPACE_SESSION_KEY_FILE`` and
``SOWSPRINT_WORKSPACE_SESSION_DB``.  Rotation keeps old keys as verification-only keys for a
bounded overlap; ``retire-previous-keys`` revokes them.  Revocation is immediate for all processes
sharing the session SQLite file.

Issue #454 (L-1): ``revoke-user``/``revoke-session``/``revoke-all`` operate directly on the shared
session store and deliberately do **not** require the proof key.  Revocation only deletes session
rows (token digests); it cannot sign or validate a session, so a production deployment with a
missing or malformed proof key can still revoke access.  Sign-in and Workspace writes continue to
fail closed until the production key and store are configured.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))


def _key_file(args: argparse.Namespace) -> str:
    from sowsprint.workspace.auth_keys import PROOF_KEY_FILE_ENV

    return str(args.key_file or os.environ.get(PROOF_KEY_FILE_ENV) or "").strip()


def _session_db(args: argparse.Namespace) -> str:
    from sowsprint.workspace.auth_session import SESSION_DB_ENV

    return str(args.session_db or os.environ.get(SESSION_DB_ENV) or "").strip()


def _session_status(path: str) -> dict[str, object]:
    if not path:
        return {"configured": False, "path": "", "error": ""}
    if not pathlib.Path(path).exists():
        return {"configured": False, "path": path, "error": "store file does not exist yet"}
    try:
        from sowsprint.workspace.auth_session import WorkspaceSessionStore

        return {"configured": True, **WorkspaceSessionStore(path=path).describe()}
    except Exception as exc:
        return {
            "configured": True,
            "path": path,
            "error": f"{type(exc).__name__}: {exc}",
        }


def _cmd_status(args: argparse.Namespace) -> int:
    from sowsprint.workspace.auth_keys import keyring_status

    payload = {
        "session_store": _session_status(_session_db(args)),
        "proof_key": keyring_status(key_file=args.key_file or None),
        "session_ttl_env_set": bool(os.environ.get("SOWSPRINT_WORKSPACE_SESSION_TTL_SECONDS")),
    }
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0
    session = payload["session_store"]
    key = payload["proof_key"]
    print("Workspace auth status (no secrets are printed)")
    print(
        "  session store: "
        + (
            f"persistent path={session.get('path')} active={session.get('active_count', 0)}"
            if session.get("configured")
            else "not configured (development in-memory fallback)"
        )
    )
    if session.get("error"):
        print(f"  session store note: {session['error']}")
    if key.get("configured"):
        print(
            f"  proof key: source={key.get('source')} "
            f"active_fingerprint={key.get('active_fingerprint')} "
            f"previous_count={key.get('previous_count')}"
        )
    else:
        print(
            "  proof key: not configured"
            + (" (production fails closed)" if key.get("production") else " (development fallback)")
        )
        if key.get("error"):
            print(f"  proof key note: {key['error']}")
    return 0


def _cmd_init_key(args: argparse.Namespace) -> int:
    from sowsprint.workspace.auth_keys import (
        AuthKeyConfigurationError,
        initialize_key_file,
        key_fingerprint,
    )

    path = _key_file(args)
    if not path:
        print(
            "error: no key file selected; pass --key-file or set SOWSPRINT_WORKSPACE_SESSION_KEY_FILE",
            file=sys.stderr,
        )
        return 2
    try:
        ring = initialize_key_file(path, replace=bool(args.replace))
    except AuthKeyConfigurationError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"initialised key file {path} (mode 600); active_fingerprint={key_fingerprint(ring.active)}")
    return 0


def _cmd_rotate_key(args: argparse.Namespace) -> int:
    from sowsprint.workspace.auth_keys import (
        AuthKeyConfigurationError,
        key_fingerprint,
        rotate_key_file,
    )

    path = _key_file(args)
    if not path:
        print(
            "error: no key file selected; pass --key-file or set SOWSPRINT_WORKSPACE_SESSION_KEY_FILE",
            file=sys.stderr,
        )
        return 2
    try:
        ring, retired = rotate_key_file(path, keep_previous=int(args.keep_previous))
    except (AuthKeyConfigurationError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(
        f"rotated key file {path}; active_fingerprint={key_fingerprint(ring.active)} "
        f"kept_previous={len(ring.previous)} retired={len(retired)}"
    )
    if retired:
        print("retired_fingerprints=" + ",".join(retired))
    return 0


def _cmd_retire_previous(args: argparse.Namespace) -> int:
    from sowsprint.workspace.auth_keys import (
        AuthKeyConfigurationError,
        key_fingerprint,
        retire_previous_keys,
    )

    path = _key_file(args)
    if not path:
        print(
            "error: no key file selected; pass --key-file or set SOWSPRINT_WORKSPACE_SESSION_KEY_FILE",
            file=sys.stderr,
        )
        return 2
    try:
        ring, retired = retire_previous_keys(path)
    except AuthKeyConfigurationError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(
        f"retired previous keys in {path}; active_fingerprint={key_fingerprint(ring.active)} "
        f"retired={len(retired)}"
    )
    return 0


def _cmd_revoke(args: argparse.Namespace) -> int:
    from sowsprint.workspace.auth_session import (
        WorkspaceSessionError,
        revoke_session_store,
    )

    path = _session_db(args)
    if not path:
        print(
            "error: no session store selected; pass --session-db or set "
            "SOWSPRINT_WORKSPACE_SESSION_DB",
            file=sys.stderr,
        )
        return 2
    if not pathlib.Path(path).exists():
        print(f"error: session store does not exist at {path}", file=sys.stderr)
        return 2
    # Issue #454 (L-1): revocation is a DB-only deletion and must stay operable even when the
    # production proof key is missing/misconfigured.  It never weakens sign-in/writes, which
    # still require the production session store and the shared proof key.
    try:
        if args.command == "revoke-user":
            count = revoke_session_store(path, username=args.username)
        elif args.command == "revoke-session":
            count = revoke_session_store(path, session_id=args.session_id)
        else:
            count = revoke_session_store(path, revoke_all=True)
    except (WorkspaceSessionError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"{args.command}: revoked={count}")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    status = sub.add_parser("status", help="secret-free status of the session store and proof key")
    status.add_argument("--session-db", default="")
    status.add_argument("--key-file", default="")
    status.add_argument("--json", action="store_true")
    status.set_defaults(func=_cmd_status)

    init_key = sub.add_parser("init-key", help="create a mode-600 proof keyring (refuses overwrite)")
    init_key.add_argument("--key-file", default="")
    init_key.add_argument("--replace", action="store_true")
    init_key.set_defaults(func=_cmd_init_key)

    rotate = sub.add_parser("rotate-key", help="rotate the active proof key, keeping old keys for overlap")
    rotate.add_argument("--key-file", default="")
    rotate.add_argument("--keep-previous", type=int, default=2)
    rotate.set_defaults(func=_cmd_rotate_key)

    retire = sub.add_parser("retire-previous-keys", help="revoke all retired proof keys")
    retire.add_argument("--key-file", default="")
    retire.set_defaults(func=_cmd_retire_previous)

    revoke_user = sub.add_parser("revoke-user", help="revoke every session for one username")
    revoke_user.add_argument("username")
    revoke_user.add_argument("--session-db", default="")
    revoke_user.set_defaults(func=_cmd_revoke)

    revoke_session = sub.add_parser("revoke-session", help="revoke one session by public audit session id")
    revoke_session.add_argument("session_id")
    revoke_session.add_argument("--session-db", default="")
    revoke_session.set_defaults(func=_cmd_revoke)

    revoke_all = sub.add_parser("revoke-all", help="revoke every session in the shared store")
    revoke_all.add_argument("--session-db", default="")
    revoke_all.set_defaults(func=_cmd_revoke)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
