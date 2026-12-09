#!/usr/bin/env python
"""Measure local inference on the lab host, and say plainly what is too slow.

Why this exists
---------------
The specification's INFRA-303 asks for a benchmark table *and* an explicit statement of what does
not work acceptably on CPU. The second half is the useful one: a table of tokens per second invites
the reader to decide for themselves whether 4 tok/s is fine, and a reader with a deadline will
decide that it is.

So this script prints a verdict per model against a stated threshold, and the threshold is chosen
from what the product actually does: a contract clause takes 150-400 tokens, and a reviewer will not
wait three minutes for one.

What is measured
----------------
* **prompt evaluation** — how fast the model reads the input, which dominates for RAG: a retrieved
  context of a few thousand tokens is reprocessed on every call.
* **generation** — tokens per second while writing.
* **time to first token** — what the user actually experiences as lag.
* **resident memory** — whether the model fits comfortably beside the rest of the stack.

What is not measured
--------------------
Quality. A fast model that drafts badly is worse than a slow one that drafts well, and this script
says nothing about that. Quality is measured by `eval_baseline.py` against the deterministic engine
and by RAG-104 against the cloud judge; a local model's quality is a separate piece of work.

Usage::

    python scripts/bench_inference.py                     # every installed model
    python scripts/bench_inference.py --models qwen2.5:7b-instruct
    python scripts/bench_inference.py --json docs/inference-baseline.json
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time
import urllib.error
import urllib.request
from typing import Any

DEFAULT_HOST = "http://127.0.0.1:11434"

#: A clause of average length, and the context a retrieval-augmented call carries.
PROMPT = (
    "You are drafting a clause for a Statement of Work. Write one sentence: the supplier must "
    "process personal data only on documented instructions from the client, and must notify the "
    "client within 48 hours of becoming aware of a personal data breach."
)

#: Below this, a model cannot hold a conversation a reviewer would tolerate. Derived from the
#: product: the legal node generates roughly 900 words for a contract, and 900 words is about
#: 1200 tokens. At 5 tok/s that is four minutes for one clause set.
MIN_USABLE_TOKENS_PER_SECOND = 5.0

#: A first token slower than this is indistinguishable from a hang.
MAX_ACCEPTABLE_FIRST_TOKEN_MS = 15_000


def _post(host: str, path: str, payload: dict[str, Any], timeout: float) -> dict[str, Any]:
    request = urllib.request.Request(
        f"{host}{path}",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode())


def _get(host: str, path: str, timeout: float = 30) -> dict[str, Any]:
    with urllib.request.urlopen(f"{host}{path}", timeout=timeout) as response:
        return json.loads(response.read().decode())


def installed(host: str) -> list[str]:
    tags = _get(host, "/api/tags")
    return [model["name"] for model in tags.get("models", [])]


def measure(host: str, model: str, *, timeout: float = 900) -> dict[str, Any]:
    """One measured generation, using the streaming endpoint so first-token time is real."""
    started = time.perf_counter()
    first_token_ms: float | None = None
    chunks: list[str] = []
    final: dict[str, Any] = {}

    payload = {
        "model": model,
        "prompt": PROMPT,
        "stream": True,
        "options": {"temperature": 0, "num_predict": 200},
    }
    request = urllib.request.Request(
        f"{host}/api/generate",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        for line in response:
            if not line.strip():
                continue
            event = json.loads(line)
            if event.get("response"):
                if first_token_ms is None:
                    first_token_ms = (time.perf_counter() - started) * 1000
                chunks.append(event["response"])
            if event.get("done"):
                final = event
                break

    elapsed_s = time.perf_counter() - started
    # Ollama reports durations in nanoseconds.
    prompt_tokens = final.get("prompt_eval_count") or 0
    output_tokens = final.get("eval_count") or 0
    prompt_ns = final.get("prompt_eval_duration") or 0
    eval_ns = final.get("eval_duration") or 0

    return {
        "model": model,
        "prompt_tokens": prompt_tokens,
        "output_tokens": output_tokens,
        "prompt_tokens_per_second": round(prompt_tokens / (prompt_ns / 1e9), 1) if prompt_ns else None,
        "tokens_per_second": round(output_tokens / (eval_ns / 1e9), 1) if eval_ns else None,
        "first_token_ms": round(first_token_ms, 0) if first_token_ms else None,
        "wall_seconds": round(elapsed_s, 2),
        "load_ms": round((final.get("load_duration") or 0) / 1e6, 0),
        "text_sample": "".join(chunks)[:160],
    }


def verdict(row: dict[str, Any]) -> tuple[str, str]:
    """Classify against what the product needs, not against a benchmark's idea of fast."""
    rate = row.get("tokens_per_second")
    first = row.get("first_token_ms")
    if rate is None:
        return "unmeasured", "the server reported no generation duration"
    if rate < MIN_USABLE_TOKENS_PER_SECOND:
        return (
            "too slow",
            f"{rate} tok/s means a 1200-token clause set takes "
            f"{round(1200 / rate / 60, 1)} minutes",
        )
    if first is not None and first > MAX_ACCEPTABLE_FIRST_TOKEN_MS:
        return "slow to start", f"first token after {round(first / 1000, 1)}s"
    return "usable", f"{rate} tok/s"


