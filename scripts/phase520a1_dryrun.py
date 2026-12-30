#!/usr/bin/env python3
"""Refresh the SOWB-9 zero-external-call runtime guard for Phase 5.20A1.

Offline only.  The guard instruments socket, http.client, urllib.request, httpx, requests,
subprocess (audit hook), os.system/exec/spawn, webbrowser and observes Playwright imports.
No real network, browser, subprocess, model or external write call is made.
"""

from __future__ import annotations

import contextlib
import io
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.review import scenario_b_dryrun_probe as probe  # noqa: E402
from sowsprint.review import scenario_b_revision9_a1 as a1  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
EVIDENCE = DOCS / "phase5.20a1-sowb9-dryrun-evidence.json"
RAW_LOG = DOCS / "phase5.20a1-sowb9-dryrun.log"


def main() -> int:
    log_buffer = io.StringIO()
    with contextlib.redirect_stdout(log_buffer), contextlib.redirect_stderr(log_buffer):
        evidence = probe.run_sowb9_dry_run(
            phase=a1.PHASE,
            generated_at=a1.FIXED_GENERATED_AT,
            run_id="phase520a1-sowb9-dryrun",
        )
    if not evidence["passed"]:
        raise SystemExit(
            "SOWB-9 runtime dry-run probe failed: " + json.dumps(evidence["checks"])
        )
    if not evidence["runtime_observation"]["observed_zero"]:
        raise SystemExit("SOWB-9 dry-run observed an external call attempt")
    EVIDENCE.write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    lines = [
        "# SOWB-9 Jira/Notion dry-run runtime probe log",
        f"# phase: {evidence['phase']}",
        f"# generated_at_utc: {evidence['generated_at_utc']}",
        "# The lines below are the raw logger output captured while the runtime guard was active.",
        "# Connector dry-run warnings about a missing start-date field are local simulation",
        "# messages (field_map returns empty in dry-run); the guard observed zero network calls.",
        "# Text claim vs runtime observation:",
        f"#   text_says_zero: {evidence['checks']['declared_zero']}",
        f"#   runtime_observed_zero: {evidence['checks']['runtime_observed_zero']}",
        f"#   observed_external_calls: {evidence['runtime_observation']['observed_external_calls']}",
        f"#   observed_external_writes: {evidence['runtime_observation']['observed_external_writes']}",
        "# --- raw runtime output ---",
        log_buffer.getvalue().rstrip(),
        "",
    ]
    RAW_LOG.write_text("\n".join(lines), encoding="utf-8")
    print(
        json.dumps(
            {
                "passed": evidence["passed"],
                "runtime_observed_zero": evidence["runtime_observation"]["observed_zero"],
                "observed_external_calls": evidence["runtime_observation"][
                    "observed_external_calls"
                ],
                "observed_external_writes": evidence["runtime_observation"][
                    "observed_external_writes"
                ],
                "preview_count": evidence["runtime_observation"]["preview_count"],
                "adapter_executed": evidence["runtime_observation"]["adapter_dry_run"][
                    "executed"
                ],
                "evidence": str(EVIDENCE.relative_to(ROOT)),
                "raw_log": str(RAW_LOG.relative_to(ROOT)),
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
