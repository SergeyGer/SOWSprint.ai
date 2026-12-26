# Phase 5.15B — severity-downgrade analysis (advisory only)

**Status: analysis only. The severity rules were not changed. `SEVERITY_RULES_VERSION` remains
`5.8B-1`. Any rule change needs separate owner approval.**

## Question

Is the automatic HIGH→MEDIUM downgrade justified for contradictions capable of blocking
acceptance or payment?

Under the current deterministic calibration (`calibrate_severity_decision`), a finding whose
category is `ambiguity` or another advisory category is capped at MEDIUM unless it matches one
of the four narrow mandatory topics. The Revision 4 audit is the concrete evidence:

| Revision 4 finding | Critic category | Critic severity | Calibration | Capability of blocking |
|---|---|---:|---|---|
| `5; Schedule 1, SOWB-13` hypercare visibility | ambiguity | high | downgraded to medium | M4 acceptance and therefore P5/P6 |
| `4; payment_schedule.P1` offline-demonstration conflict | ambiguity | medium | retained | P1 payment |
| `15` no Supplier final-reconciliation deadline | commercial_risk | medium | retained (blocking category) | overpayment refund / reconciliation |

The first two findings are drafting contradictions, not stylistic ambiguity. A party could
argue that M4 cannot be accepted, or that P1 is not earned, until an event that cannot occur or
that was never intended. That is precisely the "contradiction capable of blocking acceptance or
payment" class.

## Assessment

1. **Category alone is not a safe proxy for impact.** The existing Phase 5.8B policy already
   acknowledges this for four mandatory topics. An ambiguity in a payment or acceptance trigger
   can have the same commercial effect as a missing clause or a wrong amount. The advisory
   ceiling therefore produces a **false negative** in this class.
2. **Revision 4 demonstrates the failure mode.** The raw Critic response contained one high
   finding. Calibration changed it to medium solely because the category was `ambiguity`. The
   document-quality verdict still failed because active findings remained, but a gate that used
   only the calibrated blocking count would have lost the signal from the SOWB-13 contradiction.
3. **The downgrade is not needed for stylistic ambiguity.** Genuine stylistic ambiguity that
   cannot block acceptance or payment can remain advisory. The problem is the automatic,
   category-wide ceiling, not the existence of the ceiling.
4. **A narrow, evidence-anchored rule would be safer than removing the ceiling.** A future
   mandatory rule could require the finding text to identify (a) an acceptance, Final
   Acceptance, hypercare/warranty start or payment trigger and (b) a contradictory or
   unresolvable condition. That would escalate only the targeted class and leave ordinary
   drafting ambiguity advisory.
5. **Do not change severity rules in this phase.** Revision 5 is being assessed under the
   unchanged severity policy, so the audit comparison across Revisions 1–5 remains coherent.
   Candidate Acceptance, document-quality thresholds and blocking severity rules are not
   weakened, relaxed or re-interpreted here.

## Recommendation

**Not justified as a general automatic HIGH→MEDIUM rule for acceptance/payment-blocking
contradictions.** The owner should separately approve a narrow mandatory severity rule with
explicit patterns for acceptance/payment/gate contradictions (with negative tests so ordinary
ambiguity is not escalated). Until that approval, keep `5.8B-1` unchanged and report the
calibrated and raw verdicts side by side, as this phase does. Revision 5 fixes the concrete
Revision 4 contradictions deterministically; that fix is independent of any future severity
policy change.