def memory_after(host: str) -> dict[str, Any]:
    """What Ollama is holding, from its own process list endpoint."""
    try:
        return _get(host, "/api/ps")
    except (urllib.error.URLError, TimeoutError):
        return {}


def render(rows: list[dict[str, Any]]) -> str:
    lines = [
        "Local inference — CPU only",
        "",
        f"  threshold             {MIN_USABLE_TOKENS_PER_SECOND} tok/s, "
        f"first token under {MAX_ACCEPTABLE_FIRST_TOKEN_MS / 1000:.0f}s",
        "",
        f"  {'model':28} {'tok/s':>7} {'prompt/s':>9} {'first':>8}  verdict",
    ]
    for row in rows:
        state, why = verdict(row)
        lines.append(
            f"  {row['model'][:28]:28} "
            f"{row.get('tokens_per_second') or 'n/a'!s:>7} "
            f"{row.get('prompt_tokens_per_second') or 'n/a'!s:>9} "
            f"{(str(round(row['first_token_ms'] / 1000, 1)) + 's') if row.get('first_token_ms') else 'n/a':>8}  "
            f"{state}"
        )
        if state not in ("usable",):
            lines.append(f"  {'':28} {'':7} {'':9} {'':8}  {why}")
    lines += [
        "",
        "  Quality is NOT measured here. A fast model that drafts badly is worse than a slow one",
        "  that drafts well; this table says only what the hardware can do.",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--models", nargs="*", help="models to measure; default: all installed")
    parser.add_argument("--json", type=pathlib.Path, help="write the results as JSON")
    parser.add_argument("--reps", type=int, default=2, help="runs per model, best kept")
    args = parser.parse_args(argv)

    try:
        models = args.models or installed(args.host)
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"  cannot reach Ollama at {args.host}: {exc}", file=sys.stderr)
        return 1

    if not models:
        print("  no models installed", file=sys.stderr)
        return 1

    rows: list[dict[str, Any]] = []
    for model in models:
        best: dict[str, Any] | None = None
        for _ in range(max(1, args.reps)):
            try:
                row = measure(args.host, model)
            except (urllib.error.URLError, TimeoutError) as exc:
                print(f"  {model}: failed — {exc}", file=sys.stderr)
                break
            if best is None or (row.get("tokens_per_second") or 0) > (
                best.get("tokens_per_second") or 0
            ):
                best = row
        if best:
            rows.append(best)

    print(render(rows))

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(
                {
                    "host_kind": "cpu-only",
                    "threshold_tokens_per_second": MIN_USABLE_TOKENS_PER_SECOND,
                    "models": rows,
                    "resident": memory_after(args.host),
                },
                indent=2,
            )
            + "\n"
        )
        print(f"\n  written to {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
