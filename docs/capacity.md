# Capacity: what the host carries, and when it stops being enough

INFRA-306 (#83).

---

## Why this is measured rather than chosen

Concurrency limits are usually picked by hope: a number that sounds sensible, then a smaller number
after the machine starts swapping at 3 a.m. That works until the workload changes and nobody notices
the number stopped being true.

The limit here is computed from measurements. `scripts/capacity_benchmark.py` runs each workload in a
subprocess that reports **its own** peak resident memory at exit — measuring from the parent would
report the parent and miss everything the child allocated, which for these workloads is most of it.

## The measurements

Reference host: 8 logical cores, ~15.6 GB visible, of which 1 GB is reserved for the database, the
vector store and the operating system.

| Workload | Peak per run | Wall per run | Serving workload |
| :-- | --: | --: | :-- |
| Test suite | 269 MB | 63.8 s | no |
| 1 audit | 156 MB | 4.8 s | **yes** |
| 2 audits concurrently | 156 MB | 3.1 s | **yes** |
| 4 audits concurrently | 156 MB | 1.5 s | **yes** |

The test suite is measured and marked as **not a serving workload**: it is what CI does, not what a
concurrent user does, and deriving a serving limit from it makes the limit describe CI.

## The two limits, and why both

| Limit | Derived from | Value |
| :-- | :-- | --: |
| By memory | usable memory ÷ worst peak per run | 74 |
| By CPU | cores ÷ cores occupied per run | **8** |
| **Binding** | the smaller | **8** |

Memory and CPU are both real and neither implies the other: a memory-rich host can be core-poor.
Taking the larger number would be choosing the answer rather than computing it.

The offline engine occupies most of a core for the whole run, so the limit is exactly the core count.
**A deployment with a real model server should re-run the benchmark**: the limiting resource there is
memory, and the number will be smaller.

## The limit is enforced, not written down

`SOWSPRINT_MAX_CONCURRENT_RUNS` defaults to 8, and `sowsprint.capacity.CapacityGate` queues runs
above it. A limit in a document is a limit nobody enforces.

## Stated thresholds

A threshold without an action is a number somebody will look at and ignore.

| Resource | Limit | Action when breached |
| :-- | --: | :-- |
| Memory per run | 2 GB | move inference to the lab host, which has the memory for a local model |
| Disk | 200 GB | add storage or shorten the artefact retention window |
| Wall time per run | 600 s | **investigate a hang, not capacity** |

The last one is not a capacity threshold at all: a run taking longer than ten minutes is stuck, and
conflating the two sends the investigation in the wrong direction.

## Applied in CI

The `capacity` job runs the benchmark on every push and **fails when a threshold is breached**, so
the documented limit cannot drift away from the measured one unnoticed. The report is uploaded as an
artefact.

## Defects found while building it

| Symptom | Cause |
| :-- | :-- |
| the test suite's footprint read as 15 MB | pytest ran as a nested subprocess, so the worker reported the launcher's memory; fixed by running pytest in-process |
| the CPU limit came out at 2 instead of 8 | per-run CPU was divided by the batch's wall time **already divided** by the concurrency — double-counting parallelism |
| a serving limit derived from the test suite | a 64-second suite with low CPU occupancy described CI rather than production; serving-only normalisation fixed it |

None of these would have failed a test that only checked "the number is positive".

## What is still not done

| Missing | Consequence |
| :-- | :-- |
| Measurement with a real model provider | the numbers describe the deterministic engine; a hosted or local model changes both limits |
| Disk growth over time | the total is measured now, not projected; retention is the lever and it is not automated |
| The gate wired into the web session path | the setting and gate exist and are tested; `app.py` does not yet acquire a slot per run |
