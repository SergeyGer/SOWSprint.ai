# AI-REPAIR-01 Phase 2 — controlled live iteration fallback report

Two live generation runs were authorised (double budget) and both are used. **Neither passed the unchanged audit; no external system was written** (`integrations=0`). No threshold, critic rule, finding or evidence check was modified. The independent verifier acceptance **FAIL 0.643** is unchanged. All failed attempts, proposals and audit reports are preserved.


## Run 1 — `run-20578eeccab4`

- saved revisions: [(1, '9da9f4cb610e040b'), (2, 'f41c11acfec0881d')]
- audit passed: **False**; findings: 9; grounding: 0.5652; hallucination: 0.0; score: 0.0; external writes: 0

| # | Sev | Category | Location | Description |
|---|---|---|---|---|
| 1 | medium | ambiguity | 17.3 ING-3 | The alert tests are mutually incompatible: publication at 05:52 necessarily remains incomplete at 05:30, when an alert is required. |
| 2 | medium | ambiguity | 17.3 DASH-1 to DASH-5 | M3 acceptance depends on dashboard criteria identified by story keys, but those criteria are not set out or incorporated in the SOW. The parties could dispute whether the dashboard is acceptable. |
| 3 | high | scope_drift | 4.3, 17.3 DQ-3 | The SOW omits the required response to failed finance reconciliation, allowing disputed cost figures to remain visible. |
| 4 | high | commercial_risk | 19.1-19.2 | The M4 payment and invoicing provisions do not consistently require both signed M4 acceptance and acceptance of the Refresh Proof. The 'or' in Clause 19.2 can be read as allowing invoicing after either condition alone. |
| 5 | high | commercial_risk | 18.1, 18.4-18.6 | At the latest permitted go-live, the ten proof days occupy weeks 11 and 12, but the defined Refresh Proof Acceptance Date falls after the week-12 long-stop. The additional submission and customer review periods also do not fit that timetable. |
| 6 | high | scope_drift | 18.2-18.3 | Excluding Customer Dependency Event days without resetting the count permits proof over non-consecutive Business Days, weakening the blueprint's ten-consecutive-day payment condition. |
| 7 | medium | ambiguity | 17.3-17.4 AUD-1 | Clause 17.3 makes the adoption report an M3 acceptance criterion, while Clause 17.4 says adoption measurement is not an acceptance criterion. Either party could rely on a different clause when deciding M3 acceptance. |
| 8 | medium | ambiguity | 29.2-29.4 | Default deletion has no specified deadline, and the access-log retention provision does not clearly establish when its period starts or how it interacts with an election to return or delete all Customer Data. |
| 9 | medium | ambiguity | 20.1-20.4 | Availability and credits depend on 'downtime minutes', but the SOW does not define what service failure counts as downtime or how it is detected. The parties could calculate different credits from the same incident. |

## Run 2 — `run-9dd0cd67eb7b`

- saved revisions: [(1, '8215a098607e7805'), (2, '85f0331191d7e9d7')]
- audit passed: **False**; findings: 8; grounding: 0.4783; hallucination: 0.0; score: 0.4783; external writes: 0

| # | Sev | Category | Location | Description |
|---|---|---|---|---|
| 1 | medium | compliance_gap | 11.5 | Where the DPIA identifies high residual risk, the consultation gate applies only to extraction. Other processing covered by the DPIA, including account and log processing, could proceed before consultation. |
| 2 | medium | scope_drift | 20.4 | The draft makes the dashboard's three-second 95th-percentile page-load requirement non-binding, although the blueprint specifies it as a non-functional requirement. |
| 3 | medium | scope_drift | 3.1(b), 5.2 | The draft requires data-quality checks and a passing report for M2 acceptance but does not require failed checks to block publication. A supplier could publish an incomplete mart while still claiming that checks were performed. |
| 4 | medium | scope_drift | 5, 6 | The fixed week ranges allow a subsequent milestone's build to start before the preceding milestone is accepted. The review and further-notice periods can extend beyond the nominal start of the next milestone. |
| 5 | medium | ambiguity | 13.4-13.5 | A fulfilled request cannot be closed after its due date or with evidence of rectification alone. Consequently, an overdue request or a fulfilled rectification request can remain open even after it has been completed. |
| 6 | medium | ambiguity | 2.2, 7.1, 7.6 | The signed defect framework is an execution precondition, but the draft also requires it by the end of week 2 and provides a timeline extension if it is not signed by then. Since week 1 cannot begin until the Agreement takes effect, that later-signature and extension mechanism cannot operate as written. |
| 7 | medium | ambiguity | 25.1, 25.3, 25.5 | The prohibition on terminating the whole Agreement for breach of a single schedule could be read to override the termination-for-cause rights even when a schedule breach is material or involves confidentiality. |
| 8 | medium | unsupported_claim | 2, 4, 7, 8 | Only 48% of substantive clauses cite retrieved compliance evidence. |

## What happened with structured targeted repair

* **Run 1:** the Legal repair mode returned a `RepairProposal` with 19 structured edits; 17 passed verification, 2 were rejected by the then rule that the original wording must be absent from the replacement. Because one failed verification discards the whole proposal, the node fell back to full regeneration and the audit failed (9 findings). The rule was found over-strict and fixed (#368): a replacement may retain the original wording while still adding the missing obligation.
* **Run 2:** the proposal contained an edit targeting clause `5.4`, which does not exist in the draft -> `apply_edits` refused the proposal as a whole (`legal.structured_repair_failed: target clause 5.4 does not exist`); the fallback regeneration ran and the audit failed (8 findings, score 0.478, grounding 0.478).

## Root causes

1. **All-or-nothing proposal application.** One invalid edit (a hallucinated clause id, or an edit whose replacement retains the original wording) discards all valid edits and forces a full regeneration, losing the targeted-repair benefit and producing a fresh draft with new findings.
2. **Model clause-id accuracy.** The Legal model proposed an edit for a clause that does not exist; deterministic validation correctly refused it, but the flow had no recovery path (e.g. reject only that edit, re-ask for it against the real numbering, or apply the valid subset and report the unresolved finding).
3. **Live drafting quality remains the limiting factor.** Even after a clarified brief and targeted-repair infrastructure, the full regenerations produced 8-9 findings and failed the unchanged audit; this is consistent with the independent FAIL 0.643 and is not explained away by it.

## Proposed engineering remediation (requires a new product decision for further live runs)

1. **Partial application with per-edit outcomes:** validate every proposed edit independently; apply and verify the valid ones, record each rejected edit with its reason, and keep the unresolved findings open instead of discarding the whole proposal.
2. **Clause-id grounding:** pass the exact clause ids/headings with the draft and require edits to target them; on a missing id, re-ask once with the valid list (bounded) or mark the finding unresolved.
3. **Retry budget accounting:** count this recovery within the same correction cycle; never exceed the authorised audits and cap.
4. Deterministic tests for: valid subset applied + unresolved finding reported; unknown clause id rejected without losing other edits; replacement-retains-wording accepted (already #368); cycle/limit accounting preserved.

## State

The approval -> provisioning sequence is not demonstrated: no live run passed the audit. #298, #303, #272 and FIN-509 remain open; the film is not published. The live-generation budget is exhausted; another live run requires a new owner decision.
