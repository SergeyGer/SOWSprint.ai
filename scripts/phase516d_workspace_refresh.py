#!/usr/bin/env python
"""Refresh the isolated Workspace contours in place (Phase 5.16D).

The real contour is refreshed from the live Scenario B store read-only.  Review decisions,
provisioning confirmations, the owner account and the target directory itself are preserved.  The
synthetic contour is regenerated from the deterministic fixtures while preserving its own decision
history.  Use ``--contour real`` for the Rev6 follow-up command.

Usage::

    .venv/bin/python scripts/phase516d_workspace_refresh.py --contour real
    .venv/bin/python scripts/phase516d_workspace_refresh.py --contour all
"""

from __future__ import annotations

import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.workspace.refresh import (  # noqa: E402
    refresh_real_workspace,
    refresh_synthetic_workspace,
)

DEFAULT_ROOT = ROOT / "data" / "workspace-5.16d"
DEFAULT_LIVE = ROOT / "data" / "scenario_b_live"


def _short(value: object) -> str:
    return str(value or "")[:12] + ("…" if value else "")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(DEFAULT_ROOT))
    parser.add_argument("--live-root", default=str(DEFAULT_LIVE))
    parser.add_argument(
        "--contour", choices=("real", "synthetic", "all"), default="real"
    )
    args = parser.parse_args(argv)
    root = pathlib.Path(args.root)
    results: dict[str, dict] = {}
    if args.contour in {"real", "all"}:
        results["real"] = refresh_real_workspace(root / "real", live_root=args.live_root)
    if args.contour in {"synthetic", "all"}:
        results["synthetic"] = refresh_synthetic_workspace(
            root / "synthetic", live_root=args.live_root
        )
    print("Phase 5.16D refresh complete — in place, decisions preserved, no external write.")
    for name, result in results.items():
        if name == "real":
            print(
                f"real: {result.get('target')} · latest {result.get('latest_revision_label')} "
                f"· digest {_short(result.get('latest_snapshot_digest'))} "
                f"· status {result.get('latest_revision_status')} · audit trail "
                f"{'verified' if result.get('audit_trail_integrity', {}).get('ok') else 'UNVERIFIED'} "
                f"· decisions {result.get('decisions', {}).get('before')} -> "
                f"{result.get('decisions', {}).get('after')} (migrated "
                f"{result.get('decisions', {}).get('migrated')})"
            )
        else:
            print(
                f"synthetic: {result.get('target')} · "
                f"{len(result.get('synthetic_run_ids') or [])} fixtures · decisions "
                f"{result.get('decisions', {}).get('before')} -> "
                f"{result.get('decisions', {}).get('after')}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
