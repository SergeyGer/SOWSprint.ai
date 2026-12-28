"""Live provisioning entry point for Workspace runs (#298, Issue #449).

**Disabled for live execution in Phase 5.19.**  The legacy implementation checked only the old
``review_workflow`` approval tables and a raw ``ProvisioningLedger`` row and then forced live
integrations.  That bypassed the Workspace session-bound approval/provisioning gate (finding F-1 of
the independent verification).

This script now has only a read-only check mode:

* it resolves the configured Workspace store and classifies the run;
* for a Workspace-managed run it evaluates the trusted publication gate
  (:func:`sowsprint.workspace.live_boundary.evaluate_workspace_live_gate`), which requires the exact
  current revision/digest, a trusted session-bound approval, a separate trusted session-bound
  provisioning confirmation, and a valid audit trail;
* it never constructs live integration settings and never resumes a graph.  Real Jira/Notion/Film
  provisioning remains disabled until a session-bound integration consumes that gate and presents a
  separate provisioning authorisation.

Usage (read-only)::

    .venv/bin/python scripts/workspace_provision.py RUN_ID SNAPSHOT_DIGEST --check

Any invocation without ``--check`` is refused with a non-zero exit code.  No credentials or tokens
are printed.
"""

from __future__ import annotations

import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id")
    parser.add_argument("revision", help="exact snapshot digest")
    parser.add_argument("--review-db", default=str(ROOT / "data" / "review_workflow.db"))
    parser.add_argument("--provisioning-db", default=str(ROOT / "data" / "provisioning.db"))
    parser.add_argument(
        "--check",
        action="store_true",
        help="read-only: evaluate the trusted Workspace gate; never provisions",
    )
    args = parser.parse_args(argv)

    if not args.check:
        print(
            "refused: live provisioning from scripts/workspace_provision.py is disabled in this "
            "phase. Run with --check to evaluate the read-only Workspace gate. No external system "
            "was called.",
            file=sys.stderr,
        )
        return 2

    from sowsprint.workspace.config import get_workspace_config
    from sowsprint.workspace.live_boundary import (
        evaluate_workspace_live_gate,
        workspace_run_managed,
    )

    config = get_workspace_config()
    managed, error = workspace_run_managed(args.run_id, config)
    if error:
        print(f"refused: the Workspace store could not be verified: {error}", file=sys.stderr)
        return 2
    if not managed:
        print(
            "refused: this run is not managed by the configured Workspace store. Legacy Scenario A "
            "live provisioning is disabled; only a session-bound Workspace gate can authorise "
            "provisioning. No external system was called.",
            file=sys.stderr,
        )
        return 2
    gate = evaluate_workspace_live_gate(
        args.run_id,
        revision=args.revision,
        require_provisioning=True,
        config=config,
    )
    print(f"eligible={gate.allowed} code={gate.code} reason={gate.reason}")
    if not gate.allowed:
        print(
            "refused: the trusted Workspace publication/provisioning gate did not allow this "
            "request. No external system was called.",
            file=sys.stderr,
        )
        return 2
    print(
        "check passed: the read-only gate is eligible; live provisioning still remains disabled "
        "until a session-bound integration is implemented and separately authorised."
    )
    # Deliberately no live provisioning call.  A future integration must consume the very same gate
    # plus a separate provisioning authorisation record in a dedicated task.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
