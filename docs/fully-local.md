# Fully local mode: both halves of FIN-506

Measured on this host, in a real network namespace — not by reading the code.

---

## Half one: the configuration refuses closed

With default settings in an isolated profile the boundary probe reports:

```
isolated · llm=ollama · critic=<default> · whisper=<default>

safe: False · channels: 3
  • llm_provider: openai
  • critic_provider: openai     — the audit calls a cloud model
  • whisper_provider: openai    — spoken briefs are sent out

✗ IsolationError: Deployment profile 'isolated' forbids egress…
```

**The Critic and the speech path do not inherit the local reasoning provider.** A configuration that set
only the reasoning model would pass a naive check and still send audits to a cloud model.

The fully local configuration passes:

```
isolated · llm=ollama · critic=ollama · whisper=offline · embeddings=hash · reranker=heuristic
safe: True · channels: 0 · enforce() passes
```

## Half two: egress denied at the kernel

A network namespace with no interfaces has **no route to anything**. The same probe, run inside it:

| Where | `api.openai.com` reachable | `enforce()` on an external config |
| :-- | :-- | :-- |
| host network | **yes** | refused (fail closed) |
| `unshare -n` namespace | **no** | refused (fail closed) |

```bash
unshare -n .venv/bin/python /tmp/fin506-probe.py
# {"egress_api_openai_com": false}
# {"enforce": "REFUSED", ...}
```

The denial is a property of the kernel namespace, not of a firewall rule that can be forgotten or
reordered. **Nothing on the host network was touched** — this is why the proof was taken in a namespace
rather than by adding a `blackhole` route: the earlier attempt at that killed the maintenance tunnel and
required an operator restart.

## What is verified, and what is not

| Verified | Not verified |
| :-- | :-- |
| The profile refuses an external provider and **names it** | a denial-of-egress proof on the **NUC**, which is Windows/WSL2 |
| A fully local configuration has **zero** egress channels | local services (Qdrant, PostgreSQL, Ollama) reachable **inside** the namespace |
| **Kernel-level** denial in a namespace | the probe's behaviour under WSL2 default-deny firewall |
| The probe refuses in both network conditions | concurrent load |

**FIN-506 is not complete on the target host.** The configuration half and a kernel-level denial are
proven here; the NUC is Windows 11 + WSL2, and that platform's default-deny setup has not been exercised.
Creating a network namespace there needs WSL2 networking changes that touch the host's connectivity — the
same class of risk as the blackhole route, and not something to do without a window for it.
