"""Capacity: the limit is computed from measurements, and the arithmetic has to be right.

Every test here exists because a plausible-looking formula gave the wrong answer once. The two that
matter most:

* per-run memory in a concurrent batch is the total divided by the level, not the total;
* CPU occupancy in a batch pairs per-run CPU with the batch's wall time, because that wall time is
  already shared.
"""

from __future__ import annotations

import pytest

from sowsprint.capacity import (
    REFERENCE_THRESHOLDS,
    CapacityGate,
    CapacityReport,
    CapacityThreshold,
    HostBudget,
    Measurement,
    Resource,
)


def _report(measurements: list[Measurement], **host_kwargs) -> CapacityReport:
    host = HostBudget(total_ram_mb=host_kwargs.pop("total_ram_mb", 16384), **host_kwargs)
    return CapacityReport(host=host, measurements=measurements, thresholds=list(REFERENCE_THRESHOLDS))


class TestHostBudget:
    def test_the_reserve_is_subtracted_before_the_limit(self) -> None:
        """The database and the operating system need memory whether or not a run is in progress."""
        host = HostBudget(total_ram_mb=16384, reserved_mb=4096, headroom=1.0)
        assert host.usable_mb == 12288

    def test_headroom_reduces_the_usable_memory(self) -> None:
        assert HostBudget(total_ram_mb=1000, reserved_mb=0, headroom=0.8).usable_mb == 800

    def test_an_impossible_budget_yields_zero_rather_than_a_negative(self) -> None:
        assert HostBudget(total_ram_mb=100, reserved_mb=500).max_concurrent_by_memory(100) == 0

    def test_a_zero_footprint_does_not_divide_by_zero(self) -> None:
        assert HostBudget(total_ram_mb=1000).max_concurrent_by_memory(0) == 0


class TestPerRunNormalisation:
    def test_concurrent_peak_is_divided_across_the_batch(self) -> None:
        """Treating a four-run total as the per-run cost makes the limit four times too small."""
        single = Measurement("one", peak_rss_mb=160, wall_seconds=5)
        batch = Measurement("four", peak_rss_mb=640, wall_seconds=6, concurrency=4)
        assert single.peak_per_run_mb == 160
        assert batch.peak_per_run_mb == 160

    def test_wall_time_is_normalised_the_same_way(self) -> None:
        batch = Measurement("four", peak_rss_mb=640, wall_seconds=12, concurrency=4)
        assert batch.wall_per_run_seconds == 3


class TestCpuOccupancy:
    def test_parallelism_does_not_inflate_the_occupancy(self) -> None:
        """The batch's wall time is already shared; dividing it again double-counts."""
        batch = Measurement("four", peak_rss_mb=640, wall_seconds=6, cpu_seconds=18.4, concurrency=4)
        report = _report([batch], cores=8)
        # 18.4 CPU-seconds across 4 runs is 4.6 per run, over 6 s of wall time: 0.77 cores each.
        assert report.worst_cpu_occupancy == pytest.approx(4.6 / 6, rel=0.01)
        assert report.max_concurrent_by_cpu == pytest.approx(10, abs=2)

    def test_a_fully_busy_run_limits_to_the_core_count(self) -> None:
        busy = Measurement("busy", peak_rss_mb=100, wall_seconds=5, cpu_seconds=5)
        report = _report([busy], cores=8)
        assert report.max_concurrent_by_cpu == 8

    def test_a_waiting_run_allows_more_than_the_cores(self) -> None:
        """A run blocked on a provider occupies less than a core."""
        waiting = Measurement("waiting", peak_rss_mb=100, wall_seconds=10, cpu_seconds=1)
        report = _report([waiting], cores=8)
        assert report.max_concurrent_by_cpu == 80


class TestTheBindingLimit:
    def test_the_smaller_limit_wins(self) -> None:
        report = _report(
            [Measurement("a", peak_rss_mb=4000, wall_seconds=5, cpu_seconds=1)], cores=8
        )
        assert report.max_concurrent_by_memory < report.max_concurrent_by_cpu
        assert report.max_concurrent == report.max_concurrent_by_memory

    def test_a_measured_host_reports_a_positive_limit(self) -> None:
        report = _report(
            [Measurement("audit", peak_rss_mb=156, wall_seconds=4.8, cpu_seconds=4.6)], cores=8
        )
        assert report.max_concurrent == 8


class TestNonServingWorkloads:
    def test_the_test_suite_does_not_set_the_serving_limit(self) -> None:
        """Deriving a serving limit from CI makes the limit describe CI."""
        suite = Measurement("tests", peak_rss_mb=270, wall_seconds=64, cpu_seconds=60, serving=False)
        audit = Measurement("audit", peak_rss_mb=156, wall_seconds=4.8, cpu_seconds=4.6)
        report = _report([suite, audit], cores=8)
        assert report.worst_peak_mb == 156
        assert report.max_concurrent == 8


class TestThresholds:
    def test_a_breach_is_reported_with_its_action(self) -> None:
        report = _report([Measurement("huge", peak_rss_mb=3000, wall_seconds=5, cpu_seconds=5)])
        assert not report.sufficient
        assert report.breaches
        assert report.breaches[0].action

    def test_a_long_run_is_a_hang_not_a_capacity_problem(self) -> None:
        """Conflating the two sends the investigation in the wrong direction."""
        report = _report([Measurement("stuck", peak_rss_mb=100, wall_seconds=900, cpu_seconds=1)])
        assert any("hang" in breach.action for breach in report.breaches)

    def test_the_report_serialises_for_an_artefact(self) -> None:
        # CPU-bound: one core per run, so eight cores carry eight runs.
        report = _report([Measurement("a", peak_rss_mb=156, wall_seconds=5, cpu_seconds=5)], cores=8)
        payload = report.as_dict()
        assert payload["max_concurrent"] == 8
        assert payload["measurements"][0]["name"] == "a"

    def test_every_threshold_names_an_action(self) -> None:
        for threshold in REFERENCE_THRESHOLDS:
            assert threshold.action
            assert threshold.reason


class TestTheGate:
    def test_it_counts_runs_in_flight(self) -> None:
        gate = CapacityGate(2)
        assert gate.available
        with gate.slot():
            assert gate.in_flight == 1
        assert gate.in_flight == 0

    def test_it_reports_full(self) -> None:
        gate = CapacityGate(1)
        with gate.slot():
            assert not gate.available

    def test_a_zero_limit_is_treated_as_one(self) -> None:
        """A deployment that cannot run anything is not a deployment."""
        assert CapacityGate(0).limit == 1

    def test_the_slot_is_released_when_the_run_raises(self) -> None:
        gate = CapacityGate(1)
        with pytest.raises(RuntimeError), gate.slot():
            raise RuntimeError("boom")
        assert gate.in_flight == 0


class TestResources:
    def test_the_three_resources_are_distinct(self) -> None:
        assert {Resource.MEMORY, Resource.CPU, Resource.DISK} == set(Resource)

    def test_a_threshold_knows_when_it_is_breached(self) -> None:
        threshold = CapacityThreshold(Resource.MEMORY, 100, "do something", "because")
        assert threshold.breached(101)
        assert not threshold.breached(99)
