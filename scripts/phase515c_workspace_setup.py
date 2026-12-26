#!/usr/bin/env python
"""Build the isolated synthetic Workspace used by Phase 5.15C.

Creates ``data/workspace-5.15c`` by copying the current Scenario B runs, clarifications and audit trail
(read-only source) and adding clearly-labelled ``SYNTHETIC TEST STATE`` runs.  It also writes a local-only
account for the isolated demonstration; the password is kept in a permission-restricted file and is never
printed.  The real Scenario B store and the Scenario A stores are not modified.

Usage::

    .venv/bin/python scripts/phase515c_workspace_setup.py
    .venv/bin/python scripts/phase515c_workspace_setup.py --target data/workspace-5.15c
"""

from __future__ import annotations

import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.workspace.local_auth import create_local_account  # noqa: E402
from sowsprint.workspace.synthetic import (  # noqa: E402
    ALL_SYNTHETIC_RUNS,
    build_workspace,
)

DEFAULT_TARGET = ROOT / "data" / "workspace-5.15c"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default=str(DEFAULT_TARGET))
    parser.add_argument(
        "--synthetic-only",
        action="store_true",
        help="do not copy the real Scenario B Revision rows; create synthetic runs only",
    )
    args = parser.parse_args(argv)
    target = pathlib.Path(args.target)
    meta = build_workspace(target, copy_live=not args.synthetic_only)
    account = create_local_account(
        target / "local-auth-credentials.json",
        target / "local-auth-users.json",
    )
    print("SYNTHETIC TEST STATE workspace prepared (not a real approval or publication)")
    print(f"target: {meta['target']}")
    print(f"source_live_copy: {meta['source_live_copy']}")
    print(f"audit_trail_copied: {meta['audit_trail_copied']}")
    print(f"synthetic_runs: {len(ALL_SYNTHETIC_RUNS)}")
    print(f"local_account_username: {account['username']}")
    print(
        "local_account_credentials: "
        f"{pathlib.Path(account['credentials_path']).relative_to(ROOT) if pathlib.Path(account['credentials_path']).is_relative_to(ROOT) else account['credentials_path']}"
    )
    print(f"local_account_users: {account['users_path']}")
    print(
        "next: .venv/bin/python scripts/phase515c_workspace_launch.py "
        f"--target {args.target} --port <free-localhost-port>"
    )
    print("No password is printed here. The existing .env accounts are merged at launch time.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
