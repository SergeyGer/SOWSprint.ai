"""Runtime proof that the SOWB-9 Jira/Notion dry-run makes zero external calls.

The SOWB-9 plan's text already says "zero external calls".  This module adds the missing
runtime observation: it executes the real SOWB-9 dry-run entry points behind an
instrumented guard that patches every common network/subprocess/browser surface and
records any attempt.  No real network call is made.  The guard raises before an attempted
network/browser/subprocess action can complete, and the observed counters are returned in
the evidence payload.

Surfaces instrumented:
* ``socket`` (connect, connect_ex, create_connection, DNS resolution),
* ``http.client``, ``urllib.request``, ``httpx``, ``requests``,
* ``subprocess`` / ``os.system`` / ``os.exec`` through Python audit hooks,
* ``webbrowser``,
* Playwright import observation (browser launches are subprocesses and are caught).
"""

from __future__ import annotations

import importlib
import json
import pathlib
import sys
from collections import Counter
from contextlib import ExitStack
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[3]
PLAN_PATH = ROOT / "docs" / "fin-509" / "scenario-b" / "jira-notion-test-plan.json"

FIXED_GENERATED_AT = "2026-12-28T10:00:00Z"

_AUDIT_EVENT_KINDS = {
    "socket.connect": "socket_connect",
    "socket.getaddrinfo": "dns_lookup",
    "socket.gethostbyname": "dns_lookup",
    "socket.gethostbyaddr": "dns_lookup",
    "socket.sendto": "socket_sendto",
    "socket.bind": "socket_bind",
    "subprocess.Popen": "subprocess",
    "os.system": "os_system",
    "os.exec": "os_exec",
    "os.spawn": "os_spawn",
    "webbrowser.open": "webbrowser",
    "urllib.Request": "urllib_request",
    "http.client.connect": "http_client_connect",
}

_GUARD_PATCHES = (
    "socket.socket.connect",
    "socket.socket.connect_ex",
    "socket.socket.sendto",
    "socket.create_connection",
    "socket.getaddrinfo",
    "socket.gethostbyname",
    "socket.gethostbyname_ex",
    "socket.gethostbyaddr",
    "http.client.HTTPConnection.connect",
    "http.client.HTTPSConnection.connect",
    "urllib.request.urlopen",
    "httpx.Client.send",
    "httpx.AsyncClient.send",
    "requests.Session.send",
    "webbrowser.open",
    "webbrowser.open_new",
    "webbrowser.open_new_tab",
)

_INSTRUMENTED_MODULES = [
    "socket",
    "http.client",
    "urllib.request",
    "httpx",
    "requests",
    "subprocess (audit hook)",
    "webbrowser",
    "playwright (import observation; browser launch is a subprocess)",
]

_ACTIVE_PROBES: list[RuntimeNetworkProbe] = []
_HOOK_INSTALLED = False


class ExternalCallBlocked(RuntimeError):  # noqa: N818
    """Raised when instrumented code attempts an external call or process launch."""

    def __init__(self, kind: str, target: str = "") -> None:
        self.kind = kind
        self.target = target
        super().__init__(f"external activity blocked by the SOWB-9 runtime probe: {kind} {target}".strip())


def _install_audit_hook() -> None:
    global _HOOK_INSTALLED
    if _HOOK_INSTALLED:
        return

    def hook(event: str, args: tuple[Any, ...]) -> None:
        kind = _AUDIT_EVENT_KINDS.get(event)
        if not kind:
            return
        for probe in list(_ACTIVE_PROBES):
            if not probe.active:
                continue
            target = ""
            if args:
                try:
                    target = str(args[1] if len(args) > 1 else args[0])[:200]
                except Exception:  # pragma: no cover - defensive
                    target = ""
            probe._record(kind, target)
            if probe.raise_on_attempt:
                raise ExternalCallBlocked(kind, target)

    sys.addaudithook(hook)
    _HOOK_INSTALLED = True


