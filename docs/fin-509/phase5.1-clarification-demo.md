# Phase 5.1 — clarification workflow demonstration (offline, deterministic)

Run with the mock provider and a temporary run store; **no live model call, no external write**. The audit finding below stands in for a critic finding that needs customer data; the code path is the same one the critic uses (classification, persistence, repair stop, approval guard, answer, addendum, new revision, fresh audit).

## 1. Finding requires a customer decision

- finding: `Clause 5.2` — The payment schedule and commercial fee are missing.
- classification: `missing_commercial_or_organisational_data`
- automatic repair of the affected condition allowed: `False`
- approval blocked while open: `True`
- status of the question: `open`

**Question shown to the customer:** The contract cannot state the commercial or organisational terms at Clause 5.2 without customer input. Please provide the missing data the audit asks for: The payment schedule and commercial fee are missing.

**Why:** the required commercial or organisational data is not in the brief

## 2. Customer answer (stored verbatim)

**Answer:** Payment is 40% on signature and 60% on final acceptance; fees are EUR 120,000.

- approval still blocked while open: `True` (false after answer)

## 3. Requirements addendum

```text
Customer clarifications (verbatim answers; no terms were inferred):
- [Clause 5.2] The contract cannot state the commercial or organisational terms at Clause 5.2 without customer input. Please provide the missing data the audit asks for: The payment schedule and commercial fee are missing.
  Customer answer: Payment is 40% on signature and 60% on final acceptance; fees are EUR 120,000.
```

**Requirements updated:** the addendum is appended to `constraints` in the requirements scope (constraint count now 2).

## 4. New revision with a fresh audit

- revision rows before: 1; after: 2
- new revision stored: `2`, status `rejected`
- audit record on the new candidate: {"passed": null, "findings": 0}
- current working revision after Candidate Acceptance: 0
- In this offline mock path the re-audit produced no verdict (`audit_passed` is null), so Candidate Acceptance keeps the previous revision as current and records `no complete fresh audit`; the candidate stays in history and approval remains blocked. With a verdict-bearing fresh audit the candidate is accepted or rejected by the same tracking rules. No approval or publication happens in this demo.

## Result

The complete path is exercised without paid calls: question raised from a finding → auto-repair stopped and approval blocked → verbatim customer answer → addendum added to requirements → new revision created via the normal revision path → re-audit attempted and recorded. In this mock path the re-audit carries no verdict, so the candidate is rejected and approval stays blocked — the fail-closed behaviour is demonstrated. Nothing was approved, published or provisioned.
