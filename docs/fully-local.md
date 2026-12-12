# Fully local mode: the configuration half of FIN-506

Verified on this host with the real `Settings` and `isolation.assess()`, not by reading the code.

---

## The isolated profile refuses closed

With the default configuration in an isolated profile, the boundary probe **refuses to start** rather
than silently sending data out:

```
isolated profile · llm=ollama · critic=<default> · whisper=<default>

safe: False · channels: 2
  • critic_provider: openai  — the audit calls a cloud model
  • whisper_provider: openai — spoken briefs are sent out

✗ IsolationError: Deployment profile 'isolated' forbids egress, but the resolved configuration
  would send data off this host
```

**This is the correct behaviour and worth stating:** the Critic and the speech path **do not inherit the
local reasoning provider**. A configuration that set only the reasoning model would pass a naive check and
still send audits to a cloud model. The probe names them instead.

## The fully local configuration

```
isolated · llm=ollama · critic=ollama · whisper=offline · embeddings=hash · reranker=heuristic

safe: True · channels: 0
✓ enforce() passes
```

Zero egress channels. This is the configuration the Fully Local profile requires, and it is reachable —
it just has to name **every** egress channel, not only the reasoning one.

| Required setting | Value |
| :-- | :-- |
| `deployment_profile` | `isolated` |
| `llm_provider` | `ollama` |
| `critic_provider` | `ollama` — **not inherited** |
| `whisper_provider` | `offline` — **not inherited** |
| `embedding_provider` | `hash` |
| `rerank_provider` | `heuristic` |

---

## What is verified, and what is not

| Verified here | Not verified |
| :-- | :-- |
| The isolated profile refuses an external provider and **names it** | egress denied at the **network layer** on the NUC |
| A fully local configuration has **zero** egress channels | startup under default-deny firewall |
| `enforce()` passes for that configuration | the probe's nonzero exit after denial |

**FIN-506 is not complete.** The configuration half is measured; the network half — a controlled
network namespace with default-deny external egress, the startup assertion after denial, and a refused
external endpoint with a named adapter — has not been executed.

The network half is deliberately not attempted against the live interface: an earlier `blackhole` route
on this host killed the maintenance tunnel and required an operator restart. It needs an isolated
namespace, not a rule on production networking.