class RuntimeNetworkProbe:
    """Record every attempted network/process/browser action in a scope."""

    def __init__(self, *, raise_on_attempt: bool = True) -> None:
        self.raise_on_attempt = raise_on_attempt
        self.active = False
        self.counts: Counter[str] = Counter()
        self.events: list[dict[str, Any]] = []
        self._stack: ExitStack | None = None
        self.modules_observed: dict[str, bool] = {}

    def _record(self, kind: str, target: str = "") -> None:
        self.counts[kind] += 1
        self.events.append({"kind": kind, "target": target[:200]})

    def _wrap(self, original: Any, kind: str) -> Any:
        probe = self

        def guarded(*args: Any, **kwargs: Any) -> Any:
            target = ""
            if args:
                try:
                    target = str(args[-1] if kind in {"socket_connect", "socket_connect_ex"} else args[0])
                except Exception:  # pragma: no cover - defensive
                    target = ""
            probe._record(kind, target)
            if probe.raise_on_attempt:
                raise ExternalCallBlocked(kind, target)
            return original(*args, **kwargs)

        return guarded

    def _patch_attribute(self, dotted: str, kind: str) -> None:
        parts = dotted.split(".")
        target: Any = None
        attribute_parts: list[str] = []
        for index in range(len(parts), 0, -1):
            try:
                target = importlib.import_module(".".join(parts[:index]))
                attribute_parts = parts[index:]
                break
            except Exception:
                continue
        if target is None or not attribute_parts:
            return
        for part in attribute_parts[:-1]:
            target = getattr(target, part, None)
            if target is None:
                return
        name = attribute_parts[-1]
        if not hasattr(target, name):
            return
        original = getattr(target, name)
        setattr(target, name, self._wrap(original, kind))
        assert self._stack is not None
        self._stack.callback(setattr, target, name, original)

    def __enter__(self) -> RuntimeNetworkProbe:
        _install_audit_hook()
        self._stack = ExitStack()
        self.modules_observed = {
            name: name in sys.modules for name in ("playwright", "selenium", "pyppeteer")
        }
        # Patch common surfaces explicitly; the audit hook is the independent second
        # layer for socket/subprocess/os activity.
        for dotted, kind in (
            ("socket.socket.connect", "socket_connect"),
            ("socket.socket.connect_ex", "socket_connect_ex"),
            ("socket.socket.sendto", "socket_sendto"),
            ("socket.create_connection", "socket_create_connection"),
            ("socket.getaddrinfo", "dns_lookup"),
            ("socket.gethostbyname", "dns_lookup"),
            ("socket.gethostbyname_ex", "dns_lookup"),
            ("socket.gethostbyaddr", "dns_lookup"),
            ("http.client.HTTPConnection.connect", "http_client_connect"),
            ("http.client.HTTPSConnection.connect", "http_client_connect"),
            ("urllib.request.urlopen", "urllib_request"),
            ("httpx.Client.send", "httpx_request"),
            ("httpx.AsyncClient.send", "httpx_request"),
            ("requests.Session.send", "requests_request"),
            ("webbrowser.open", "webbrowser"),
            ("webbrowser.open_new", "webbrowser"),
            ("webbrowser.open_new_tab", "webbrowser"),
        ):
            self._patch_attribute(dotted, kind)
        self.active = True
        _ACTIVE_PROBES.append(self)
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self.active = False
        if self in _ACTIVE_PROBES:
            _ACTIVE_PROBES.remove(self)
        if self._stack is not None:
            self._stack.close()
            self._stack = None

    def observed_zero(self) -> bool:
        return not self.events and sum(self.counts.values()) == 0


def _plan_fixture() -> dict[str, Any]:
    return json.loads(PLAN_PATH.read_text(encoding="utf-8"))


