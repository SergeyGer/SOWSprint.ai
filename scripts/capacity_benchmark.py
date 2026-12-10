#!/usr/bin/env python
"""Measure what this host actually carries, and derive the concurrency limit from it.

Each workload runs in a subprocess that reports its **own** peak RSS at exit. Measuring from the
parent would report the parent's memory and miss what the child allocated, which for these workloads
is most of it.

Exit codes: 0 within every stated threshold, 1 a threshold is breached, 2 the measurement failed.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.capacity import (
    REFERENCE_THRESHOLDS,
    CapacityReport,
    HostBudget,
    Measurement,
)

REPO = pathlib.Path(__file__).resolve().parent.parent

#: Runs one audit and reports its own peak. Kept as a string because it has to execute in a fresh
#: interpreter — importing into this one would measure this one.
AUDIT = """
import pathlib, resource, sys, time
sys.path.insert(0, "src")
start = time.monotonic()
from sowsprint.config import Settings
from sowsprint.agents import ScopingSession
from sowsprint.rag.pipeline import get_pipeline
from sowsprint.telemetry import drop_ledger
settings = Settings(_env_file=None, llm_provider="mock", critic_provider="mock",
                    embedding_provider="hash", whisper_provider="offline", vector_backend="memory",
                    rerank_provider="heuristic", dry_run_integrations=True, auth_enabled=False)
drop_ledger("capacity")
pipeline = get_pipeline(settings)
pipeline.ensure_indexed()
brief = pathlib.Path("demo/default_brief.md").read_text()
outcome = ScopingSession("capacity", settings=settings, pipeline=pipeline).start(
    brief, jurisdiction="EU", auto_deploy=True)
usage = resource.getrusage(resource.RUSAGE_SELF)
print(f"RESULT {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss} {time.monotonic()-start:.3f} "
      f"{usage.ru_utime+usage.ru_stime:.3f} {outcome.status}")
"""

TEST_SUITE = """
import resource, sys, time
start = time.monotonic()
import pytest
# In-process, not as a nested subprocess: a subprocess would leave this worker reporting the few
# megabytes of a launcher, and the suite's real footprint would never be seen.
code = pytest.main(["tests/", "-o", "addopts=", "-q", "--no-header", "-p", "no:cacheprovider"])
usage = resource.getrusage(resource.RUSAGE_SELF)
print(f"RESULT {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss} {time.monotonic()-start:.3f} "
      f"{usage.ru_utime+usage.ru_stime:.3f} {'passed' if code == 0 else 'failed'}")
"""


def _run_worker(code: str, *, timeout: float = 900.0) -> tuple[float, float, float, str]:
    """Run a worker and return (peak_kb, wall_s, cpu_s, status)."""
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=timeout,
        cwd=REPO,
        env={**os.environ, "PYTHONPATH": str(REPO / "src")},
    )
    for line in reversed(result.stdout.splitlines()):
        if line.startswith("RESULT "):
            _, peak, wall, cpu, status = line.split(" ", 4)
            return float(peak), float(wall), float(cpu), status
    tail = (result.stderr or result.stdout or "")[-500:]
    raise RuntimeError(f"worker produced no measurement: {tail}")


def _disk_usage_mb(paths: list[pathlib.Path]) -> float:
    total = 0
    for path in paths:
        if path.is_dir():
            total += sum(item.stat().st_size for item in path.rglob("*") if item.is_file())
        elif path.is_file():
            total += path.stat().st_size
    return total / (1024 * 1024)


def measure(concurrency_levels: list[int] | None = None) -> list[Measurement]:
    levels = concurrency_levels or [1, 2, 4]
    measurements: list[Measurement] = []

    try:
        peak, wall, cpu, status = _run_worker(TEST_SUITE, timeout=1800.0)
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        # The serving measurements are the point of this benchmark. A job without pytest should
        # still measure what it can and say what it could not, rather than failing outright.
        measurements.append(
            Measurement(
                name="test suite",
                peak_rss_mb=0.0,
                wall_seconds=0.0,
                serving=False,
                note=f"not measured: {str(exc)[:120]}",
            )
        )
    else:
        measurements.append(
            Measurement(
                name="test suite",
                peak_rss_mb=peak / 1024,
                wall_seconds=wall,
                cpu_seconds=cpu,
                serving=False,
                note=status,
            )
        )

    for level in levels:
        started = time.monotonic()
        peak_kb = 0.0
        cpu_total = 0.0
        if level == 1:
            peak, wall, cpu, status = _run_worker(AUDIT)
            peak_kb, cpu_total = peak, cpu
        else:
            # Concurrent audits in separate processes: the aggregate peak is what the host must
            # carry, and it is not the single-run peak multiplied by the level.
            from concurrent.futures import ThreadPoolExecutor

            with ThreadPoolExecutor(max_workers=level) as pool:
                results = list(pool.map(lambda _: _run_worker(AUDIT), range(level)))
            peak_kb = sum(item[0] for item in results)
            cpu_total = sum(item[2] for item in results)
            wall = time.monotonic() - started
            status = "completed" if all(item[3] == "completed" for item in results) else "degraded"
        measurements.append(
            Measurement(
                name=f"{level} audit(s) concurrently",
                peak_rss_mb=peak_kb / 1024,
                wall_seconds=wall,
                cpu_seconds=cpu_total,
                concurrency=level,
                note=status,
            )
        )

    disk = _disk_usage_mb([REPO / "data" / "artifacts", REPO / "data" / "corpus"])
    measurements.append(
        Measurement(
            name="artefacts and corpus on disk",
            peak_rss_mb=0.0,
            wall_seconds=0.0,
            disk_mb=disk,
            serving=False,
            note="measured, not allocated per run",
        )
    )
    return measurements


def host_budget() -> HostBudget:
    total_mb = 16384.0
    try:
        with open("/proc/meminfo", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("MemTotal:"):
                    total_mb = float(line.split()[1]) / 1024
                    break
    except OSError:  # pragma: no cover - non-Linux
        pass
    return HostBudget(total_ram_mb=total_mb, cores=os.cpu_count() or 4)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=pathlib.Path, default=pathlib.Path("data/capacity/report.json"))
    parser.add_argument("--quick", action="store_true", help="single audit instead of the full matrix")
    args = parser.parse_args(argv)

    try:
        measurements = measure([1] if args.quick else [1, 2, 4])
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"  ✗ measurement failed: {exc}", file=sys.stderr)
        return 2

    report = CapacityReport(
        host=host_budget(), measurements=measurements, thresholds=list(REFERENCE_THRESHOLDS)
    )
    print(report.describe())

    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report.as_dict(), indent=2, sort_keys=True) + "\n")
    print(f"\n  artefact written to {args.json}")
    return 0 if report.sufficient else 1


if __name__ == "__main__":
    raise SystemExit(main())
