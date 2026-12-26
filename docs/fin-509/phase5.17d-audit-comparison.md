# Phase 5.17D — three audits of frozen Revision 7

- Document SHA-256: `e58e16c7324eb51ce7f8b25f2dcd4197334659a5cbda8ee044c52a86dbf0b142`
- Audit group: `audit-group-873c1b5fcfd6432a`
- Primary outcome: **FAIL**
- Revision 7 status: **rejected**

| Audit | Role | Entry | Execution | Document quality | Candidate Acceptance | Blocking | Advisory | Grounding | Raw / calibrated | Prompt / completion / cached | Cost USD |
|---:|---|---|---|---|---|---:|---:|---:|---|---|---:|---:|
| 1 | primary | 0016-audit-0f797511301e994b | PASS | FAIL | ACCEPTED | 0 | 1 | 1.0 | 0.88 / 0.95 | 49618 / 1710 / 0 | 0.058168 |
| 2 | diagnostic | 0018-audit-0f797511301e994b | PASS | PASS | ACCEPTED | 0 | 0 | 1.0 | 1.0 / 1.0 | 49618 / 1702 / 49615 | 0.010994 |
| 3 | diagnostic | 0020-audit-0f797511301e994b | PASS | FAIL | ACCEPTED | 0 | 2 | 1.0 | 0.84 / 0.9 | 49618 / 2106 / 49615 | 0.013014 |

## Consolidated unique findings

| ID | Finding | Severity | Category | Sources | Origin |
|---|---|---|---|---|---|
| REV7-FINDING-1 | repeated_rejection_contradiction | medium | ambiguity | primary, diagnostic | introduced by Revision 7 B23 acceptance_process sync |
| REV7-FINDING-2 | sowb9_external_calls | medium | scope_drift | diagnostic | newly detected existing |

## Why the findings were not detected earlier

- **REV7-FINDING-1:** The B23 edit added the new grounds but left the earlier 'previously stated non-conformities' sentence in acceptance_process; the Phase 5.17 deterministic check only searched Clause 5, not the narrative field.
- **REV7-FINDING-2:** The SOWB-9 dry-run criterion's 'external writes' wording predates Revision 7 and was not raised by the three Revision 6 audits; the Phase 5.17 checks did not compare it with the zero-external-calls brief metric.

No further paid Critic call, Legal call, LLM repair or full regeneration was made.