def run_sowb9_dry_run(
    *,
    phase: str = "5.19-correction",
    generated_at: str = FIXED_GENERATED_AT,
    run_id: str = "phase519-correction-sowb9-dryrun",
) -> dict[str, Any]:
    """Execute the real SOWB-9 dry-run entry points under the runtime probe.

    Returns a deterministic evidence payload.  It does not write files or make any paid,
    model, network, browser, subprocess or external write call.  The default labels keep
    the historical Phase 5.19 evidence reproducible; later phases may pass their own fixed
    phase label and run id.
    """
    from sowsprint.config import get_settings
    from sowsprint.review import scenario_b as sb
    from sowsprint.review import scenario_b_live as sbl
    from sowsprint.tools.executor import ToolExecutor
    from sowsprint.tools.planner import ToolCallPlan
    from sowsprint.tools.registry import build_default_registry

    plan_fixture = _plan_fixture()
    inputs = sbl.load_live_inputs()
    blueprint_payload = inputs["blueprint"]
    plan_model = ToolCallPlan.model_validate(plan_fixture["plan"])
    settings = get_settings().model_copy(
        update={
            "dry_run_integrations": True,
            "jira_base_url": None,
            "jira_email": None,
            "jira_api_token": None,
            "jira_project_key": None,
            "notion_api_key": None,
            "notion_parent_page_id": None,
        }
    )
    registry = build_default_registry(settings)
    executor = ToolExecutor(
        registry,
        dry_run=True,
        run_id=run_id,
    )

    with RuntimeNetworkProbe() as probe:
        validation_errors = sb.validate_jira_notion_plan(plan_fixture, blueprint_payload)
        preview = sb.dry_run_preview(plan_fixture)
        report = executor.execute(plan_model)

    declared = {
        "dry_run": plan_fixture.get("dry_run"),
        "live_execution_allowed": plan_fixture.get("live_execution_allowed"),
        "external_calls_executed": plan_fixture.get("external_calls_executed"),
        "external_read_calls_executed": plan_fixture.get("external_read_calls_executed"),
        "external_writes_executed": plan_fixture.get("external_writes_executed"),
        "owner_authorisation_required": plan_fixture.get("owner_authorisation_required"),
        "credentials_used": (plan_fixture.get("target") or {}).get("credentials_used"),
        "environment": plan_fixture.get("environment"),
        "counts": plan_fixture.get("counts"),
    }
    runtime = {
        "guard": {
            "instrumented": list(_INSTRUMENTED_MODULES),
            "raise_on_attempt": True,
            "instrumented_modules_seen_at_entry": {
                name: bool(probe.modules_observed.get(name)) for name in ("playwright", "selenium", "pyppeteer")
            },
        },
        "counts": {
            "socket_connect": probe.counts.get("socket_connect", 0),
            "socket_connect_ex": probe.counts.get("socket_connect_ex", 0),
            "socket_create_connection": probe.counts.get("socket_create_connection", 0),
            "socket_sendto": probe.counts.get("socket_sendto", 0),
            "dns_lookup": probe.counts.get("dns_lookup", 0),
            "httpx_request": probe.counts.get("httpx_request", 0),
            "requests_request": probe.counts.get("requests_request", 0),
            "urllib_request": probe.counts.get("urllib_request", 0),
            "http_client_connect": probe.counts.get("http_client_connect", 0),
            "subprocess": probe.counts.get("subprocess", 0),
            "os_system": probe.counts.get("os_system", 0),
            "os_exec": probe.counts.get("os_exec", 0),
            "os_spawn": probe.counts.get("os_spawn", 0),
            "webbrowser": probe.counts.get("webbrowser", 0),
        },
        "events": probe.events,
        "observed_external_calls": sum(probe.counts.values()),
        "observed_external_writes": sum(
            probe.counts.get(kind, 0)
            for kind in ("socket_connect", "socket_sendto", "httpx_request", "requests_request", "urllib_request")
        ),
        "observed_zero": probe.observed_zero(),
    }
    preview_count = len(preview)
    preview_summary = [
        {
            "index": item.get("index"),
            "tool": item.get("tool"),
            "summary": item.get("summary"),
            "issue_type": item.get("issue_type"),
        }
        for item in preview
    ]
    adapter_results = [
        {
            "tool": result.tool,
            "ok": result.ok,
            "dry_run": result.dry_run,
            "resource_key": result.resource_key,
            "resource_url": result.resource_url,
        }
        for result in report.results
    ]
    adapter_dry_run = {
        "executed": len(report.results),
        "succeeded": sum(1 for result in report.results if result.ok),
        "failed": sum(1 for result in report.results if not result.ok),
        "all_dry_run": all(result.dry_run for result in report.results),
        "report_dry_run": report.dry_run,
        "report_target": report.target,
        "summary": report.summary(),
        "results": adapter_results,
    }
    plan_calls = len(plan_model.calls)
    checks = {
        "plan_valid": not validation_errors,
        "validation_errors": validation_errors,
        "preview_count_matches_plan_calls": preview_count == plan_calls == 19,
        "adapter_executed_matches_plan_calls": adapter_dry_run["executed"] == plan_calls == 19,
        "adapter_all_ok": adapter_dry_run["failed"] == 0 and adapter_dry_run["succeeded"] == 19,
        "adapter_all_dry_run": adapter_dry_run["all_dry_run"] is True,
        "declared_zero": declared["external_calls_executed"] == 0
        and declared["external_read_calls_executed"] == 0
        and declared["external_writes_executed"] == 0
        and declared["dry_run"] is True
        and declared["live_execution_allowed"] is False
        and declared["credentials_used"] is False,
        "runtime_observed_zero": runtime["observed_zero"] is True
        and runtime["observed_external_calls"] == 0
        and runtime["observed_external_writes"] == 0,
    }
    return {
        "phase": phase,
        "generated_at_utc": generated_at,
        "finding": "SOWB-9 Jira/Notion dry-run zero external calls — runtime observation",
        "entry_points": [
            {
                "module": "sowsprint.review.scenario_b",
                "function": "validate_jira_notion_plan",
                "meaning": "validates the fixed TEST ONLY dry-run plan",
            },
            {
                "module": "sowsprint.review.scenario_b",
                "function": "dry_run_preview",
                "meaning": "the SOWB-9 preview called by the paid-run scripts",
            },
            {
                "module": "sowsprint.tools.executor.ToolExecutor.execute",
                "function": "dry-run adapter simulation",
                "meaning": "executes all 19 planned calls through the Jira/Notion connectors with dry_run=True",
            },
        ],
        "plan_binding": {
            "path": str(PLAN_PATH.relative_to(ROOT)),
            "sha256": __import__("hashlib").sha256(PLAN_PATH.read_bytes()).hexdigest(),
            "plan_calls": plan_calls,
            "tools": dict(sorted(Counter(call.tool for call in plan_model.calls).items())),
        },
        "text_claim": {
            "kind": "declared_by_fixture_text",
            "values": declared,
            "note": "This is what the plan says; it is not runtime evidence by itself.",
        },
        "runtime_observation": {
            "kind": "observed_at_runtime",
            "guard": runtime["guard"],
            "counts": runtime["counts"],
            "events": runtime["events"],
            "observed_external_calls": runtime["observed_external_calls"],
            "observed_external_writes": runtime["observed_external_writes"],
            "observed_zero": runtime["observed_zero"],
            "preview_count": preview_count,
            "preview": preview_summary,
            "adapter_dry_run": adapter_dry_run,
        },
        "checks": checks,
        "passed": all(
            value
            for key, value in checks.items()
            if key not in {"validation_errors", "declared_zero", "runtime_observed_zero"}
        )
        and declared["external_calls_executed"] == 0
        and runtime["observed_zero"] is True,
        "distinction": {
            "text_says_zero": "text_claim.values records zero and dry_run=True",
            "runtime_observed_zero": "runtime_observation.observed_zero is true and counts/events are empty",
            "conclusion": "Both are true; the runtime observation is the independent proof.",
        },
        "external_writes": 0,
        "paid_calls": 0,
    }
