# Phase 5.5C — customer clarifications and controlled continuation: report

Run `run-0627ffc6a2ac`, Revision 1 restored unchanged. **One** controlled live continuation attempt (cycle 1 only), dry-run integrations, 0 external writes, 0 decisions, no approval, no publication, no Jira/Notion objects. AI-REPAIR-01 remains open; #311 open; Film V3/publication/provisioning blocked; verifier FAIL 0.643 unchanged.

## Result summary

| Metric | Value |
|---|---|
| Working revision before | 1 |
| Candidate revision produced | 2 (status **rejected**; rejected — did not become working) |
| Final working revision | **1** (Revision 1 unchanged) |
| Audit on candidate | **FAIL** — 9 findings; score 0.5; grounding 0.7895 |
| Citation repair | applied 3; grounding 0.6316 → **0.7895** (threshold 0.72 crossed, audit still failed on findings) |
| Candidate Acceptance | **rejected** — `a protected term was not preserved`; changed commercial clauses 1, 3, 15, 22 had no matching customer answer (allowed: 2, 6, 13, 14, 19, 20) |
| Stop reason | **new_open_clarification_questions** — 3 new open clarification questions, left unanswered |
| Additional cost | **$2.025243** (cap $4.00); session ledger + retrieval embeddings $0.001136 |
| Phase 5.4–5.5 cumulative | **$4.022670** (cap $6.00) |
| Models / providers | Legal `claude-opus-5-5` / anthropic (3 calls incl. 24k→48k truncation retry, pre-priced); Critic `gpt-6.1-terra` / openai; no offline/mock |

## Revision history

| Revision | Status | Audit | Findings | Grounding | Score | Working? |
|---|---|---|---|---|---|---|
| 1 | audited (awaiting approval) | FAIL (historical, unchanged) | 8 | 0.6316 | 0.20 | **yes** |
| 2 | rejected | FAIL | 9 | 0.7895 | 0.5 | no — rejected candidate kept in history |

Revision 1 and its historical audit were verified unchanged against the SHA-256 baseline before any paid call. No further cycle ran because new customer decisions are required.

## Customer answers — execution status

All four answers were supplied verbatim (stored `answered`, source revision 1, author/time/question ids) via `clarification_request_ids`; the candidate was allowed to change clauses 2, 6, 13, 14, 19, 20 and `acceptance_process` only. The candidate applied edits in those areas (including citation repair), but it was **rejected** because it also changed unprotected commercial clauses 1, 3, 15 and 22 without a matching answer; therefore none of the four answers is confirmed as correctly implemented in a working revision. The audit still raises acceptance (Clause 6/deemed acceptance) and Clause 2/3 defects.

| Answer | Clause(s) | Question id | Effect on candidate Revision 2 |
|---|---|---|---|
| Milestone acceptance | 6 | `clar-323b50ff0748e6ea` | edits attempted; audit still finds deemed-acceptance defects; **not confirmed** |
| Employee data / GDPR | 2, 13, 14 + Schedule 2 | `clar-9bbfd39d702b5748` | edits allowed; candidate rejected for other commercial edits; **not confirmed** |
| Intellectual property | 20 | `clar-cfe3a5c23ef78b56` | edits allowed; candidate rejected for other commercial edits; **not confirmed** |
| Confidentiality | 19 | `clar-afed73dfe80e95a5` | edits allowed; candidate rejected for other commercial edits; **not confirmed** |

## Findings on candidate Revision 2 (audit FAIL)

