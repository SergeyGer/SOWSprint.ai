#!/usr/bin/env python
"""Launch a Phase 5.16D Workspace contour on a localhost-only port.

Every Workspace store points at the selected isolated contour (``real/`` or ``synthetic/``); the
personal owner account is read from the root credentials file and merged into the process environment
in memory only.  No password is printed or written.  Authentication is on, API keys are off, model
providers are offline and integrations are dry-run, so navigating other demo pages cannot call a real
external system.

The app binds to 127.0.0.1 by default (a non-loopback address is refused).  The owner reaches it from
their own computer through an encrypted SSH local port-forward:

    ssh -N -L 8517:127.0.0.1:8517 root@<VPS_PUBLIC_HOST>

Usage::

    .venv/bin/python scripts/phase516d_workspace_launch.py \
        --target data/workspace-5.16d/real --port 8517
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import socket
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.workspace.config import SYNTHETIC_MARKER  # noqa: E402
from sowsprint.workspace.local_auth import (  # noqa: E402
    load_local_account,
    local_user_entries,
    merge_auth_users,
)
from sowsprint.workspace.refresh import (  # noqa: E402
    REAL_CONTOUR_LABEL,
    REAL_CONTOUR_MARKER,
    SYNTHETIC_CONTOUR_LABEL,
)

DEFAULT_ROOT = ROOT / "data" / "workspace-5.16d"
LOOPBACK = {"127.0.0.1", "localhost", "::1"}


def _free_port(address: str) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((address, 0))
        return int(sock.getsockname()[1])


def _assert_port_free(address: str, port: int) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((address, port))
        except OSError as exc:
            raise SystemExit(f"port {port} on {address} is not free: {exc}") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default=str(DEFAULT_ROOT / "real"))
    parser.add_argument("--root", default="", help="workspace root holding the local account files")
    parser.add_argument("--port", type=int, default=0, help="localhost port; 0 chooses a free port")
    parser.add_argument("--address", default="127.0.0.1")
    parser.add_argument("--app", default=str(ROOT / "demo" / "streamlit_app.py"))
    parser.add_argument("--label", default="")
    parser.add_argument(
        "--merge-existing-accounts",
        action="store_true",
        help="also merge accounts from .env (default: local owner account only)",
    )
    args = parser.parse_args(argv)
    if args.address not in LOOPBACK:
        raise SystemExit(
            "refusing a non-loopback bind: reach the app through an encrypted SSH tunnel "
            f"(requested {args.address}:{args.port}); no unencrypted public port is exposed"
        )
    target = pathlib.Path(args.target)
    root = pathlib.Path(args.root) if args.root else target.parent
    synthetic = (target / SYNTHETIC_MARKER).exists()
    real = (target / REAL_CONTOUR_MARKER).exists()
    if not synthetic and not real:
        raise SystemExit(
            f"{target} is not a prepared Phase 5.16D Workspace contour. Run "
            "scripts/phase516d_workspace_setup.py first."
        )
    credentials_path = root / "local-auth-credentials.json"
    users_path = root / "local-auth-users.json"
    if not credentials_path.exists() or not users_path.exists():
        raise SystemExit(
            f"the personal owner account is missing at {credentials_path}; run "
            "scripts/phase516d_owner_account.py"
        )
    # Read the generated owner account without ever echoing its password.
    load_local_account(credentials_path)
    local_entries = local_user_entries(users_path)
    label = args.label or (SYNTHETIC_CONTOUR_LABEL if synthetic else REAL_CONTOUR_LABEL)
    existing_users = ""
    if args.merge_existing_accounts:
        try:
            from sowsprint.config import Settings

            existing_users = Settings(_env_file=ROOT / ".env").auth_users or ""
        except Exception:
            existing_users = ""
    try:
        auth_users = merge_auth_users(existing_users, local_entries)
    except ValueError:
        auth_users = json.dumps(local_entries, separators=(",", ":"))

    port = args.port or _free_port(args.address)
    _assert_port_free(args.address, port)
    url = f"http://{args.address}:{port}"

    env = os.environ.copy()
    runs_db = target / "runs.db"
    clarifications_db = target / "clarifications.db"
    review_db = target / "review_workflow.db"
    provisioning_db = target / "provisioning.db"
    checkpoints_db = target / "checkpoints.db"
    audit_trail = target / "audit-trail"
    env.update(
        {
            "SOWSPRINT_WORKSPACE_STORE_ROOT": str(target),
            "SOWSPRINT_WORKSPACE_LABEL": label,
            "SOWSPRINT_WORKSPACE_RUNS_DB": str(runs_db),
            "SOWSPRINT_WORKSPACE_CLARIFICATIONS_DB": str(clarifications_db),
            "SOWSPRINT_WORKSPACE_REVIEW_DB": str(review_db),
            "SOWSPRINT_WORKSPACE_PROVISIONING_DB": str(provisioning_db),
            "SOWSPRINT_WORKSPACE_CHECKPOINT_URL": f"sqlite:///{checkpoints_db}",
            "SOWSPRINT_WORKSPACE_AUDIT_TRAIL": str(audit_trail),
            # The same paths through the generic stores, so no page can fall back to Scenario A.
            "SOWSPRINT_STATE_STORE_URL": f"sqlite:///{runs_db}",
            "SOWSPRINT_CHECKPOINT_URL": f"sqlite:///{checkpoints_db}",
            "SOWSPRINT_CLARIFICATION_DB": str(clarifications_db),
            "SOWSPRINT_REVIEW_DB": str(review_db),
            "SOWSPRINT_PROVISIONING_DB": str(provisioning_db),
            # The Phase 5.14 alias names are pointed at the same isolated copy.
            "SOWSPRINT_RUN_STORE_DB": str(runs_db),
            "SOWSPRINT_REVIEW_WORKFLOW_DB": str(review_db),
            # No real provider or integration can be reached from this demonstration process.
            "SOWSPRINT_LLM_PROVIDER": "mock",
            "SOWSPRINT_VECTOR_BACKEND": "memory",
            "SOWSPRINT_EMBEDDING_PROVIDER": "hash",
            "SOWSPRINT_RERANK_PROVIDER": "heuristic",
            "SOWSPRINT_EMBEDDING_DIM": "128",
            "SOWSPRINT_DRY_RUN_INTEGRATIONS": "true",
            "SOWSPRINT_TRACING_ENABLED": "false",
            "SOWSPRINT_AUTH_ENABLED": "true",
            "SOWSPRINT_AUTH_USERS": auth_users,
            "SOWSPRINT_AUTH_API_KEYS": "",
            "SOWSPRINT_DEFAULT_REVIEWER": "",
            "SOWSPRINT_LOG_LEVEL": "WARNING",
        }
    )
    runtime = {
        "pid": os.getpid(),
        "url": url,
        "address": args.address,
        "port": port,
        "target": str(target),
        "label": label,
        "contour": "synthetic" if synthetic else "real",
        "synthetic": synthetic,
        "existing_local_accounts_merged": bool(args.merge_existing_accounts),
        "local_account_username": local_entries[0].get("username") if local_entries else "",
        "credentials_file": str(credentials_path),
    }
    (target / "runtime.json").write_text(json.dumps(runtime, indent=2) + "\n", encoding="utf-8")
    print(
        "SYNTHETIC TEST STATE — isolated Workspace launch (not a real approval or publication)"
        if synthetic
        else "REAL SCENARIO B review contour launch (isolated copy; no real approval or external write)"
    )
    print(f"url: {url}")
    print(f"target: {target}")
    print(f"pid: {os.getpid()}")
    print(f"local-only accounts: {len(local_entries)} (API-key auth disabled)")
    print(f"credentials file is mode 600: {credentials_path}")
    print("local access only; reach it from the owner computer through an SSH tunnel.")
    sys.stdout.flush()
    os.chdir(ROOT)
    os.execvpe(
        sys.executable,
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            str(pathlib.Path(args.app)),
            "--server.port",
            str(port),
            "--server.address",
            args.address,
            "--server.headless",
            "true",
            "--server.fileWatcherType",
            "none",
            "--browser.gatherUsageStats",
            "false",
        ],
        env,
    )
    return 0  # pragma: no cover - exec replaces the process


if __name__ == "__main__":
    raise SystemExit(main())
