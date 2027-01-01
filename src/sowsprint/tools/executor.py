"""Tool-call execution and reporting.

Execution is strictly sequential and failure-isolated: one rejected issue must not
abort the remaining backlog. Results are collected so the UI can show, per call, both
the request payload and the response — which is what makes dry-run mode a genuine
review tool rather than a stub.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import partial
from typing import Any

from ..observability.logging import get_logger
from ..storage.store import OperationStatus
from .journal import Journal, Outcome, operation_key
from .planner import ToolCallPlan
from .registry import ToolExecutionResult, ToolRegistry

log = get_logger(__name__)

#: Issue #451 (R-2): the historical non-Workspace raw-confirmation live path is retired by default.
#: It can be re-enabled only for an explicitly trusted legacy Scenario A deployment, never in
#: production.  Values are 1/true/yes/on.
LEGACY_RAW_PROVISIONING_ENV = "SOWSPRINT_ENABLE_LEGACY_RAW_PROVISIONING_CONFIRMATION"
LEGACY_RAW_PROVISIONING_DISABLED = "legacy_raw_provisioning_disabled"
#: Issue #454 (L-5): a dry-run executor must never drive live adapters.  This code is returned when
#: the registry is found to contain a live connector despite ``dry_run=True`` (mode desync).
TOOL_EXECUTOR_MODE_MISMATCH = "tool_executor_mode_mismatch"


class ToolExecutorConfigurationError(RuntimeError):
    """The executor's dry-run flag disagrees with the registry it was given (fail closed)."""


def _explicit_dry_run(obj: Any) -> bool | None:
    """Read an object's explicit ``dry_run`` mode marker.

    Returns ``True`` only for the literal boolean ``True``, ``False`` for an explicit non-dry
    (or unreadable/invalid) marker, and ``None`` when no marker is present.  Truthy impostors such
    as the string ``"false"`` or a non-boolean value never prove safety.
    """
    try:
        marker = obj.dry_run
    except AttributeError:
        return None
    except Exception:
        return False
    try:
        value = marker() if callable(marker) else marker
    except Exception:
        return False
    return value is True


def _bound_handler_owner(handler: Any) -> Any:
    """The connector-like owner of a bound handler or ``functools.partial`` chain, if any."""
    current = handler
    for _ in range(8):
        owner = getattr(current, "__self__", None)
        if owner is not None:
            return owner
        if not isinstance(current, partial):
            return None
        current = current.func
    return None


def _handler_is_proven_dry_run(handler: Any) -> bool:
    """Whether one handler is explicitly proven to be dry-run/side-effect-free.

    Issue #456 (R-454-B): only an explicit mode-bearing owner (a connector whose ``dry_run`` is
    literally ``True``) or a handler that itself carries that explicit marker is proven safe.
    Plain functions, lambdas and decorators are opaque: they may wrap a live connector, so they
    fail closed instead of being guessed safe by reflection.  ``functools.partial`` around a proven
    handler is transparent; its argument binding adds no I/O of its own.
    """
    if not callable(handler):
        return False
    owner = _bound_handler_owner(handler)
    if owner is not None:
        return _explicit_dry_run(owner) is True
    target = handler
    for _ in range(8):
        if not isinstance(target, partial):
            break
        target = target.func
    return _explicit_dry_run(target) is True


