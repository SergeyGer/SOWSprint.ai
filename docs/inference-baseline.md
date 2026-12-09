# Local inference baseline

What the lab host can do with a model on CPU, measured rather than assumed. INFRA-303 (#80).

**Quality is not measured here.** A fast model that drafts badly is worse than a slow one that
drafts well. This page answers one question — can this hardware run a model fast enough to be
useful — and `eval_baseline.py` plus RAG-104 answer the other.

---

## The threshold, and why it is that number

A contract has roughly 900 words of clause text, about 1200 tokens. The legal node generates that
in one call.

| Rate | Time for one clause set |
| --: | :-- |
| 5 tok/s | 4 minutes |
| **10 tok/s** | **2 minutes** |
| 20 tok/s | 1 minute |

**5 tok/s is the floor**, and it is set by what a reviewer will tolerate rather than by what a
benchmark calls fast. Below it, the model is a batch job wearing a chat interface.

A first token slower than 15 seconds is also rejected: at that point the interface is
indistinguishable from a hang, and a user retries rather than waits.

## Results

Measured with `scripts/bench_inference.py`, two runs per model, best kept. Deterministic prompt,
`temperature: 0`, 200 output tokens.

| Model | Size | Generation | Prompt eval | First token | Verdict |
| :-- | --: | --: | --: | --: | :-- |
| `qwen2.5:7b-instruct` | 4.7 GB | **10.3 tok/s** | 64.1 tok/s | 7.1 s | **usable** |
| `qwen2.5:32b-instruct` | 19 GB | 2.4 tok/s | 13.3 tok/s | 34.4 s | **too slow** |
| `nomic-embed-text` | 274 MB | n/a | n/a | — | embedding model, not generative |

The 32b model is the instructive one. It is four times the parameters and roughly four times
slower — which is what a memory-bandwidth-bound workload does, and it is why "bigger is better" is
not a strategy on a machine with no accelerator: **a 1200-token clause set takes 8.3 minutes**, and
34 seconds pass before the first token appears.

Recorded as too slow rather than as "works, but slower". It does not work for a review workflow, and
a table that lists it beside the 7b without a verdict invites somebody to try it in production.

### What 10.3 tok/s means in practice

| Task | Tokens | Time |
| :-- | --: | --: |
| One clause | ~120 | ~12 s |
| A full clause set | ~1200 | ~2 min |
| A complete contract | ~3000 | ~5 min |

Two minutes for a clause set is usable for a review workflow and too slow for a conversation. That
is the honest position: this hardware runs the product's drafting step, not its chat step.

### Prompt evaluation is the number that matters for RAG

64.1 tok/s of prompt processing — about 16 ms per input token. A retrieval-augmented call carries
several thousand tokens of context, so **a 4000-token context costs 62 seconds before the first
output token**.

This is the finding that shapes the design: local inference is viable for drafting with a *small*
context and poor for anything that stuffs a full corpus into the prompt. Retrieval has to be
selective, not generous, when this backend is in use.

---

## Hardware

| | |
| :-- | :-- |
| CPU | Intel Core Ultra 7 255H, 12 cores / 12 threads |
| Accelerator | none — CPU only |
| Integrated GPU | visible to WSL, no compute driver |
| Memory | 48 GiB available |

The integrated GPU is recorded as **present and unqualified** throughout: `/dev/dri` exists, but
there is no VA-API driver and no OpenCL provider, so it does no inference work. The device node is
not a capability.

## What is not measured

| Not measured | Why it matters |
| :-- | :-- |
| Model quality on real briefs | A separate evaluation; `eval_baseline.py` covers the deterministic engine, RAG-104 covers the cloud judge |
| Concurrency | Every figure is a single request with the model already loaded |
| Context lengths beyond 4000 tokens | The trend is predictable from prompt-eval speed, the cliff is not |
| Whether a smaller model drafts acceptably | 7b is fast enough; whether it is *good* enough is a quality question this file does not answer |
| Memory ceiling under load | The model fits; what happens with two of them is untested |
| GPU acceleration | The device nodes exist but no kernel driver is bound: Vulkan enumerates **only a software rasteriser**. See below |

## Reproducing

```bash
python scripts/bench_inference.py                       # every installed model
python scripts/bench_inference.py --models qwen2.5:7b-instruct --json /tmp/bench.json
```

The script prints a verdict per model against the threshold above, and names the arithmetic behind
it — "10.3 tok/s" invites the reader to decide whether that is fine, and a reader with a deadline
will decide it is.

---

## Why there is no GPU row

`/dev/dri/card0` and `/dev/dri/renderD128` are present, which looks like an available accelerator.
It is not one. With the Vulkan tooling installed, `vulkaninfo` enumerates a single device:

```
deviceName = llvmpipe (LLVM 20.1.2, 256 bits)
driverName = llvmpipe
```

`llvmpipe` is a **software** rasteriser running on the CPU. No Intel device is listed, and no
`i915` or `xe` driver messages appear at all — the kernel never bound a driver to those nodes.

Installing a VA-API driver or an OpenCL ICD would not change that. The missing piece is below the
device node: the Windows-side GPU driver with WSL paravirtualisation, which is an administrator
install on the host and a different piece of work.

VA-API is also the wrong target regardless: it is a video decode and encode API, and this workload
does not decode video. The relevant API for inference would be OpenCL or Level Zero, and neither
has a device to talk to.

Recorded as: **GPU acceleration is unavailable in this configuration**, with the evidence, rather
than as an unqualified "could be enabled later".

## The Windows trial, and why it also failed

The obvious next thought is that the driver lives on the Windows side, so run Ollama there. It was
tried, measured, and did not help.

| | WSL, CPU | Windows, same model | Difference |
| :-- | --: | --: | :-- |
| Generation | 10.3 tok/s | **10.3 tok/s** | none |
| Prompt eval | 64.1 tok/s | 68.8 tok/s | noise |
| `size_vram` | — | **0** | nothing in VRAM |

The Windows build does not see an accelerator either. Its binary references `CUDA_` and `cuda_v12`
and nothing else — no Vulkan, no SYCL, no Level Zero. On a machine with no NVIDIA card, that means
CPU, regardless of which operating system hosts the process.

A useful secondary result: the two backends reachable from WSL produce **identical** generation
throughput, which means the process boundary costs nothing measurable. If a working accelerator
backend appears later, hosting it on the Windows side is a viable arrangement — the WSL-to-Windows
hop at `127.0.0.1` is free.

### Why the Windows build saw no GPU

The Windows binary does contain a Vulkan backend — `discover.vulkanPhysicalDevice` is in it, thirty
seven matches. It found nothing, and the reason is on the machine:

| Check | Result |
| :-- | :-- |
| Intel Arc 140T driver | **32.0.101.9175**, dated 2026-11-04, status OK |
| `vulkan-1.dll` (loader) | present, 1.4.350.0 |
| `HKLM\SOFTWARE\Khronos\Vulkan\Drivers` | **the key does not exist** |
| `igvk64.dll` (Intel Vulkan ICD) | **absent** |
| `ze_loader.dll` (Level Zero) | **present**, 1.34.0 |
| Level Zero Intel driver | present (`ze_intel_gpu_raytracing.dll`) |

The machine has a **compute** stack and no **graphics** stack. Level Zero is installed; Vulkan is
not registered at all. Ollama's Windows backend offers CUDA and Vulkan and nothing else, so with
neither available it correctly falls back to CPU.

This is not a driver that failed to load. It is a driver package that did not include Vulkan.

### What would actually use the integrated GPU

Intel publishes [IPEX-LLM](https://github.com/intel/ipex-llm/blob/main/docs/mddocs/Quickstart/ollama_quickstart.md),
built on oneAPI/SYCL over Level Zero — which, per the table above, **is** installed. So the runtime
that distribution needs is present.

It was not installable: the released artefacts no longer include an `ollama-ipex-llm-*-win.zip`,
the current GitHub releases carry only the Python library, and the product documentation still
links Ollama **0.6.2** and **0.9.3** while this machine runs 0.40.21. Supporting a stale Ollama is
one thing; a download that no longer exists is another.

Recorded as: **not attempted further rather than half-installed**. Downloading a binaries package
from an unofficial mirror to satisfy a curiosity is how a lab host acquires something worse than a
slow model.

### The two routes that remain

1. **Install Intel's graphics driver with Vulkan.** If `igvk64.dll` appears and an ICD registers,
   Ollama's Vulkan backend may pick the GPU up with no other change. This is a Windows
   administrator install and the cheapest experiment left.
2. **Wait for, or build, an IPEX-LLM release that targets a current Ollama.** The runtime is there;
   the distribution is not.

Neither is a prerequisite for the product. The CPU baseline is usable, and the honest position is
that GPU acceleration was investigated, explained, and left undone rather than assumed to be
coming.
