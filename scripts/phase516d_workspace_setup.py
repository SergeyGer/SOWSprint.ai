#!/usr/bin/env python
"""Build the Phase 5.16D Workspace: separate real review contour and synthetic demo contour.

The real contour is an isolated read-only copy of ``data/scenario_b_live`` (Revision 5/6 at the time of
the refresh).  The synthetic contour contains only clearly-labelled ``SYNTHETIC TEST STATE`` fixtures.
Existing decisions and provisioning history from the previous isolated workspace are migrated once,
matched by contour, and the old workspace directory is left untouched.  The personal owner account is
written only to a mode-600, gitignored credentials file; no password is printed.

Usage::

    .venv/bin/python scripts/phase516d_workspace_setup.py
    .venv/bin/python scripts/phase516d_workspace_setup.py --live-root data/scenario_b_live
"""

from __future__ import annotations

import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.workspace.local_auth import create_owner_account  # noqa: E402
from sowsprint.workspace.refresh import (  # noqa: E402
    refresh_real_workspace,
    refresh_synthetic_workspace,
)

DEFAULT_ROOT = ROOT / "data" / "workspace-5.16d"
DEFAULT_LIVE = ROOT / "data" / "scenario_b_live"
DEFAULT_PREVIOUS = ROOT / "data" / "workspace-5.15c"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(DEFAULT_ROOT))
    parser.add_argument("--live-root", default=str(DEFAULT_LIVE))
    parser.add_argument(
        "--migrate-from",
        default=str(DEFAULT_PREVIOUS),
        help="previous isolated workspace whose decision history is migrated by contour",
    )
    parser.add_argument(
        "--no-migrate",
        action="store_true",
        help="do not import decisions from the previous isolated workspace",
    )
    args = parser.parse_args(argv)
    root = pathlib.Path(args.root)
    root.mkdir(parents=True, exist_ok=True)
    migrate = None if args.no_migrate else args.migrate_from
    real = refresh_real_workspace(
        root / "real", live_root=args.live_root, migrate_from=migrate
    )
    synthetic = refresh_synthetic_workspace(
        root / "synthetic", live_root=args.live_root, migrate_from=migrate
    )
    account = create_owner_account(
        root / "local-auth-credentials.json", root / "local-auth-users.json"
    )
    print("Phase 5.16D Workspace prepared (no real approval, publication or external write).")
    print(f"root: {root}")
    print(
        f"real contour: {root / 'real'} · latest {real.get('latest_revision_label')} "
        f"· digest {str(real.get('latest_snapshot_digest') or '')[:12]}… "
        f"· status {real.get('latest_revision_status')} · audit-trail "
        f"{'verified' if real.get('audit_trail_integrity', {}).get('ok') else 'UNVERIFIED'}"
    )
    print(f"synthetic contour: {root / 'synthetic'} · {len(synthetic.get('synthetic_run_ids') or [])} fixtures")
    print(
        "owner account: "
        f"{account['username']} · roles {account['role']} · credentials "
        f"{pathlib.Path(account['credentials_path']).relative_to(ROOT) if pathlib.Path(account['credentials_path']).is_relative_to(ROOT) else account['credentials_path']}"
    )
    print("No password is printed. The credential file is mode 600 and gitignored.")
    print(
        "next: .venv/bin/python scripts/phase516d_workspace_launch.py "
        f"--target {root / 'real'} --port 8517"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
