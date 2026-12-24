# Phase 5.3 — clarification workflow end-to-end (offline, deterministic)

**OFFLINE DEMONSTRATION:** mock provider, temporary store, scripted critic returning an explicit **PASS** verdict for the fresh audit. This is not a live model audit and makes no live call. The Workspace page (`demo/pages/7_Clarifications.py`) uses the same store calls shown below.

## 1. Missing commercial term -> question, repair stopped, approval blocked

- finding: `Clause 5.2` — The payment schedule and commercial fee are missing.
- Workspace `all_open()`: 5 question(s); clause `Clause 5.2`; category `missing_commercial_or_organisational_data`
- question: The contract cannot state the commercial or organisational terms at Clause 5.2 without customer input. Please provide the missing data the audit asks for: The payment schedule and commercial fee are missing.
- reason: the required commercial or organisational data is not in the brief
- automatic repair of the affected condition allowed: `False`
- approval blocked: `True`

**Reference documents are not customer commitments.** Reference: Standard Payment Policy v3 (internal reference document, not agreed customer terms). It is shown for context only and is never turned into an agreed payment term.

## 2. Partial answer still blocks

- partial answer stored verbatim: "Payment split 40/60 seems acceptable; final fee amount to be confirmed."
- status: `open`
- approval still blocked: `True`
- automatic repair still disallowed: `True`

## 3. Complete answer -> requirements addendum

- complete answer stored verbatim: "Payment is 40% on signature and 60% on final acceptance; fees are EUR 120,000."
- status: `open`; approval blocked: `True`
- Workspace `answered_run_ids()`: ['run-b925f44478a8']
- requirements addendum:

```text
Customer clarifications (verbatim answers; no terms were inferred):
- [Clause 5.2] The contract cannot state the commercial or organisational terms at Clause 5.2 without customer input. Please provide the missing data the audit asks for: The payment schedule and commercial fee are missing. (source revision 1)
  Customer answer: Payment is 40% on signature and 60% on final acceptance; fees are EUR 120,000.
```

- updated requirements scope constraints: 2

## 4. New revision, applied answer, fresh audit with explicit verdict

- revision rows before: 1; after: 2; new revision stored: `2`
- clarification request id supplied to revise: `clar-b16311c610c9b020` (stored answered, source revision 1; no free-text marker authorisation)
- answer applied to the affected clauses in the stored candidate: `True`
- fresh audit verdict (offline scripted): **PASS**; audit report summary: Offline scripted fresh audit: PASS (not a live model verdict).
- working revision after Candidate Acceptance: **Revision 2** (canonical store row; document index 1; status `accepted`)
- checkpoint document revision index: 1; stored row 2; outcome document index 1 — canonical Revision 2 is the accepted candidate and is what Workspace/export use
- approval/publication were not granted automatically; approval still requires the human reviewer decision, and no external write occurred.

## Result

OFFLINE: commercial question raised -> repair stopped and approval blocked -> partial answer still blocked -> verbatim complete answer -> addendum in requirements -> new revision via the normal revision path -> answer applied to the affected clauses -> fresh mock audit returned an explicit **PASS** verdict -> Candidate Acceptance accepted the revision; approval remains a human decision. No reference document was converted into a commercial commitment and no live call was made.
