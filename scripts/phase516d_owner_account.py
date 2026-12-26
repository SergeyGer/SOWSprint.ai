#!/usr/bin/env python
"""Create or reuse the personal owner Workspace account (Phase 5.16D).

The password is generated (or reused if the account already exists) and written only to the
mode-600, gitignored local credentials file.  It is never printed, committed, reported or
screenshotted.  The account holds the demo roles Viewer, Reviewer, Approver and Provisioning
Authorizer; the server still enforces each role on the actual actions.

Usage::

    .venv/bin/python scripts/phase516d_owner_account.py
    .venv/bin/python scripts/phase516d_owner_account.py --username sergey
"""

from __future__ import annotations

import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.workspace.local_auth import (  # noqa: E402
    DEFAULT_OWNER_DISPLAY_NAME,
    DEFAULT_OWNER_ROLE,
    DEFAULT_OWNER_USERNAME,
    create_owner_account,
)
from sowsprint.workspace.roles import role_matrix  # noqa: E402

DEFAULT_ROOT = ROOT / "data" / "workspace-5.16d"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(DEFAULT_ROOT))
    parser.add_argument("--username", default=DEFAULT_OWNER_USERNAME)
    parser.add_argument("--display-name", default=DEFAULT_OWNER_DISPLAY_NAME)
    parser.add_argument("--role", default=DEFAULT_OWNER_ROLE)
    args = parser.parse_args(argv)
    root = pathlib.Path(args.root)
    account = create_owner_account(
        root / "local-auth-credentials.json",
        root / "local-auth-users.json",
        username=args.username,
        display_name=args.display_name,
        role=args.role,
    )
    print("Personal owner account ready (no password is printed).")
    print(f"username: {account['username']}")
    print(f"roles: {account['role']}")
    print(
        "credentials file: "
        f"{pathlib.Path(account['credentials_path']).relative_to(ROOT) if pathlib.Path(account['credentials_path']).is_relative_to(ROOT) else account['credentials_path']}"
    )
    print("role matrix:")
    for row in role_matrix():
        print(f"  {row['role']}: {', '.join(row['permissions'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