def registry_has_live_adapters(registry: Any) -> bool:
    """Whether a registry is live, or cannot be proven safe for dry-run execution.

    The executor's ``dry_run`` flag and the adapters' ``dry_run`` property were independent
    inputs.  ``ToolExecutor(live_registry, dry_run=True)`` therefore skipped every publication
    gate while the connector still wrote to the external system (issue #454 L-5).

    The contract is deliberately conservative (Issue #456 R-454-B):

    * a registry may explicitly declare ``dry_run=True`` itself (custom/test registries), which is
      an opt-in mode contract; a false/invalid declaration is treated as live;
    * otherwise the registry must expose a callable ``all()`` enumerating every handler, and every
      handler must be proven dry-run through its bound owner or an explicit handler marker;
    * plain functions, lambdas, decorated wrappers and other unproven callables are treated as
      live because they may close over a side-effectful connector;
    * a missing, raising or non-enumerable ``all()``, or a marker read that fails, is treated as
      live (fail closed).

    An empty ``all()`` listing is safe because no handler can be invoked.  This does not replace
    the publication/provisioning gate for real live execution and does not defend against
    arbitrary in-process code that holds a live connector directly.
    """
    registry_marker = _explicit_dry_run(registry)
    if registry_marker is True:
        return False
    if registry_marker is False:
        return True
    try:
        all_tools = getattr(registry, "all", None)
    except Exception:
        return True
    if not callable(all_tools):
        return True
    try:
        specs = list(all_tools())
    except Exception:
        return True
    for spec in specs:
        try:
            handler = getattr(spec, "handler", None)
        except Exception:
            return True
        if not _handler_is_proven_dry_run(handler):
            return True
    return False


@dataclass
class IntegrationReport:
    """Aggregated outcome of one tool-call batch."""

    target: str = "jira"
    dry_run: bool = True
    results: list[ToolExecutionResult] = field(default_factory=list)
    #: Maps a blueprint epic key to the Jira key it was created under, so stories can
    #: be linked even when the planner could not know the generated key in advance.
    key_map: dict[str, str] = field(default_factory=dict)
    #: Set when the batch was refused before anything was sent. A refused report is not a
    #: failed one: nothing was attempted, and the reason is a policy decision rather than an
    #: error from a destination. The interface says "blocked", not "failed", because those
    #: send a reader to different places.
    refused_reason: str = ""
    refused_code: str | None = None
    #: R3.4: what happened to each operation, bucketed so a reader can tell "created by this
    #: run" from "already existed" from "we do not know". A single created/failed pair cannot
    #: express the third, and the third is the one that needs a human.
    journal: Any | None = None

    @property
    def refused(self) -> bool:
        return bool(self.refused_code) and not self.results

    @property
    def created(self) -> list[ToolExecutionResult]:
        return [result for result in self.results if result.ok]

    @property
    def failed(self) -> list[ToolExecutionResult]:
        return [result for result in self.results if not result.ok]

    @property
    def created_count(self) -> int:
        return len(self.created)

    @property
    def failed_count(self) -> int:
        return len(self.failed)

    def summary(self) -> str:
        mode = "dry-run" if self.dry_run else "live"
        if not self.results:
            return "No tool calls were planned."
        return (
            f"{self.created_count} call(s) succeeded, {self.failed_count} failed "
            f"against {self.target} ({mode})."
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "target": self.target,
            "dry_run": self.dry_run,
            "summary": self.summary(),
            "created": [
                {
                    "tool": result.tool,
                    "key": result.resource_key,
                    "url": result.resource_url,
                }
                for result in self.created
            ],
            "failed": [
                {"tool": result.tool, "error": result.error} for result in self.failed
            ],
        }


