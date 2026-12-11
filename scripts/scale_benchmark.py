#!/usr/bin/env python
"""Measure the corpus pipeline at every scale the specification asks for.

The ladder is 30 → 100 → 500 → 5 000 → 10 000 documents. Each scale is generated from a seed, indexed
and queried; the figures are written to `docs/scale-report.md` and `.json`.

The stop condition is checked **between** scales: a run that reached the memory or disk limit does not
attempt the next one, because discovering the limit by exhausting the host is not a measurement.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import resource
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.testing.scale import (
    MAX_DISK_MB,
    MAX_PEAK_RSS_MB,
    SCALES,
    measure,
    render_report,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scales", default=",".join(str(scale) for scale in SCALES))
    parser.add_argument("--seed", type=int, default=20261211)
    parser.add_argument("--queries", type=int, default=50)
    parser.add_argument("--markdown", type=pathlib.Path, default=ROOT / "docs" / "scale-report.md")
    parser.add_argument("--json", type=pathlib.Path, default=ROOT / "docs" / "scale-report.json")
    args = parser.parse_args(argv)

    scales = [int(part) for part in args.scales.split(",") if part.strip()]
    measurements = []
    stopped_at = ""

    for size in scales:
        if stopped_at:
            break
        print(f"  measuring {size:,} document(s)…", flush=True)
        measurement = measure(size, seed=args.seed, queries=args.queries)
        measurements.append(measurement)
        print(
            f"    disk {measurement.disk_mb:.1f} MB · index {measurement.index_mb:.1f} MB · "
            f"peak RSS {measurement.peak_rss_mb:.0f} MB · p50 {measurement.query_p50_ms:.2f} ms · "
            f"R@5 {measurement.recall_at_5:.1%} · R@10 {measurement.recall_at_10:.1%}"
        )
        if measurement.stopped:
            stopped_at = f"{size:,} documents: {measurement.stopped}"
            print(f"    stop condition: {stopped_at}")

    host = f"{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss and ''}this host, {MAX_PEAK_RSS_MB:.0f} MB / {MAX_DISK_MB:.0f} MB limits"
    rendered = render_report(measurements, host=host)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(rendered, encoding="utf-8")
    args.json.write_text(
        json.dumps(
            {
                "seed": args.seed,
                "limits": {"max_peak_rss_mb": MAX_PEAK_RSS_MB, "max_disk_mb": MAX_DISK_MB},
                "measurements": [measurement.as_dict() for measurement in measurements],
                "stopped_at": stopped_at,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"  written to {args.markdown} and {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