| Severity | Location | Finding |
|---|---|---|
| medium | 3, 6 and payment_schedule | Deemed acceptance under Clause 6.4 requires supplied deliverables and a held or offered demo, while Clause 6.5 requires completion and satisfaction of all material acceptance criteria. The parties could dispute whether silence triggers paym |
| high | 2 and 3 | Clause 2.3 requires a paid Change Order for work not listed in Clause 2.1, although the milestone stories expressly include work not individually listed there, such as six-site training. The Vendor could invoke Clause 2.3 to seek additional |
| medium | 10 and 23 | The exit terms require return or deletion of personal data but do not clearly require deletion of retained copies when the Customer chooses return. The Vendor could return a copy while retaining others. |
| medium | 10 | The processor may take up to 24 hours to inform the Customer that an instruction is, in its opinion, unlawful. The supplied evidence requires immediate notification. |
| medium | 17 | The prohibition on fields outside the INT-5 allow-list in every table could be read to exclude platform-generated fields needed for audit logging and other required features. INT-5 addresses fields in source payloads, not all generated data |
| medium | 15 and compliance_notes | The AI assessment does not expressly address the value-chain role changes described in the supplied evidence. The compliance notes incorrectly state that no EU AI Act passage was retrieved, risking omission of that analysis. |
| medium | 4 | If the measurement-month close is not recorded by the long-stop, the report must label every unmeasurable metric as a Customer dependency outstanding, even if Vendor failure caused the missing data. The Vendor could deliver that report and  |
| medium | 3 and 5 | Every subsequent milestone shifts for any late Customer dependency, including dependencies that may not affect that milestone. The draft also does not say how overlapping delays are counted, allowing a dispute over duplicated schedule relie |
| low | effective_date and 1 | The top-level effective date is fixed at 2026-12-23, while Clause 1.1 defines it as the last signature date. Different dates would change the milestone and dependency timetable. |

The tracked comparison against Revision 1 (removed / persisting / new) is in `docs/fin-509/phase5.5-continuation.json`; because the candidate was rejected, no defect is counted as resolved in the working revision. The historical M5 false-positive fix is not counted for any model.

## Commercial-term changes and their basis

| Clause | Change | Authorisation |
|---|---|---|
| 2, 6, 13, 14, 19, 20 | edited to implement the four customer answers | authorised by stored answers (Clause 6 also authorises `acceptance_process`) |
| 1, 3, 15, 22 | commercial terms edited by the model without a matching answer | **unauthorised** — Candidate Acceptance rejected the candidate; price, payment schedule and total value were not changed |

## New customer decision questions (open, unanswered — blocking)

- **3, 6 and payment_schedule** (missing_commercial_or_organisational_data, `clar-ad69c1e5bea8c09c`): The contract cannot state the commercial or organisational terms at 3, 6 and payment_schedule without customer input. Please provide the missing data the audit asks for: Deemed acceptance under Clause 6.4 requires supplied deliverables and a held or offered demo, while Clause 6.5 requires completion and satisfaction of all material acceptance criteria. The parties could dispute whether silence triggers payment despite a material failure.
  - Reason: the required commercial or organisational data is not in the brief
- **2 and 3** (missing_commercial_or_organisational_data, `clar-80d62c766a0c9674`): The contract cannot state the commercial or organisational terms at 2 and 3 without customer input. Please provide the missing data the audit asks for: Clause 2.3 requires a paid Change Order for work not listed in Clause 2.1, although the milestone stories expressly include work not individually listed there, such as six-site training. The Vendor could invoke Clause 2.3 to seek additional fees for blueprint work.
  - Reason: the required commercial or organisational data is not in the brief
- **4** (missing_commercial_or_organisational_data, `clar-cc97f81c4a5bbb0d`): The contract cannot state the commercial or organisational terms at 4 without customer input. Please provide the missing data the audit asks for: If the measurement-month close is not recorded by the long-stop, the report must label every unmeasurable metric as a Customer dependency outstanding, even if Vendor failure caused the missing data. The Vendor could deliver that report and claim payment on a disputed factual basis.
  - Reason: the required commercial or organisational data is not in the brief

These questions must be answered by the customer before any further revision; no answer was invented and no further live call was made. A further live run requires a new owner authorisation (the single continuation is used; remaining additional budget $1.974757).

## PDF

The last working revision (Revision 1) PDF is marked **Revision 1 · Audit: FAIL · Status: audit failed — not approved; not published** (`docs/fin-509/phase5.5-working-revision-1.pdf`). Candidate Revision 2 is rejected and not exported as a working SOW.

## Recommendation

1. Obtain customer answers to the three open questions (payment schedule/acceptance, Clause 2/3 precedence, Clause 4 measurement close).
2. Fix the authorisation/repair behaviour so the model is constrained to the authorised clauses (or reject candidate edits at generation time), and re-run only after a new owner decision.
3. Keep thresholds, critic rules and Candidate Acceptance unchanged; AI-REPAIR-01 remains open.
