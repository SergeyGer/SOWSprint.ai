# Phase 5.17B — offline historical severity recalculation

- Legacy rules: `5.8B-1`
- Activated rules: `5.16B-1`
- Historical audit records and verdicts were read only and are not rewritten.

| Audit entry | Revision | Role | Legacy blocking | Activated blocking | Severity changes |
|---|---:|---|---:|---:|---:|
| 0001-audit-18f09d8a59c1638e | 1 | primary (legacy single audit) | 2 | 2 | 0 |
| 0002-audit-d08d8040e4a26621 | 2 | primary (legacy single audit) | 2 | 2 | 0 |
| 0004-audit-5180ab6de428e31b | 3 | primary (legacy single audit) | 1 | 1 | 0 |
| 0006-audit-462a27e9677a3d32 | 4 | primary (legacy single audit) | 0 | 0 | 0 |
| 0008-audit-11faa7aab9b44f38 | 5 | primary (legacy single audit) | 1 | 1 | 0 |
| 0010-audit-14a898e3385500ea | 6 | primary | 0 | 0 | 0 |
| 0012-audit-14a898e3385500ea | 6 | diagnostic | 0 | 0 | 0 |
| 0014-audit-14a898e3385500ea | 6 | diagnostic | 0 | 0 | 0 |

Result: no historical blocking count or severity was changed by activating the prepared `acceptance_payment_blocking_contradiction` rule. Ordinary stylistic ambiguity remains MEDIUM; only acceptance/payment-blocking contradictions are protected from the advisory HIGH→MEDIUM ceiling.
