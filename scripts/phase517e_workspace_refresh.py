#!/usr/bin/env python
"""Refresh the working Phase 5.17E Workspace in place from the live Scenario B store.

The working Workspace remains ``data/workspace-5.16d`` (its real review contour and synthetic
demo contour are preserved); this command does not build a new root and never deletes a target
directory.  Review decisions, provisioning confirmations, the owner account and the history
ledgers stay in place.  The real contour is refreshed read-only from ``data/scenario_b_live``;
the synthetic contour is refreshed separately and never shares a run id, digest or ledger.

Use this after the parallel Phase 5.17 agent has written Revision 7 and its three-frozen-audit
group:

    .venv/bin/python scripts/phase517e_workspace_refresh.py --contour real

For an explicit readiness check, ``--require-revision 7 --require-audits 3`` exits non-zero if
the live store or audit trail is not yet ready.  No external system is called.
"""

from __future__ import annotations

import argparse
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.workspace.config import WorkspaceConfig  # noqa: E402
from sowsprint.workspace.insights import load_audit_bundle  # noqa: E402
from sowsprint.workspace.refresh import (  # noqa: E402
    refresh_real_workspace,
    refresh_synthetic_workspace,
)
from sowsprint.workspace.service import WorkspaceService  # noqa: E402

DEFAULT_ROOT = ROOT / "data" / "workspace-5.16d"
DEFAULT_LIVE = ROOT / "data" / "scenario_b_live"


def _short(value: object) -> str:
    return str(value or "")[:12] + ("…" if value else "")


def _contour_config(target: pathlib.Path, *, synthetic: bool) -> WorkspaceConfig:
    return WorkspaceConfig(
        store_root=target,
        runs_db=target / "runs.db",
        clarifications_db=target / "clarifications.db",
        review_db=target / "review_workflow.db",
        provisioning_db=target / "provisioning.db",
        checkpoint_url=f"sqlite:///{target / 'checkpoints.db'}",
        audit_trail=target / "audit-trail",
        label="SYNTHETIC TEST STATE" if synthetic else "REAL SCENARIO B REVIEW CONTOUR",
        synthetic=synthetic,
    )


def _real_readiness(
    target: pathlib.Path, *, require_revision: int, require_audits: int
) -> tuple[bool, dict[str, Any]]:
    """Read-only readiness check of the refreshed real contour, using the audit-trail roles."""
    service = WorkspaceService(_contour_config(target, synthetic=False))
    runs = service.runs()
    if not runs:
        return False, {"error": "the refreshed real contour has no revision"}
    case = service.case(runs[0].run_id)
    if case is None:
        return False, {"error": "the latest real revision could not be read"}
    bundle = load_audit_bundle(_contour_config(target, synthetic=False), case)
    summary = {
        "latest_revision": case.revision_number,
        "latest_revision_label": case.revision_label,
        "latest_snapshot_digest": case.snapshot_digest,
        "latest_audit_id": case.revision.audit_id,
        "latest_revision_status": case.revision.revision_status,
        "business_status": case.business_status,
        "primary_audit_entry": bundle.primary.entry_id,
        "primary_audit_id": bundle.primary.audit_id,
        "primary_source": bundle.primary_source,
        "audit_group_id": bundle.audit_group_id,
        "audit_binding_ok": bundle.binding_ok,
        "diagnostic_audit_entries": [view.entry_id for view in bundle.diagnostics if view.found],
        "diagnostic_audits_present": sum(1 for view in bundle.diagnostics if view.found),
        "audits_present": bundle.present_count,
        "audit_trail_ok": bundle.trail_ok,
        "audit_trail_records": bundle.trail_records,
        "audit_trail_files": bundle.trail_files,
        "audit_trail_error": bundle.trail_error,
        "primary_mismatch": bundle.primary_mismatch,
    }
    ready = True
    if require_revision and case.revision_number != require_revision:
        ready = False
        summary["error"] = (
            f"latest live revision is {case.revision_label}, expected Revision {require_revision}"
        )
    if require_audits and bundle.present_count < require_audits:
        ready = False
        summary["error"] = (
            f"only {bundle.present_count} of {require_audits} audits are available for "
            f"{case.revision_label}; diagnostics present: "
            f"{summary['diagnostic_audits_present']}"
        )
    return ready, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(DEFAULT_ROOT))
    parser.add_argument("--live-root", default=str(DEFAULT_LIVE))
    parser.add_argument("--contour", choices=("real", "synthetic", "all"), default="real")
    parser.add_argument(
        "--require-revision",
        type=int,
        default=0,
        help="exit non-zero unless the refreshed real contour's latest revision is N",
    )
    parser.add_argument(
        "--require-audits",
        type=int,
        choices=(0, 1, 2, 3),
        default=0,
        help="exit non-zero unless N audit results (primary + diagnostics) are present",
    )
    args = parser.parse_args(argv)
    root = pathlib.Path(args.root)
    results: dict[str, dict[str, Any]] = {}
    ready = True
    if args.contour in {"real", "all"}:
        results["real"] = refresh_real_workspace(root / "real", live_root=args.live_root)
    if args.contour in {"synthetic", "all"}:
        results["synthetic"] = refresh_synthetic_workspace(
            root / "synthetic", live_root=args.live_root
        )

    print(
        "Phase 5.17E Workspace refresh complete — in place, decisions preserved, "
        "no external write."
    )
    if "real" in results:
        result = results["real"]
        print(
            f"real: {result.get('target')} · latest {result.get('latest_revision_label')} "
            f"· digest {_short(result.get('latest_snapshot_digest'))} "
            f"· status {result.get('latest_revision_status')} · audit trail "
            f"{'verified' if result.get('audit_trail_integrity', {}).get('ok') else 'UNVERIFIED'} "
            f"· decisions {result.get('decisions', {}).get('before')} -> "
            f"{result.get('decisions', {}).get('after')} (migrated "
            f"{result.get('decisions', {}).get('migrated')})"
        )
        ready, summary = _real_readiness(
            root / "real",
            require_revision=args.require_revision,
            require_audits=args.require_audits,
        )
        print(
            f"real audit group: present {summary.get('audits_present', 0)}/3 · primary "
            f"{summary.get('primary_audit_entry') or 'not matched'} · diagnostics "
            f"{summary.get('diagnostic_audits_present', 0)}/2 · group "
            f"{summary.get('audit_group_id') or 'not recorded'} · explicit binding "
            f"{'verified' if summary.get('audit_binding_ok') else 'not verified'} · business "
            f"status {summary.get('business_status') or 'unknown'}"
        )
        if summary.get("primary_mismatch"):
            print(f"primary binding warning: {summary['primary_mismatch']}")
        if summary.get("audit_trail_error"):
            print(f"audit-trail warning: {summary['audit_trail_error']}")
        if summary.get("error"):
            print(f"not ready: {summary['error']}")
            ready = False
    if "synthetic" in results:
        result = results["synthetic"]
        print(
            f"synthetic: {result.get('target')} · "
            f"{len(result.get('synthetic_run_ids') or [])} fixtures · decisions "
            f"{result.get('decisions', {}).get('before')} -> "
            f"{result.get('decisions', {}).get('after')} (kept separate from the real contour)"
        )
    if args.contour == "real" and (args.require_revision or args.require_audits):
        return 0 if ready else 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