class ToolExecutor:
    """Runs a planned tool-call batch through the registry."""

    #: Argument names whose values may be a caller-side reference that must be
    #: rewritten to a real resource key once the referenced call has executed.
    #: Arguments whose value may be a reference to a key generated earlier in the run.
    #:
    #: `project_key` belongs here because workspace creation may allocate a different key
    #: from the one the planner proposed — a second run for the same client steps over the
    #: taken key rather than writing into the first run's project. Without this, every
    #: issue would still name the proposed key and fail on a project that does not exist.
    REFERENCE_ARGUMENTS = ("parent_key", "project_key")

    def __init__(
        self,
        registry: ToolRegistry,
        *,
        dry_run: bool = True,
        run_id: str = "",
        store: Any | None = None,
        workspace_config: Any | None = None,
        auth_context: Any | None = None,
        allow_legacy_raw_confirmation: bool | None = None,
    ) -> None:
        self.registry = registry
        #: Issue #451 (R-2): explicit legacy Scenario A opt-in.  ``None`` reads the environment
        #: switch; ``True`` still fails closed in the production environment.  The default is off.
        self.allow_legacy_raw_confirmation = allow_legacy_raw_confirmation
        #: Optional explicit Workspace store configuration for the Issue #449 live-provisioning
        #: boundary.  When omitted, the process environment (``SOWSPRINT_WORKSPACE_*``) is used.
        self.workspace_config = workspace_config
        #: Optional trusted server-side account context for the same boundary; the default resolves
        #: ``SOWSPRINT_AUTH_USERS`` through the process settings.
        self.auth_context = auth_context
        #: R3: the journal keys every operation by run. A default keeps standalone use possible
        #: without pretending the keys are meaningful across runs.
        self.run_id = run_id or "run-standalone"
        self.store = store
        # The executor must know the mode, not infer it from the adapters. It inferred
        # nothing before — `dry_run` stayed at its default of True while the adapters read the
        # setting themselves, so the layer that decides whether to write had no idea whether
        # writing was allowed.
        self.dry_run = dry_run
        # Issue #454 (L-5): reject a mode-desynced direct construction.  AgentNodes builds both
        # the registry and this flag from the same settings, so normal wiring stays consistent;
        # a caller cannot pair a live registry with dry_run=True and skip the gate.
        if self.dry_run and registry_has_live_adapters(self.registry):
            raise ToolExecutorConfigurationError(
                "ToolExecutor was constructed with dry_run=True but its registry is not proven "
                "dry-run: it contains a live connector or an uninspectable handler/listing. "
                "Construct the registry and executor from the same settings; live execution must "
                "pass through the publication/provisioning gate."
            )

    def _legacy_raw_confirmation_allowed(self) -> bool:
        """Whether the retired non-Workspace raw-confirmation path is explicitly allowed.

        Issue #451 (R-2): fail closed by default.  An operator must explicitly set the legacy
        Scenario A switch (or pass ``allow_legacy_raw_confirmation=True``) on a non-production
        process.  The production environment always refuses, even if the flag is set.
        """
        try:
            from ..config import get_settings

            environment = get_settings().environment
        except Exception:
            # An unresolvable environment is treated as fail-closed.
            return False
        if environment == "production":
            return False
        if self.allow_legacy_raw_confirmation is not None:
            return bool(self.allow_legacy_raw_confirmation)
        raw = (os.environ.get(LEGACY_RAW_PROVISIONING_ENV) or "").strip().lower()
        return raw in {"1", "true", "yes", "on"}

    def execute(
        self, plan: ToolCallPlan, *, decision: Any | None = None, run_id: str = "", revision: str = ""
    ) -> IntegrationReport:
        """Execute every planned call in order, isolating failures.

        Release 2.1: a live batch requires a publication decision that allows it.

        The check is here, in the one place every write passes through, rather than in the
        graph. A rule in the router is a rule the CLI, the API and a resumed checkpoint each
        have to remember; this one cannot be routed around, because routing around it means
        not calling the executor at all.

        Dry-run is unaffected — it validates and sends nothing, so there is nothing to gate.


        Key resolution: a caller cannot know the key Jira will generate for an epic
        that does not exist yet, so the planner tags each issue with a ``client_ref``
        and later calls reference that ref as ``parent_key``. As each call succeeds the
        mapping ``client_ref -> real key`` is recorded and substituted into subsequent
        arguments. Without this, a live run would file every story against a
        non-existent parent.
        """
        # Issue #454 (L-5): also re-check at execution time.  A connector's settings can change
        # after construction; a dry-run executor must never call a now-live adapter.
        if self.dry_run and registry_has_live_adapters(self.registry):
            log.warning("tools.executor_mode_mismatch", run_id=run_id or self.run_id)
            blocked = IntegrationReport()
            blocked.refused_reason = (
                "The executor is in dry-run mode but its registry is not proven dry-run: it "
                "contains a live connector or an uninspectable handler/listing. Refusing to "
                "execute; configure the registry and executor consistently so live execution "
                "passes through the trusted publication/provisioning gate."
            )
            blocked.refused_code = TOOL_EXECUTOR_MODE_MISMATCH
            return blocked

        if not self.dry_run:
            from ..policy import PublicationMode, evaluate_publication

            resolved = decision
            if resolved is None:
                # No decision supplied means nobody established that publishing is allowed.
                # Defaulting to "go ahead" is exactly the defect this release exists to fix.
                resolved = evaluate_publication(mode=PublicationMode.LIVE, audit_passed=None)
            if not resolved.allowed:
                log.warning(
                    "tools.publication_blocked",
                    code=getattr(resolved.code, "value", resolved.code),
                    reason=resolved.reason,
                )
                blocked = IntegrationReport()
                blocked.refused_reason = resolved.reason
                blocked.refused_code = getattr(resolved.code, "value", resolved.code)
                return blocked

            # #298: an approved revision may be published, but writing to external systems needs a second,
            # explicit confirmation bound to that same revision. Unknown state is never a confirmation.
            from ..provisioning import ProvisioningLedger

            effective_run = run_id or self.run_id
            # Issue #449 remediation (F-1): for a Workspace-managed run the raw ProvisioningLedger
            # row is not enough.  The live boundary consumes the trusted Workspace publication gate:
            # current revision/digest, session-bound + server-verifiable approval and provisioning
            # proofs, trusted roles and the full audit-trail integrity check.
            try:
                from ..workspace.live_boundary import (
                    evaluate_workspace_live_gate,
                    workspace_run_managed,
                )

                managed, workspace_error = workspace_run_managed(effective_run, self.workspace_config)
                if workspace_error:
                    log.warning(
                        "tools.workspace_live_gate_unavailable",
                        run_id=effective_run,
                        error=workspace_error,
                    )
                    blocked = IntegrationReport()
                    blocked.refused_reason = (
                        "The Workspace store that manages this run could not be verified: "
                        + workspace_error
                    )
                    blocked.refused_code = "workspace_store_unreadable"
                    return blocked
            except Exception as exc:  # a missing/broken gate is never an authorisation
                log.warning("tools.workspace_live_gate_unavailable", run_id=effective_run, error=str(exc))
                blocked = IntegrationReport()
                blocked.refused_reason = (
                    "The trusted Workspace live-provisioning gate is unavailable; no external "
                    "system was called."
                )
                blocked.refused_code = "workspace_gate_unavailable"
                return blocked

            if managed:
                gate = evaluate_workspace_live_gate(
                    effective_run,
                    revision=revision,
                    require_provisioning=True,
                    config=self.workspace_config,
                    auth_context=self.auth_context,
                )
                if not gate.allowed:
                    log.warning(
                        "tools.workspace_provisioning_blocked",
                        run_id=effective_run,
                        revision=revision,
                        code=gate.code,
                        reason=gate.reason,
                    )
                    blocked = IntegrationReport()
                    blocked.refused_reason = (
                        "Workspace-managed live provisioning requires the trusted publication gate "
                        f"({gate.code}): {gate.reason} No external system was called."
                    )
                    blocked.refused_code = gate.code
                    return blocked
            else:
                # Issue #451 (R-2): a non-Workspace run id must not silently fall back to the raw
                # ProvisioningLedger path.  The legacy Scenario A compatibility path is retired by
                # default and requires an explicit, non-production opt-in.
                if not self._legacy_raw_confirmation_allowed():
                    log.warning(
                        "tools.legacy_provisioning_path_refused",
                        run_id=effective_run,
                        revision=revision,
                    )
                    blocked = IntegrationReport()
                    blocked.refused_reason = (
                        "This run is not managed by the configured Workspace store, and the legacy "
                        "raw-confirmation provisioning path is disabled. Workspace-managed runs "
                        "must use the trusted session-bound publication/provisioning gate; the "
                        "legacy Scenario A path requires an explicit legacy opt-in and is never "
                        "allowed in production. No external system was called."
                    )
                    blocked.refused_code = LEGACY_RAW_PROVISIONING_DISABLED
                    return blocked
                confirmed = False
                try:
                    ledger = ProvisioningLedger(
                        os.environ.get("SOWSPRINT_PROVISIONING_DB", "data/provisioning.db")
                    )
                    confirmed = bool(
                        effective_run and revision and ledger.confirmed(effective_run, revision)
                    )
                except Exception as exc:  # unreadable ledger -> not confirmed
                    log.warning("tools.provisioning_confirmation_unavailable", error=str(exc))
                if not confirmed:
                    log.warning(
                        "tools.provisioning_not_confirmed", run_id=effective_run, revision=revision
                    )
                    blocked = IntegrationReport()
                    blocked.refused_reason = (
                        "Provisioning needs an explicit confirmation for this exact revision; approval alone does not "
                        "authorise writing to external systems."
                    )
                    blocked.refused_code = "provisioning_not_confirmed"
                    return blocked

        report = IntegrationReport()
        journal = Journal(run_id or self.run_id, store=self.store)
        report.journal = journal

        for index, call in enumerate(plan.calls, start=1):
            arguments = dict(call.arguments)

            # Resolve any reference pointing at a key generated earlier in this run.
            for argument_name in self.REFERENCE_ARGUMENTS:
                reference = arguments.get(argument_name)
                if isinstance(reference, str) and reference in report.key_map:
                    arguments[argument_name] = report.key_map[reference]

            key = operation_key(self.run_id, call.tool, call.arguments, index)

            # R3 blocker, addendum 01: consult the journal BEFORE sending.
            #
            # The journal recorded outcomes and the executor never read them, so a replay after
            # a Notion refusal sent the Jira project creation again — the record existed and the
            # behaviour ignored it. An operation that already succeeded is not repeated; its
            # saved identifier is substituted so dependent calls still resolve.
            prior = journal.outcome_of(key)
            if prior in (Outcome.EXISTING, Outcome.CREATED):
                saved = journal.steps.get(key) or journal.stored_step(key)
                step = journal.claim(key, call.tool, arguments=call.arguments, ordinal=index)
                journal.already_present(
                    step,
                    external_id=getattr(saved, "external_id", ""),
                    external_url=getattr(saved, "external_url", ""),
                )
                if getattr(saved, "external_id", ""):
                    for identifier in (
                        call.arguments.get("client_ref"),
                        call.arguments.get("summary"),
                        call.arguments.get("title"),
                        call.arguments.get("project_key"),
                    ):
                        if isinstance(identifier, str) and identifier:
                            report.key_map.setdefault(identifier, saved.external_id)
                report.results.append(
                    ToolExecutionResult(
                        tool=call.tool,
                        ok=True,
                        dry_run=self.dry_run,
                        request=arguments,
                        resource_key=getattr(saved, "external_id", ""),
                        resource_url=getattr(saved, "external_url", ""),
                        error_code="already_done",
                    )
                )
                log.info("tools.skipped_completed", tool=call.tool, key=key)
                continue

            step = journal.claim(key, call.tool, arguments=call.arguments, ordinal=index)

            # R3.3: a dependent call whose predecessor did not succeed is not attempted. Running
            # it would either fail at the destination or succeed against the wrong parent.
            unsatisfied = self._unsatisfied_dependency(call, arguments, report)
            if unsatisfied:
                journal.blocked(step, blocker=unsatisfied)
                report.results.append(
                    ToolExecutionResult(
                        tool=call.tool,
                        ok=False,
                        request=arguments,
                        error=f"blocked: {unsatisfied} did not succeed",
                        error_code=OperationStatus.SKIPPED.value,
                    )
                )
                continue

            result = self.registry.execute(call.tool, arguments)
            self._record_outcome(journal, step, result)
            report.results.append(result)

            if result.ok and result.resource_key:
                # Index the new key by every identifier a later call could use to
                # reference it: the explicit client_ref, the summary, and the project
                # key for workspace creation.
                identifiers = [
                    call.arguments.get("client_ref"),
                    call.arguments.get("summary"),
                    call.arguments.get("title"),
                ]
                if call.tool == "create_jira_project_workspace":
                    identifiers.append(call.arguments.get("project_key"))
                    report.target = "jira"
                if call.tool == "create_notion_page":
                    report.target = "jira+notion"

                for identifier in identifiers:
                    if isinstance(identifier, str) and identifier:
                        report.key_map.setdefault(identifier, result.resource_key)

            log.info(
                "tools.executed",
                index=index,
                tool=call.tool,
                ok=result.ok,
                dry_run=result.dry_run,
                key=result.resource_key,
                client_ref=call.arguments.get("client_ref", ""),
                resolved_parent=arguments.get("parent_key", ""),
            )

        if report.results:
            report.dry_run = all(result.dry_run for result in report.results)
        return report

    def _unsatisfied_dependency(
        self, call: Any, arguments: dict[str, Any], report: IntegrationReport
    ) -> str:
        """Name the object this call needs that was never created.

        Only `parent_key` counts. It is the one argument that refers to something an earlier call
        in *this batch* had to create — R3.3's "epic before issue". `project_key` looks similar
        and is not: on an issue it names a destination that normally already exists, and blocking
        on it would refuse every plan that writes into a project it did not create this time.

        A `parent_key` still holding a planner-side label after resolution refers to an epic that
        was never made. Reporting that as a blocked dependency is more useful than letting the
        destination reject the field — the reader learns which object is missing rather than
        which argument was malformed.
        """
        reference = call.arguments.get("parent_key")
        if not isinstance(reference, str) or not reference:
            return ""
        if arguments.get("parent_key") != reference:
            return ""  # resolved to a real key
        if reference in report.key_map:
            return ""
        return f"parent_key={reference}"

    def _record_outcome(self, journal: Journal, step: Any, result: ToolExecutionResult) -> None:
        """Translate one tool result into a journal verdict.

        The distinction that matters: a timeout is *not* a failure. The destination may have
        accepted the request and lost the response, and recording that as failed is what invites
        the retry that duplicates it.
        """
        if result.ok:
            if result.resource_key:
                journal.succeeded(
                    step, external_id=result.resource_key, external_url=result.resource_url
                )
            else:
                journal.succeeded(step)
            return

        error = (result.error or "").lower()
        if any(token in error for token in ("timeout", "timed out", "read timeout", "connect")):
            journal.uncertain(step, error_code="timeout")
        elif "exists" in error or "duplicate" in error:
            # The destination already has it. That is success for this batch's purposes.
            journal.already_present(step)
        else:
            journal.failed(step, error_code=(result.error or "error")[:80], detail=result.error or "")

    def preview(self, plan: ToolCallPlan) -> list[dict[str, Any]]:
        """Describe the batch without executing it, for the approval prompt."""
        return [
            {
                "index": index,
                "tool": call.tool,
                "summary": call.arguments.get("summary")
                or call.arguments.get("title")
                or call.arguments.get("project_key", ""),
                "issue_type": call.arguments.get("issue_type", ""),
                "parent_key": call.arguments.get("parent_key", ""),
                "story_points": call.arguments.get("story_points"),
                "rationale": call.rationale,
            }
            for index, call in enumerate(plan.calls, start=1)
        ]
