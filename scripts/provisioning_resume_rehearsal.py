#!/usr/bin/env python
"""Interrupt a provisioning run and resume it; prove nothing was created twice.

Why this rehearsal exists
-------------------------
The operation journal claims an intent **before** the call and records the result after it. That
ordering is the whole argument for idempotency: a crash between the two leaves "attempted, outcome
unknown", which is recoverable, where claiming afterwards would leave "nothing was attempted" and the
retry would duplicate.

An argument is not evidence. This drives the executor through a crash and a resume against a client
that records every object it creates, and counts the duplicates.

Exit codes: 0 no duplicates, 1 a duplicate was created, 2 the rehearsal could not run.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.policy import PublicationMode, evaluate_publication
from sowsprint.storage.store import RunStore
from sowsprint.tools.executor import ToolExecutor
from sowsprint.tools.planner import PlannedToolCall, ToolCallPlan
from sowsprint.tools.registry import ToolRegistry, ToolSpec
from sowsprint.tools.types import ToolExecutionResult


class RecordingClient:
    """A stand-in for Jira/Notion that records what it is asked to create.

    Deliberately dumb: it does not deduplicate. If the application creates the same object twice,
    this records two objects, which is exactly the failure the rehearsal is looking for.
    """

    def __init__(self) -> None:
        self.created: list[str] = []
        self.calls: int = 0
        self.fail_after: int | None = None

    def _record(self, name: str) -> dict[str, str]:
        self.calls += 1
        if self.fail_after is not None and self.calls > self.fail_after:
            raise RuntimeError("simulated crash mid-provisioning")
        self.created.append(name)
        return {"key": name, "url": f"https://example.invalid/{name}"}

    def create_jira_project_workspace(self, name: str = "", **_kwargs: object) -> dict[str, str]:
        return self._record(f"PROJECT-{name or 'default'}")

    def create_jira_issue(self, summary: str = "", client_ref: str = "", **_kwargs: object) -> dict[str, str]:
        return self._record(client_ref or f"ISSUE-{summary[:8]}")

    def create_notion_page(self, title: str = "", **_kwargs: object) -> dict[str, str]:
        return self._record(f"PAGE-{title[:8] or 'untitled'}")


def _plan() -> ToolCallPlan:
    return ToolCallPlan(
        summary="rehearsal",
        calls=[
            PlannedToolCall(tool="create_jira_project_workspace", arguments={"name": "WS", "client_ref": "WS"}),
            PlannedToolCall(tool="create_jira_issue", arguments={"summary": "one", "client_ref": "STORY-1"}),
            PlannedToolCall(tool="create_jira_issue", arguments={"summary": "two", "client_ref": "STORY-2"}),
            PlannedToolCall(tool="create_jira_issue", arguments={"summary": "three", "client_ref": "STORY-3"}),
            PlannedToolCall(tool="create_notion_page", arguments={"title": "page", "client_ref": "PAGE-1"}),
        ],
    )


def _registry(client: RecordingClient) -> ToolRegistry:
    """Three tools whose handlers record into the fake client.

    The registry is the seam the application uses, so driving it — rather than the journal directly
    — exercises the same path a live run takes, including the executor's prior-outcome check.
    """
    registry = ToolRegistry()
    handlers = {
        "create_jira_project_workspace": client.create_jira_project_workspace,
        "create_jira_issue": client.create_jira_issue,
        "create_notion_page": client.create_notion_page,
    }
    for name, handler in handlers.items():
        registry.register(
            ToolSpec(
                name=name,
                description=name.replace("_", " "),
                parameters={"type": "object", "properties": {}},
                handler=lambda arguments, _name=name, _h=handler: ToolExecutionResult(
                    tool=_name,
                    ok=True,
                    dry_run=False,
                    response=_h(**arguments),
                ),
            )
        )
    return registry


def _executor(client: RecordingClient, store: RunStore, *, run_id: str) -> ToolExecutor:
    # Rehearsal-only, non-production opt-in for the legacy raw Scenario A path; Issue #451
    # keeps raw provisioning fail-closed by default and always refuses in production.
    return ToolExecutor(
        _registry(client),
        store=store,
        run_id=run_id,
        dry_run=False,
        allow_legacy_raw_confirmation=True,
    )


def _allowed() -> object:
    """A publication decision that permits the batch.

    The executor refuses a live batch without one, by design. The rehearsal supplies a permitted
    decision so the calls actually run — a rehearsal blocked by the policy would "prove" that no
    duplicates are created while creating nothing at all.
    """
    return evaluate_publication(mode=PublicationMode.LIVE, audit_passed=True, approved=True,
                                 review_outstanding=0)


def rehearsal() -> dict[str, object]:
    with tempfile.TemporaryDirectory() as directory:
        store = RunStore.sqlite(str(pathlib.Path(directory) / "rehearsal.db"))
        run_id = "resume-rehearsal"
        revision = "rehearsal-revision"
        # #298: live writes need an explicit provisioning confirmation bound to the revision.
        os.environ["SOWSPRINT_PROVISIONING_DB"] = str(pathlib.Path(directory) / "provisioning.db")
        from sowsprint.provisioning import ProvisioningLedger

        ProvisioningLedger(os.environ["SOWSPRINT_PROVISIONING_DB"]).confirm(
            run_id=run_id, revision=revision, reviewer="Rehearsal", destinations=["jira", "notion"]
        )
        plan = _plan()

        # First attempt: the client dies after two successful creations.
        first = RecordingClient()
        first.fail_after = 2
        with contextlib.suppress(RuntimeError):
            _executor(first, store, run_id=run_id).execute(plan, run_id=run_id, decision=_allowed(), revision=revision)
        created_before = list(first.created)

        # Resume. The journal is reconstructed from the store, so the executor must recognise the
        # operations that already succeeded and not repeat them.
        second = RecordingClient()
        report = _executor(second, store, run_id=run_id).execute(
            plan, run_id=run_id, decision=_allowed(), revision=revision
        )

        all_created = created_before + second.created
        duplicates = sorted({name for name in all_created if all_created.count(name) > 1})

        # A rehearsal in which nothing was created proves nothing. The first version of this script
        # was blocked by the publication policy and reported "no duplicates" over an empty list --
        # a vacuous pass, which is worse than a failure because it looks like evidence.
        if not all_created:
            return {
                "ok": False,
                "vacuous": True,
                "created_before_crash": created_before,
                "created_after_resume": second.created,
                "duplicates": [],
                "error": "nothing was created, so the absence of duplicates proves nothing",
            }

        return {
            "ok": not duplicates,
            "vacuous": False,
            "created_before_crash": created_before,
            "created_after_resume": second.created,
            "duplicates": duplicates,
            "skipped_on_resume": [
                result.tool for result in report.results if getattr(result, "outcome", "") == "existing"
            ],
            "operations_in_journal": len(store.list_operations(run_id)),
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=pathlib.Path, default=pathlib.Path("data/recovery/resume.json"))
    args = parser.parse_args(argv)

    try:
        result = rehearsal()
    except Exception as exc:  # pragma: no cover - depends on the executor internals
        print(f"  ✗ the rehearsal could not run: {exc}", file=sys.stderr)
        return 2

    print(f"  created before the crash: {result['created_before_crash']}")
    print(f"  created after the resume: {result['created_after_resume']}")
    print(f"  operations in the journal: {result['operations_in_journal']}")
    print()
    if result["ok"]:
        print("  Resumed without creating a duplicate: every completed operation was recognised.")
    else:
        print(f"  DUPLICATES CREATED: {result['duplicates']}")

    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
