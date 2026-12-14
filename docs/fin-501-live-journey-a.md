# FIN-501 — Journey A against the live application

Executed against the running Chainlit application on the ASIL NUC (reachable through the maintenance tunnel),
driven by headless Chromium. **Not a component test, not a minimal graph, not a rendered mock.**

2026-12-14 · application at `http://127.0.0.1:2224` (tunnel to the NUC) · viewport 1440×900

---

## What ran

| Step | Observed |
| :-- | :-- |
| Open the application | HTTP 200, composer ready |
| Send `/brief` | the bundled 172-word sample brief that passes the audit |
| Clarification and planning | `✅ Scope parsed — COMPLETE`, `✅ Blueprint ready — 4 milestones` |
| Drafting and Critic | contract drafted, Critic loop ran |
| **Approval gate** | an **Approve** action was displayed and **clicked by the browser** |
| Delivery and export | **Statement of Work (Markdown) 10,534 bytes** · **Statement of Work (PDF) 12,565 bytes** |

The tool-planning card stated the consequence of approval: provisioning a Jira project and a Notion page, with
`Nothing is added to an existing project: each run provisions its own`. **Nothing was provisioned** — the
approval was given in dry-run mode with no Jira or Notion credentials configured, which is the required
behaviour.

## Artefacts

| File | What it is |
| :-- | :-- |
| `docs/media/fin-501/app-home.png` | the application home as served |
| `docs/media/fin-501/app-saved-runs.png` | the saved-run selector |
| `docs/media/fin-501/journey-a-30s.png` | the run in progress |
| `docs/media/fin-501/journey-a-complete.png` | the run completed, before approval |
| `docs/media/fin-501/journey-a-approved.png` | after approval, with the export links |

## What this establishes

**Journey A is executable end to end on the live application**: brief in, clarification, drafting with the
Critic loop, a human approval gate that the browser actually clicked, and a rendered export in two formats.

## What it does not establish

| Not established | Why it matters |
| :-- | :-- |
| Journey B (contract audit) | the second primary journey has not been run live |
| Real Qdrant / PostgreSQL in this run | the application resolved to its in-memory configuration (`memory`, `hash`) — the stack is deployed and the integration suites pass against it, but **this journey did not exercise it** |
| Jira / Notion provisioning | dry-run only, by design; no credentials configured |
| Approval by a person | the approval was clicked by the browser script; it is a gate test, not a human decision |

**FIN-501 is not complete.** Journey A is executed; Journey B, the real-service configuration and the
checkpoint isolation on a full application run remain NOT RUN.
