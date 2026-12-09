# Hardware baseline

Measured on the secondary lab host, not assumed. INFRA-301 (#78).

Every figure here was produced by a command recorded next to it, on an otherwise idle machine. Where
a value is absent it is marked absent rather than left out — the same rule the quality baseline
follows, for the same reason: a table of numbers with the gaps deleted reads as complete.

**No hostname, address or account name appears in this document.** The lab host is described by its
capability, not by its identity, because this file is published and a hostname is a target.

---

## The machine

| | |
| :-- | :-- |
| Operating system | Windows 11 with WSL2 |
| Linux distribution | Ubuntu 24.04.5 LTS |
| Kernel | 6.18.58.1-microsoft-standard-WSL2 |
| CPU | Intel Core Ultra 7 255H, 12 cores / 12 threads, 1 socket |
| Discrete GPU | **none** |
| Integrated graphics | Intel Arc, exposed to WSL as `/dev/dri/card0` and `renderD128` |

Twelve cores and twelve threads means no hyper-threading: twelve real cores rather than six with
SMT. That matters for the inference numbers below, which are CPU-bound.

### Memory as WSL sees it

| | |
| :-- | --: |
| `MemTotal` | 48.2 GiB |
| Swap | 8.0 GiB |
| `cgroup memory.max` | `max` — no additional cap inside the distro |

The physical machine has more than this; the WSL memory cap is what reaches Linux. The figure that
matters for planning is the 48 GiB, not the sticker on the box.

### Storage

| Volume | Size | Free |
| :-- | --: | --: |
| WSL ext4 (`/`) | 1007 GB | 954 GB |
| Windows (`/mnt/c`) | 3.7 TB | 3.5 TB |

The native ext4 volume is where the repository, the virtualenv and the Docker volumes live. `/mnt/c`
is 9p-mounted and measurably slower for file operations; it is used for artefacts and backups, which
are written once.

## Software

| Component | Version |
| :-- | :-- |
| Docker Engine | 29.8.1 (client and server), Linux containers |
| Docker Compose | 5.5.1 |
| Storage driver | overlayfs |
| Python | 3.12.3 |
| git | 2.43.0 |
| make | 4.3 |
| gcc | 13.3.0 |
| jq | 1.7 |
| curl | 8.5.0 |

Docker daemon memory limit reported: 50,516,946,944 bytes.

## Graphics, qualified

`/dev/dri` is present, so the integrated GPU is visible to WSL. It is **not usable for compute
today**: no VA-API driver (`vainfo` absent) and no OpenCL provider installed. That is the honest
state — the device node existing is not the same as the device working, and the difference is
exactly the kind of thing a table of checkmarks hides.

Recorded as: *present, unqualified*. INFRA-303 is where it would be tested, and it is not a
prerequisite for CPU inference.

---

## Measured workloads

Both runs use the deterministic engine with no API keys and no network, so they measure the machine
rather than a provider.

| Workload | Wall clock | Peak RSS |
| :-- | --: | --: |
| Full test suite (684 tests) | **56.2 s** | **335 MiB** |
| Quality baseline (`eval_baseline.py`) | **11.7 s** | **197 MiB** |

The suite used 40% of one CPU on average — it is latency-bound on process startup rather than
compute-bound, which is why the wall clock is close to the figures on a machine with half the cores.

### Retrieval latency, compared with the reference host

| | p50 | p95 |
| :-- | --: | --: |
| Lab host | **52.2 ms** | 53.3 ms |
| Reference host | 118.2 ms | 175.6 ms |

Roughly **2.3× faster at p50** and 3.3× at p95. The lab host has faster cores and no noisy
neighbours; the reference host is a shared virtual machine, which shows up in the tail rather than
the median.

### The numbers that must match

These are correctness figures, not performance ones. They are identical on both hosts, which is the
point of pinning the conditions:

| Metric | Result |
| :-- | :-- |
| Audit recall / precision | 100% (15/15) / 100% |
| Clean baseline findings | 0 |
| Held-out retrieval recall@5 / @10 | 91.2% / **94.1%** |
| Self-retrieval@5 / @10 | 100% / 100% |
| Citation validity | 100% |
| Grounding | 64.3% |
| Determinism across two runs | true |

Same corpus checksum (`88477f9e…`), same commit, same settings. A different machine produced the
same verdicts and different timings — which is exactly the separation the baseline was built to
make visible.

---

## What this baseline does not cover

| Not measured | Why |
| :-- | :-- |
| Any workload under concurrency | Every run above is single-process; INFRA-306 is where limits get chosen |
| Local model inference | Ollama is not installed on this host yet — INFRA-303 |
| Memory under a real audit with retrieval and export | The suite and the baseline are smaller than an engagement |
| Behaviour after a reboot | The lab components are not yet registered to start |
| Disk throughput | Not measured; the free space is recorded, the speed is not |

## How to reproduce

On any host with the repository checked out:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
/usr/bin/time -v .venv/bin/python -m pytest tests/ -o addopts="" -q
/usr/bin/time -v .venv/bin/python scripts/eval_baseline.py --json /tmp/baseline.json
```

`/usr/bin/time -v` is what produces the peak RSS column; `pytest` alone reports neither memory nor
wall clock.
