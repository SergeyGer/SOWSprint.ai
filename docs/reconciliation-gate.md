# Bounded reconciliation and the publication gate

RAG-103C (#68).

---

## Verification that only reports is advice

Verification that reports is advice. Verification that **gates** is a control — and it has to gate the
same way the audit does, through the same publication policy, or there are two rules that can
disagree.

## The loop is bounded at two, and the bound is the point

A repair loop that can run freely either converges or does not, and the difference is only visible
after it has run. Two attempts is enough for a model to act on a specific finding; a third is usually
the same rewrite with different words, and an unbounded loop is how a drafting step becomes a cost
incident.

When the budget runs out the result is **not** a failure to hide: the claims that remain contradicted
are reported and the gate blocks on them. A loop that gives up silently is worse than no loop.

### What is rewritten, and what is not

**Only contradictions are flagged for rewriting.** An unsupported or evidence-less claim is not a
drafting defect — rewriting the clause cannot produce evidence, and treating it as one would churn
the document without improving the verdict.

**Locked and unflagged clauses come out byte-for-byte identical.** Checked by comparing digests, not
by intending it: a rewrite that reformats an agreed clause is a change nobody approved.

## The gate

| Condition | Result |
| :-- | :-- |
| Any contradicted claim | **blocked** — `verification_contradicted` |
| Verification did not complete | **blocked** — `verification_incomplete` |
| Clean | not blocked by verification |

Verification is checked **before** approval, because an approval of a document whose claims the
corpus contradicts is an approval of something known to be wrong, and the reason should name that
rather than "not approved".

The second row matters as much as the first: *"nothing was contradicted"* is a statement about a
check that did not run, and a gate that treats it as a pass is a gate that can be satisfied by
breaking verification.

Dry-run is never blocked — it writes nothing, and refusing to validate a plan removes the one
operation that is safe by construction.

## The human override

An override is allowed **only with a reason**, and it is recorded as an override:

* the decision note carries an `OVERRIDE:` segment, alongside what it overrode — an override is not
  allowed to hide what it set aside;
* a separate **`verification_override` event** is written to the audit trail, so a reader can find
  overrides without parsing decision notes;
* the machine result is **never changed**. An override does not convert `contradicted` into
  `supported`; it records that a person accepted the risk.

## Approval binds to a snapshot

A decision names the verification snapshot it was taken against. A different snapshot means the
document moved after verification, and the approval is refused — with the override as the only way
past it, recorded as an override.

## Acceptance criteria

| Criterion | Status |
| :-- | :-- |
| Verification integrated into the legal → critic path | **partly** — the gate and the loop exist; the graph does not call them yet |
| Rewrite only flagged passages, max two attempts, re-verify | **done** |
| Recompute audit after changes; agreed clauses byte-identical | **partly** — clause identity is enforced; the audit is recomputed by the caller |
| A contradiction blocks live provisioning | **done**, tested |
| A human override is logged separately and never converts a result | **done**, tested |
| Approval binds to revision and verification snapshot | **done** |
| Dry-run, offline, cost limits, crash behaviour intact | **done** — the gate only adds a refusal |

## Not done, stated

| Missing | Consequence |
| :-- | :-- |
| Wiring the loop into the graph | the components are tested; `nodes.py` does not run reconciliation between legal and critic |
| Recomputing the audit automatically | the reconciliation returns the revised document; the caller must re-run the audit |
| A schema field for the override | stored as a structured note segment plus an event, because a migration for two fields was not worth the risk in this change |
