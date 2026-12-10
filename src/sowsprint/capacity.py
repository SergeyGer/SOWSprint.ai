"""What this deployment can actually carry, and when it stops being enough.

Why this is a module and not a paragraph
----------------------------------------
Concurrency limits are usually chosen by hope: pick a number that sounds sensible, notice the machine
swapping at 3 a.m., pick a smaller number. That works until the workload changes and nobody notices
the number stopped being true.

This module derives the limit from measurements — peak resident memory per run, measured, not
estimated — against the memory the host actually has after the operating system, the database and
the vector store have taken theirs.

The arithmetic is deliberately pessimistic
------------------------------------------
Peak memory is the **high-water mark**, not the average, because the moment a run needs its maximum is
the moment another run's maximum can collide with it. A limit derived from averages is a limit that
holds on average.

What is measured, and how
-------------------------
The benchmark runs each workload in a subprocess that reports its own peak RSS at exit. Measuring the
parent would report the parent's memory and miss everything the child allocated, which for a workload
that mostly allocates in children is most of it.
"""

from __future__ import annotations

import contextlib
import math
import threading
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Resource(str, Enum):
    MEMORY = "memory"
    CPU = "cpu"
    DISK = "disk"


@dataclass(frozen=True)
class Measurement:
    """One measured workload."""

    name: str
    peak_rss_mb: float
    wall_seconds: float
    cpu_seconds: float = 0.0
    disk_mb: float = 0.0
    concurrency: int = 1
    #: True for a workload the deployment actually serves. The test suite is measured too, but it is
    #: not what a concurrent user does, and deriving a serving limit from it makes the limit describe
    #: CI rather than production.
    serving: bool = True
    note: str = ""

    @property
    def peak_per_run_mb(self) -> float:
        """Peak memory attributable to one run when several ran at once.

        Divided rather than taken whole: a measurement of four concurrent runs reports the total, and
        treating that as the per-run cost would make the derived limit four times too small.
        """
        return self.peak_rss_mb / max(self.concurrency, 1)

    @property
    def wall_per_run_seconds(self) -> float:
        return self.wall_seconds / max(self.concurrency, 1)


@dataclass(frozen=True)
class HostBudget:
    """What the host has, minus what it needs for itself.

    ``reserved`` is not padding: the database, the vector store and the operating system need memory
    whether or not a run is in progress, and a limit that ignores them is a limit that swaps.
    """

    total_ram_mb: float
    #: Logical cores. A run that is CPU-bound cannot be made faster by starting more of them.
    cores: int = 4
    reserved_mb: float = 1024.0
    #: Fraction of the remaining memory a run may claim. Below 1.0 on purpose: the high-water mark of
    #: several runs is not the sum of their high-water marks, but it is closer to it than to the mean.
    headroom: float = 0.80

    @property
    def usable_mb(self) -> float:
        return max(0.0, (self.total_ram_mb - self.reserved_mb) * self.headroom)

    def max_concurrent_by_memory(self, peak_per_run_mb: float) -> int:
        if peak_per_run_mb <= 0:
            return 0
        return max(0, math.floor(self.usable_mb / peak_per_run_mb))

    def max_concurrent_by_cpu(self, occupancy: float, _unit: float = 1.0) -> int:
        """How many runs the cores can carry, given how many cores one run occupies.

        A run that occupies a full core fits ``cores`` times. A run that spends most of its wall time
        waiting — on a provider, on disk — occupies less and more of them fit.
        """
        if occupancy <= 0:
            return self.cores
        return max(1, math.floor(self.cores / occupancy))


@dataclass(frozen=True)
class CapacityThreshold:
    """A stated point past which the current host is not enough, and what to do about it."""

    resource: Resource
    limit: float
    action: str
    reason: str

    def breached(self, value: float) -> bool:
        return value > self.limit


