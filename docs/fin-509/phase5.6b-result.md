# Phase 5.6B — controlled targeted continuation: result

Run `run-0627ffc6a2ac`, working Revision 1 unchanged; one targeted cycle attempted; candidate **Revision 3 rejected**; stop on **one new open clarification question**; no approval/publication/tools/Jira/Notion; dry-run; 0 external writes.

| Item | Result |
|---|---|
| Baseline | Revision 1 document/audit SHA-256 unchanged; Revision 2 rejected (not carried forward) |
| Plan | built from all 7 answered requests + Revision 1 findings; allowed clauses 2, 3, 4, 6, 13, 14, 19, 20 + `payment_schedule[*].trigger`; clauses 1/15/22, locked terms, price/currency/amounts/percentages/count/names/order protected |
| Candidate | Revision 3 — **rejected**; fresh audit incomplete/unverified (`audit_passed` null, no complete fresh audit recorded), so Candidate Acceptance rejected; working revision stays **Revision 1** |
| Audit/conformance | Critic ran (1 call) but the deterministic conformance check failed on `'completeness' is not a valid FindingCategory` (the Phase 5.3 schedule-completeness finding category); this is an engineering defect to fix before any retry |
| Citation repair | attempted; validator **rejected** the repaired document because it changed forbidden commercial clauses 15 and 18; grounding therefore stayed 0.6316 |
| New open question | `clar-2f49050f177f1b51` — location `20, 23`: on termination for convenience the Customer pays pro rata for completed stories, but the IP clause makes foreground rights effective on payment of the related milestone fee; the Vendor could argue a pro-rata payment does not transfer rights in partially completed work. **Unanswered** (truly new commercial decision; not covered by the 7 answers/brief/blueprint) |
| Cost | additional **$0.862066** (cap $1.97); remaining additional **$1.107934**; models Legal `claude-opus-5-5`/anthropic (2 calls), Critic `gpt-6.1-terra`/openai (1 call); no offline/mock |
| Provenance/audit | same thresholds, critic rules and Candidate Acceptance; no full document regeneration; edits filtered through the shared plan before Critic |

## Findings for the next engineering pass (Phase 5.6A follow-up)

1. **FindingCategory error:** `schedule_completeness_findings` emits category `"completeness"` which is not in `FindingCategory`; the critic's deterministic conformance block catches the exception and the audit path ends without a complete fresh report. Fix the category to an existing enum value (or add it consistently) and add a regression test.
2. **Citation repair must be citation-only and plan-scoped:** `_repair_citations` rewrote clauses 15/18, which the plan forbids; the targeted validator correctly rejected the whole document. Restrict citation repair in the targeted path to allowed clauses and reject any citation edit that changes a clause body outside the authorisation (only citation ids/lists may change).
3. **Audit completeness:** ensure a failed deterministic check is reported as an audit failure with a complete report (or fails closed with an explicit reason) rather than leaving `audit_passed=null` and zero findings.

The new question `clar-2f49050f177f1b51` must be answered by the customer before any further revision; no answer was invented. A further live call requires a new owner authorisation (the single Phase 5.6B continuation is used; remaining additional budget $1.107934).
