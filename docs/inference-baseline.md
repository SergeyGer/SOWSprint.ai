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

| Model | Generation | Prompt eval | First token | Verdict |
| :-- | --: | --: | --: | :-- |
| `qwen2.5:7b-instruct` | **10.3 tok/s** | 64.1 tok/s | 7.1 s | **usable** |
| `nomic-embed-text` | n/a | n/a | — | embedding model, not generative |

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
| Larger models | `qwen2.5:32b` is still downloading at the time of writing; see below |
| Memory ceiling under load | The model fits; what happens with two of them is untested |

## Reproducing

```bash
python scripts/bench_inference.py                       # every installed model
python scripts/bench_inference.py --models qwen2.5:7b-instruct --json /tmp/bench.json
```

The script prints a verdict per model against the threshold above, and names the arithmetic behind
it — "10.3 tok/s" invites the reader to decide whether that is fine, and a reader with a deadline
will decide it is.
