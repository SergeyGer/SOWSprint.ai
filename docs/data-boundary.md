# The data boundary

Which providers may be reached, declared rather than inferred. INFRA-304 (#81).

**No hostname, address or credential appears in this document.** The boundary is described by its
shape.

---

## The problem this solves

Every adapter in this application is a network client, and which ones are reachable is decided by
environment variables — a key present, a base URL set, a tracing flag defaulted. That makes the
*actual* boundary whatever the environment happened to contain when the process started.

Nobody can review that, and nobody can prove it afterwards. A client asking "where does our contract
text go?" deserves a better answer than a reading of the deployment's environment at the time.

## Three profiles

Set `SOWSPRINT_DEPLOYMENT_PROFILE` to one of:

| Profile | Permits | Forbids |
| :-- | :-- | :-- |
| `cloud` | everything — the historical behaviour | nothing |
| `hybrid` | cloud drafting and auditing | implicit vendor fallback, egress of traces |
| `isolated` | local adapters only | every network channel |

`cloud` is the default because it is what the application did before profiles existed. Silently
changing the default would have broken every deployment to make a point.

## What is checked

The check runs against **resolved** values, not declared ones. `llm_provider=auto` is not a
provider; it is a decision taken later from whatever credentials exist. A guarantee about the
string would guarantee nothing.

Six channels, each of which is a real way out:

| Channel | When it is a leak |
| :-- | :-- |
| `llm_provider` | resolves to a cloud vendor |
| `critic_provider` | resolves to a cloud vendor — including via `auto` |
| `embedding_provider` | resolves to a cloud embedder; **every indexed passage leaves** |
| `rerank_provider` | Cohere, or a TEI URL that is not local |
| `whisper_provider` | a transcription service — spoken briefs leave |
| `qdrant_url` | a vector store that is not on this host |

Plus two that are leaks regardless of provider: `enable_cloud_fallback` (a failed call retried
against a different vendor) and `tracing_enabled` (spans leaving the host).

The embedding and transcription channels are easy to forget and are the loudest. A RAG system that
drafts locally but embeds remotely has sent the entire corpus out, one chunk at a time.

## Fail-closed

At startup, before authentication:

```
Deployment profile 'isolated' forbids egress, but the resolved configuration would send data
off this host:
  • llm_provider = anthropic — drafting calls a cloud model
  • embedding_provider = openai — every indexed passage is sent out
  ...
```

The process does not serve a single request. Verified by configuring an isolated deployment with a
cloud key present — the exact mistake this is for, since the key arrives through the environment
whether or not anybody meant to use it.

## What the startup check is not

It is a **configuration check, not a firewall.** A process that starts clean could still reach the
network if a provider library decided to phone home.

The acceptance test for real isolation is a run with **no network at all**, and it was performed:
the full pipeline executed in a container with `--network none`, profile `isolated`, producing the
contract, the plan and the audit — seven artefacts, five model calls, all `offline`.

Both halves are needed. The check catches the mistake nine times out of ten; the network namespace
catches the tenth.

## Profiles as files

`deploy/profiles/` holds one example per profile. The `hybrid` one names its vendors explicitly
rather than leaving `auto` to pick from whatever keys exist — a profile that says "cloud is
permitted" and lets the environment choose is a declaration of intent, not of boundary.

## What is still missing

| Missing | Consequence |
| :-- | :-- |
| Per-key forced commands | Unrelated to this issue, still open on #79's ledger |
| A separate unprivileged account | The lab runs as root inside WSL |
| Automated no-egress run in CI | The acceptance test above was performed by hand; making it a job would catch a regression that no unit test can |
