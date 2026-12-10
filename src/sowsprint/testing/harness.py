"""Run a named test scenario remotely, with a timeout, a cancellation and no orphans.

Why a dispatcher rather than a shell snippet
--------------------------------------------
The CI job that runs an end-to-end scenario has three failure modes that a shell one-liner handles
badly:

* **It hangs.** A pipeline waiting on a socket has no natural end, and a job that times out at the
  workflow level reports "cancelled" rather than "this scenario hung at step 3".
* **It is cancelled.** The workflow's ``cancel-in-progress`` kills the runner, and whatever the
  scenario started — a container, a server — keeps running, holding ports and disk.
* **It fails without saying where.** An exit code of 1 is not a diagnosis.

So every scenario runs in its own process group, is killed as a group on timeout or cancellation,
and reports its exit code, duration and tail of output. Container scenarios additionally register
their container and remove it in a ``finally`` that runs even when the run is interrupted.

What this does not do
---------------------
It does not retry. A flaky test that passes on the second attempt is a test whose failure nobody
investigates, and this harness exists to make failures investigable.

It is not a browser driver. It runs whatever command it is given, which may one day be Playwright and
is today the offline pipeline and the UI quality suite.
"""

from __future__ import annotations

import os
import signal
import subprocess
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from ..observability.logging import get_logger

log = get_logger(__name__)

#: How much of a scenario's output is kept. Enough to diagnose, bounded so a runaway process cannot
#: fill memory with its own logging.
OUTPUT_LIMIT = 20_000


class Outcome(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    CANCELLED = "cancelled"
    ERRORED = "errored"


@dataclass(frozen=True)
class Scenario:
    """One named thing to run."""

    name: str
    command: Sequence[str]
    timeout_seconds: float = 300.0
    #: Set for a scenario that starts a container, so cleanup knows what to remove.
    container_name: str = ""
    description: str = ""


@dataclass
class ScenarioResult:
    scenario: Scenario
    outcome: Outcome
    exit_code: int | None = None
    duration_seconds: float = 0.0
    output: str = ""
    #: True when the scenario started something that had to be cleaned up.
    cleaned_up: bool = False

    @property
    def passed(self) -> bool:
        return self.outcome is Outcome.PASSED

    def summary(self) -> str:
        detail = f" (exit {self.exit_code})" if self.exit_code is not None else ""
        cleaned = "" if not self.scenario.container_name else (" cleaned up" if self.cleaned_up else " NOT cleaned up")
        return f"{self.outcome.value}: {self.scenario.name} in {self.duration_seconds:.1f}s{detail}{cleaned}"


@dataclass
class DispatchReport:
    results: list[ScenarioResult] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return bool(self.results) and all(result.passed for result in self.results)

    def by_outcome(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for result in self.results:
            counts[result.outcome.value] = counts.get(result.outcome.value, 0) + 1
        return counts

    def render(self) -> str:
        lines = [f"Harness: {'passed' if self.passed else 'FAILED'} — {len(self.results)} scenario(s)"]
        lines += [f"  {result.summary()}" for result in self.results]
        return "\n".join(lines)

    def as_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "outcomes": self.by_outcome(),
            "scenarios": [
                {
                    "name": result.scenario.name,
                    "outcome": result.outcome.value,
                    "exit_code": result.exit_code,
                    "duration_seconds": round(result.duration_seconds, 3),
                    "cleaned_up": result.cleaned_up,
                    "output_tail": result.output[-2000:],
                }
                for result in self.results
            ],
        }


def _kill_group(process: subprocess.Popen) -> None:
    """Kill the process and everything it started.

    A scenario that spawns a container or a server leaves children behind if only the parent is
    killed, and those children are what make a cancelled job leave a mess.
    """
    if process.poll() is not None:
        return
    try:
        os.killpg(os.getpgid(process.pid), signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            process.kill()


def _cleanup_container(name: str) -> bool:
    """Remove a container if it exists. Returns True when nothing is left behind."""
    if not name:
        return True
    try:
        subprocess.run(
            ["docker", "rm", "-f", name], capture_output=True, text=True, timeout=60, check=False
        )
        listing = subprocess.run(
            ["docker", "ps", "-aq", "--filter", f"name={name}"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        return not (listing.stdout or "").strip()
    except (FileNotFoundError, subprocess.TimeoutExpired):
        # No docker available: nothing to clean, and claiming otherwise would be a lie.
        return False


def run_scenario(
    scenario: Scenario,
    *,
    cancelled: Callable[[], bool] | None = None,
    env: dict[str, str] | None = None,
) -> ScenarioResult:
    """Run one scenario, bounded by its timeout and by an optional cancellation signal."""
    started = time.monotonic()
    merged_env = {**os.environ, **(env or {})}
    try:
        process = subprocess.Popen(
            list(scenario.command),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            start_new_session=True,  # its own process group, so the kill reaches children
            env=merged_env,
        )
    except (FileNotFoundError, PermissionError) as exc:
        return ScenarioResult(
            scenario=scenario,
            outcome=Outcome.ERRORED,
            duration_seconds=time.monotonic() - started,
            output=f"could not start: {exc}",
        )

    outcome = Outcome.PASSED
    # Initialised before the loop: the cancellation path breaks without ever calling communicate(),
    # and a cancelled scenario would otherwise reach the result construction with `output` unbound.
    output = ""
    try:
        while True:
            if cancelled is not None and cancelled():
                outcome = Outcome.CANCELLED
                _kill_group(process)
                output, _ = process.communicate()
                break
            try:
                output, _ = process.communicate(timeout=0.5)
                break
            except subprocess.TimeoutExpired:
                if time.monotonic() - started > scenario.timeout_seconds:
                    outcome = Outcome.TIMED_OUT
                    _kill_group(process)
                    output, _ = process.communicate()
                    break
    finally:
        cleaned = _cleanup_container(scenario.container_name)

    exit_code = process.returncode
    if outcome is Outcome.PASSED and exit_code != 0:
        outcome = Outcome.FAILED

    result = ScenarioResult(
        scenario=scenario,
        outcome=outcome,
        exit_code=exit_code,
        duration_seconds=time.monotonic() - started,
        output=(output or "")[-OUTPUT_LIMIT:],
        cleaned_up=cleaned,
    )
    log.info(
        "harness.scenario",
        name=scenario.name,
        outcome=outcome.value,
        exit_code=exit_code,
        duration=round(result.duration_seconds, 2),
    )
    return result


def dispatch(
    scenarios: Sequence[Scenario],
    *,
    cancelled: Callable[[], bool] | None = None,
    env: dict[str, str] | None = None,
) -> DispatchReport:
    """Run scenarios in order, stopping at the first failure.

    Stopping early is deliberate: a later scenario's failure after an earlier one is usually noise,
    and a report full of secondary failures hides the primary one. The remaining scenarios are
    recorded as cancelled so the report says what was not run.
    """
    report = DispatchReport()
    for index, scenario in enumerate(scenarios):
        if cancelled is not None and cancelled():
            for remaining in scenarios[index:]:
                report.results.append(
                    ScenarioResult(
                        scenario=remaining,
                        outcome=Outcome.CANCELLED,
                        output="not started: an earlier scenario failed or the run was cancelled",
                    )
                )
            break
        result = run_scenario(scenario, cancelled=cancelled, env=env)
        report.results.append(result)
        if not result.passed:
            for remaining in scenarios[index + 1 :]:
                report.results.append(
                    ScenarioResult(
                        scenario=remaining,
                        outcome=Outcome.CANCELLED,
                        output=f"not started: {result.scenario.name} {result.outcome.value}",
                    )
                )
            break
    return report
