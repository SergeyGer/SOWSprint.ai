# FIN-501 — live Journey A with real Jira and Notion provisioning

Executed on the running application with live credentials. 2026-12-14, run `run-936e7ff18911`.

---

## Outcome

| | |
| :-- | :-- |
| Audit (`critique.passed`) | **true**, quality score **0.8**, `degraded: false` |
| Approval gate | displayed, **clicked by the browser** |
| Integrations | `jira+notion`, `dry_run: false` — **34 calls succeeded, 0 failed** |
| Objects created | **1 Jira project, 32 Jira issues, 1 Notion page** |
| Provisioning attempts | 0 failed |

## Created objects

| Object | Identifier |
| :-- | :-- |
| Jira project | **NWLANA** — https://serger.atlassian.net/rest/api/3/project/10143 |
| Jira issues | `NWLANA-1` … `NWLANA-32` |
| Notion page | `43643f20-48bc-8180-9701-fc6f586800ce` — "Nordwind Customer Analytics Platform — Engagement Summary" |

---

## The chain that got here

Three defects had to be fixed, each found by reading the artefact rather than guessing:

1. **The critic was never given the required-clause template.** Its prompt asked it to name a missing required
   clause, so it reported that the template was absent and marked the report degraded — `audit_degraded` blocked
   publication. Fixed: the template is now rendered into the prompt, and for the dual regime as the **union**
   (19 headings).
2. **The call site never passed it.** The helper existed and the builder supported the parameter, but the call
   did not pass it — and nothing failed loudly. That was the third silent no-op edit in this programme.
3. **The drafting prompt instructed the very defects the auditor rejects** — a fee-formula liability cap, a
   "stricter standard governs" rule that cannot make an incompatible obligation lawful, post-go-live
   measurement gating a delivery milestone. Corrected, and a cross-section consistency checklist added
   (roles present in the role matrix, non-response mechanism on acceptance-gated payments, immediate stop of
   unlawful processing, confidentiality/IP never uncapped).

## What this establishes

**The full live chain works end to end with real external services:** brief → clarification → drafting →
critic audit → human approval → **real provisioning of a Jira project with 32 issues and a Notion page** →
export.

## What it does not establish

| Not established | Why it matters |
| :-- | :-- |
| The result is reproducible on every draft | this run passed with score 0.8; earlier drafts failed with blocking findings |
| Journey B (contract audit) through the UI | still has no user-facing entry point |
| The journey used real Qdrant/PostgreSQL | configuration is live for Jira/Notion; the store was memory/hash |
| A person approved | the approval was clicked by the browser script — a gate test, not a human decision |

**FIN-501 is not closed**: Journey A now has complete live evidence including provisioning; Journey B and the
real-service store configuration remain open.