@dataclass
class CapacityReport:
    """The verdict: the host as it stands, and the limits derived from the measurements."""

    host: HostBudget
    measurements: list[Measurement]
    thresholds: list[CapacityThreshold] = field(default_factory=list)

    #: The measurements that bound the answer. The largest is used rather than the average: one
    #: workload's high-water mark is enough to collide with another's.
    @property
    def serving_measurements(self) -> list[Measurement]:
        return [m for m in self.measurements if m.serving]

    @property
    def worst_peak_mb(self) -> float:
        return max((m.peak_per_run_mb for m in self.serving_measurements), default=0.0)

    @property
    def worst_wall_seconds(self) -> float:
        return max((m.wall_per_run_seconds for m in self.serving_measurements), default=0.0)

    @property
    def total_disk_mb(self) -> float:
        return sum(m.disk_mb for m in self.measurements)

    @property
    def worst_cpu_occupancy(self) -> float:
        """Cores a single run occupies, taken as the worst over measurements.

        Paired within each measurement on purpose. Taking the worst CPU from one workload and the
        worst wall from another produces a ratio that describes neither: the test suite runs for a
        minute while barely using the processor, and mixing it with an audit's CPU made the derived
        limit an artefact of the combination.
        """
        # Per-run CPU over the batch's wall time. The wall time is already shared by the batch, so
        # dividing it by the concurrency again double-counts: four parallel runs each taking 4.6 CPU
        # seconds finish in ~5.7 s of wall time, which is 0.8 cores each and not 3.2.
        values = [
            (m.cpu_seconds / max(m.concurrency, 1)) / max(m.wall_seconds, 1e-9)
            for m in self.serving_measurements
            if m.cpu_seconds > 0 and m.wall_seconds > 0
        ]
        return max(values, default=0.0)

    @property
    def max_concurrent_by_memory(self) -> int:
        return self.host.max_concurrent_by_memory(self.worst_peak_mb)

    @property
    def max_concurrent_by_cpu(self) -> int:
        return self.host.max_concurrent_by_cpu(self.worst_cpu_occupancy, 1.0)

    @property
    def max_concurrent(self) -> int:
        """The binding constraint, not the more flattering one.

        Memory and CPU are both real limits and neither implies the other: a memory-rich host can be
        core-poor, and taking the larger of the two numbers would be choosing the answer rather than
        computing it.
        """
        return min(self.max_concurrent_by_memory, self.max_concurrent_by_cpu)

    @property
    def breaches(self) -> list[CapacityThreshold]:
        values = {
            Resource.MEMORY: self.worst_peak_mb,
            Resource.CPU: self.worst_wall_seconds,
            Resource.DISK: self.total_disk_mb,
        }
        return [threshold for threshold in self.thresholds if threshold.breached(values[threshold.resource])]

    @property
    def sufficient(self) -> bool:
        return not self.breaches

    def describe(self) -> str:
        lines = [
            f"  host usable          {self.host.usable_mb:,.0f} MB "
            f"(of {self.host.total_ram_mb:,.0f}, reserve {self.host.reserved_mb:,.0f}, "
            f"headroom {self.host.headroom:.0%})",
            f"  worst peak per run   {self.worst_peak_mb:,.0f} MB",
            f"  worst wall per run   {self.worst_wall_seconds:,.1f} s",
            f"  cores                 {self.host.cores}",
            f"  concurrency by memory {self.max_concurrent_by_memory}",
            f"  concurrency by CPU    {self.max_concurrent_by_cpu}",
            f"  derived concurrency   {self.max_concurrent} (the binding one)",
            "",
            "  measurements",
        ]
        lines += [
            f"    {m.name:28} {m.peak_per_run_mb:7,.0f} MB  {m.wall_per_run_seconds:6.1f} s  "
            f"x{m.concurrency}{'' if m.serving else '  (not a serving workload)'}"
            for m in self.measurements
        ]
        if self.breaches:
            lines.append("")
            lines.append("  thresholds breached")
            lines += [f"    ! {b.resource.value}: {b.reason} → {b.action}" for b in self.breaches]
        else:
            lines.append("")
            lines.append("  every stated threshold holds on this host")
        return "\n".join(lines)

    def as_dict(self) -> dict[str, object]:
        return {
            "sufficient": self.sufficient,
            "max_concurrent": self.max_concurrent,
            "max_concurrent_by_memory": self.max_concurrent_by_memory,
            "max_concurrent_by_cpu": self.max_concurrent_by_cpu,
            "usable_mb": round(self.host.usable_mb, 1),
            "worst_peak_mb": round(self.worst_peak_mb, 1),
            "worst_wall_seconds": round(self.worst_wall_seconds, 2),
            "measurements": [
                {
                    "name": m.name,
                    "peak_rss_mb": round(m.peak_rss_mb, 1),
                    "peak_per_run_mb": round(m.peak_per_run_mb, 1),
                    "wall_seconds": round(m.wall_seconds, 2),
                    "concurrency": m.concurrency,
                    "note": m.note,
                }
                for m in self.measurements
            ],
            "breaches": [
                {"resource": b.resource.value, "limit": b.limit, "reason": b.reason, "action": b.action}
                for b in self.breaches
            ],
        }


#: Thresholds for the reference host. Each names what to do, not just that something is wrong: a
#: threshold without an action is a number somebody will look at and ignore.
#:
#: The wall-time limit is deliberately generous. A scoping run that takes longer than this is not a
#: capacity problem but a hung one, and conflating the two sends the investigation in the wrong
#: direction.
REFERENCE_THRESHOLDS: tuple[CapacityThreshold, ...] = (
    CapacityThreshold(
        resource=Resource.MEMORY,
        limit=2048.0,
        action="move inference to the lab host, which has the memory for a local model",
        reason="a single run at or above 2 GB leaves no room for a second on a 16 GB host",
    ),
    CapacityThreshold(
        resource=Resource.DISK,
        limit=200_000.0,
        action="add storage or shorten the artefact retention window",
        reason="artefacts and the corpus together exceed 200 GB",
    ),
    CapacityThreshold(
        resource=Resource.CPU,
        limit=600.0,
        action="investigate a hang rather than adding capacity",
        reason="a run taking longer than ten minutes is not slow, it is stuck",
    ),
)


class CapacityGate:
    """Keeps the number of concurrent runs at or below what the host was measured to carry.

    A limit written in a document is a limit nobody enforces. This one queues the run instead of
    refusing it: a user waiting behind two other runs is a better outcome than a refusal, and the
    queue depth is visible in the wait message.
    """

    def __init__(self, limit: int) -> None:
        self.limit = max(1, limit)
        self._in_flight = 0
        self._lock = threading.Lock()

    @property
    def in_flight(self) -> int:
        return self._in_flight

    @property
    def available(self) -> bool:
        return self._in_flight < self.limit

    @contextlib.contextmanager
    def slot(self) -> Any:
        with self._lock:
            self._in_flight += 1
        try:
            yield self
        finally:
            with self._lock:
                self._in_flight -= 1


#: Process-wide gate, built from the configured limit the first time it is asked for.
_GATE: CapacityGate | None = None


def gate(limit: int | None = None) -> CapacityGate:
    global _GATE
    if _GATE is None or (limit is not None and _GATE.limit != limit):
        _GATE = CapacityGate(limit if limit is not None else 4)
    return _GATE
