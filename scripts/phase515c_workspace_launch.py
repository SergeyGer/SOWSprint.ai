#!/usr/bin/env python
"""Launch the running Workspace on an isolated synthetic Scenario B copy (Phase 5.15C).

The launch is deliberately narrow:

* every Workspace store (revision, clarification, review, provisioning, checkpoint, audit trail) points at
  the isolated ``--target`` directory, using the ``SOWSPRINT_WORKSPACE_*`` / documented alias variables;
* all model providers resolve to the deterministic offline adapters and ``SOWSPRINT_DRY_RUN_INTEGRATIONS``
  is true, so navigating other demo pages cannot call a real integration;
* authentication stays on and uses the existing ``SOWSPRINT_AUTH_USERS`` mechanism.  Existing local
  accounts are merged in memory with the local-only synthetic account; no credential is printed.

Usage::

    .venv/bin/python scripts/phase515c_workspace_launch.py \
        --target data/workspace-5.15c --port 8517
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

from sowsprint.config import Settings  # noqa: E402
from sowsprint.workspace.config import SYNTHETIC_MARKER  # noqa: E402
from sowsprint.workspace.local_auth import (  # noqa: E402
    load_local_account,
    local_user_entries,
    merge_auth_users,
)

DEFAULT_TARGET = ROOT / "data" / "workspace-5.15c"
DEFAULT_LABEL = (
    "SYNTHETIC TEST STATE — isolated Scenario B workspace copy — not a real approval or publication"
)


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


def _existing_auth_users() -> str:
    try:
        settings = Settings(_env_file=ROOT / ".env")
    except Exception:
        return ""
    return settings.auth_users or ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default=str(DEFAULT_TARGET))
    parser.add_argument("--port", type=int, default=0, help="localhost port; 0 chooses a free port")
    parser.add_argument("--address", default="127.0.0.1")
    parser.add_argument("--app", default=str(ROOT / "demo" / "streamlit_app.py"))
    parser.add_argument("--label", default=DEFAULT_LABEL)
    args = parser.parse_args(argv)

    target = pathlib.Path(args.target)
    if not (target / SYNTHETIC_MARKER).exists():
        raise SystemExit(
            f"{target} is not a synthetic workspace. Run scripts/phase515c_workspace_setup.py first."
        )
    credentials_path = target / "local-auth-credentials.json"
    users_path = target / "local-auth-users.json"
    if not credentials_path.exists() or not users_path.exists():
        raise SystemExit(
            "local synthetic credentials are missing; run scripts/phase515c_workspace_setup.py"
        )
    # Read the generated local account without ever echoing its password.
    load_local_account(credentials_path)
    local_entries = local_user_entries(users_path)
    try:
        auth_users = merge_auth_users(_existing_auth_users(), local_entries)
        merged_existing = True
    except ValueError:
        auth_users = json.dumps(local_entries, separators=(",", ":"))
        merged_existing = False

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
            "SOWSPRINT_WORKSPACE_LABEL": args.label,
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
        "label": args.label,
        "synthetic": True,
        "existing_local_accounts_merged": merged_existing,
        "local_account_username": local_entries[0].get("username") if local_entries else "",
    }
    (target / "runtime.json").write_text(
        json.dumps(runtime, indent=2) + "\n", encoding="utf-8"
    )
    print("SYNTHETIC TEST STATE — isolated Workspace launch (not a real approval or publication)")
    print(f"url: {url}")
    print(f"target: {target}")
    print(f"pid: {os.getpid()}")
    print(f"existing local accounts merged: {merged_existing}")
    print("sign in with an existing local account or the local synthetic account (see runtime files).")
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
