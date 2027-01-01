# Phase 5.20B · Revision 9 · Attempt 02 — audit comparison

Attempt 01 has **no quality verdict** (technical stop; placeholder 0.0 excluded) and is excluded from all agreement and correction statistics below. Only Attempt 02's three completed audits are compared.

## Per-audit results

| # | Role | Entry | Execution | Quality | Raw → calibrated | Blocking / advisory | Candidate Acceptance | Grounding | Hallucination | Prompt | Completion | Cached | Cost USD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | primary | `0030-audit-354afa7fe7b5483d` | PASS | FAIL | 0.68 → 0.7 | 1 / 0 | REJECTED | 1.0 | 0.0 | 58207 | 1832 | 0 | 0.067367 |
| 2 | diagnostic | `0032-audit-354afa7fe7b5483d` | PASS | FAIL | 0.7 → 0.7 | 1 / 0 | REJECTED | 1.0 | 0.0 | 58207 | 1400 | 58204 | 0.009913 |
| 3 | diagnostic | `0034-audit-354afa7fe7b5483d` | PASS | FAIL | 0.82 → 0.9 | 0 / 2 | ACCEPTED | 1.0 | 0.0 | 58207 | 1834 | 58204 | 0.012083 |

All three audits: `audit_execution_status=PASS`, `document_quality_status=FAIL`, `findings_complete=true`, `degraded=false`, mandatory checks complete, 17 clauses checked, 6 deterministic check groups completed. No retry, legal call, repair or regeneration.

## Finding-set overlap

| Pair | Shared normalized findings | Normalized Jaccard (issue families) | Shared literal fingerprints | Literal Jaccard | Description token Jaccard |
|---|---|---|---|---|---|
| 1-2 | 1 | 1.0 | 0 | 0.0 | 0.478261 |
| 1-3 | 1 | 0.5 | 0 | 0.0 | 0.25 |
| 2-3 | 1 | 0.5 | 0 | 0.0 | 0.333333 |

- Normalized sets use one issue family per unique finding; literal sets use exact normalized `location :: description` fingerprints. Paraphrases therefore match under the normalized measure and differ under the literal measure.
- Common finding across all three: REV9-A2-FINDING-01 (DoD Revision 8 vs 9).
- Unique to diagnostic 2: REV9-A2-FINDING-02 (Clause 6.2/6.6 ambiguity).
- Finding counts: 1 / 1 / 2.

## Agreement, contradictions and reproducibility

- Audit execution: 3/3 PASS — unanimous and complete.
- Document quality: 3/3 FAIL — unanimous.
- Candidate Acceptance: 2 REJECTED (primary 0030, diagnostic 1 0032) vs 1 ACCEPTED (diagnostic 2 0034) — split.
- Shared DoD defect: found by all three; severity high/high/medium.
- Clause 6.2/6.6 ambiguity: diagnostic 2 only; primary and diagnostic 1 silent.
- Quality scores: raw 0.68/0.70/0.82 → calibrated 0.70/0.70/0.90.

Execution and the quality-FAIL verdict are reproducible across the three calls. Defect detection is stable for the DoD conflict but not for Clause 6.2/6.6. Acceptance and severity are reviewer-dependent and not stable. One three-call attempt is not a statistical sample; no further calls were authorised.

## Cost and tokens

| # | Model / provider | Prompt | Completion | Cached | Cost USD |
|---|---|---|---|---|---|
| 1 | gpt-6.1-terra / openai | 58207 | 1832 | 0 | 0.067367 |
| 2 | gpt-6.1-terra / openai | 58207 | 1400 | 58204 | 0.009913 |
| 3 | gpt-6.1-terra / openai | 58207 | 1834 | 58204 | 0.012083 |
| **Total** | **gpt-6.1-terra / OpenAI** | **174621** | **5066** | **116408** | **0.089363** |

Phase 5.20B spent USD 0.089363 of USD 3.00; phase remaining USD 2.910637. Overall approved spend USD 15.27633; overall remaining USD 8.72367; ledger attempts 18.

Attempt 01: USD 0.00, audit execution ERROR, no quality verdict, excluded from quality and correction statistics.
