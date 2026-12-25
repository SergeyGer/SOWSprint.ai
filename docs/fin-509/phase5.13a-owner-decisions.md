# Phase 5.13A — synthetic owner commercial decisions B7–B9 (Scenario B)

**Synthetic demonstration only — not legal advice, not a real signature and not real approval.**
These decisions continue the B1–B6 series recorded for Scenario B in Phase 5.12B. They are
recorded under the Clause 7 procedure as a **synthetic written variation** in
`SYN-COMMERCIAL-VARIATION-01`; no real signature, legal opinion, approval, invoice or payment is
represented. All previous decisions and all historical Revision 1–2 audits/statuses remain valid.

- Record version: **5.13A-1**
- Active commercial-requirements record: **`commercial-terms.json` version 5.13A-2**
- Prior commercial record: **5.12B-1**, archived at
  `docs/fin-509/scenario-b/archive/commercial-terms-v5.12B-1.json`
- Prior semantic map: archived at
  `docs/fin-509/scenario-b/archive/semantic-support-matrix-v5.12B-1.json`
- Rule version: **5.13B-1**
- Phase 5.13C status: **not yet live-audited**; deterministic Revision 3 candidate only.

| ID | Topic | Status | Primary implementation |
|---|---|---|---|
| B7 | Liability caps: general USD 480,000 and one combined increased aggregate cap USD 960,000 | implemented in fixtures + Revision 3 candidate | Clause 9, Schedule 2, commercial liability object, liability evidence, consistency checks |
| B8 | P1 earning conditions and termination final reconciliation | implemented in fixtures + Revision 3 candidate | Clause 15, Schedule 2, P1 trigger, reconciliation calculator and automatic tests |
| B9 | Retention, Severity 1 classification and order of precedence | implemented in fixtures + Revision 3 candidate | Clauses 10, 6 and 17, commercial structured parameters, consistency checks |

## B7 — Liability caps

Each Party's limited liability is now:

- **general aggregate cap: USD 480,000**;
- **one combined increased aggregate cap: USD 960,000** for data-protection breaches,
  intellectual-property infringement and confidentiality breaches;
- **total limited liability across all categories: no more than USD 960,000**;
- the caps **do not add to USD 1,440,000**; the same damage is counted once; and the fixed
  amounts are independent of payments made.

The exceptions remain gross negligence, wilful misconduct, death or personal injury, and where
limitation is prohibited by applicable law. The project price and six-payment schedule are
unchanged. The old “excluded heads” position (data-protection, IP and confidentiality outside
any cap) is superseded.

Implemented in Clause 9, Schedule 2, the structured `liability` object in
`scenario-b/commercial-terms.json`, `SYN-LIABILITY-CAP-01` and
`SYN-COMMERCIAL-VARIATION-01-C1`, the semantic support matrix, and the parameter-driven
consistency checks. `cap_basis` records the synthetic confirmation and variation only.

## B8 — Termination reconciliation and P1

**P1 USD 48,000** is a standalone mobilisation fee. It is fully earned only once **both** the
project kick-off has been held **and** the initial version of the agreed Blueprint has been
recorded. After both conditions, P1 is non-refundable solely due to early termination.

On termination for convenience the earned total includes, without double counting:

1. P1 if its earning conditions are met;
2. the value of fully accepted milestones;
3. the pro-rata value of the unfinished milestone under the accepted-story-points rule;
4. P6 only on Final Acceptance and acceptance-pack transfer conditions; and
5. documented non-refundable third-party costs at actual cost.

The maximum aggregate earned amount remains **USD 480,000**. Final reconciliation tracks
**earned, invoiced, credited, paid and refunded** separately: a positive balance creates an
additional invoice for the difference; zero creates no invoice; a negative balance creates a
Credit Note reducing unpaid debt; an overpayment actually received above earned is returned to
the Customer within **30 calendar days after final reconciliation**; and there is **no
carry-forward** to future projects.

Implemented in Clause 15, Schedule 2, the P1 payment trigger, the structured
`termination_reconciliation` object, termination/payment evidence and
`SYN-COMMERCIAL-VARIATION-01-C2`. The deterministic calculator is
`scenario_b_rules.termination_reconciliation`.

Automatic offline tests (no additional cost) cover at least the seven required cases:

| Case | Required result | Test |
|---|---|---|
| P1 paid, kick-off held, no story points accepted | refund USD 0 | `test_p1_paid_after_conditions_and_no_story_points_has_no_refund` |
| P1 mistakenly paid before kick-off conditions | refund USD 48,000 | `test_p1_paid_before_conditions_is_refunded_in_full` |
| P1 invoiced before conditions but unpaid | Credit Note USD 48,000, refund USD 0 | `test_p1_invoiced_before_conditions_but_unpaid_creates_credit_note_only` |
| P1 paid + M1 fully accepted, P2 not yet invoiced | additional invoice USD 72,000 | `test_p1_paid_plus_m1_accepted_and_p2_not_invoiced_invoices_the_difference` |
| All obligations complete and fully paid | balance 0 | `test_all_obligations_complete_and_paid_reconciles_to_zero` |
| Earned calculation exceeds USD 480,000 | cap applies | `test_earned_calculation_above_the_cap_is_capped` |
| Separate tracking and pro-rata | five tracked amounts; accepted-story-points pro-rata | `test_tracking_keeps_earned_invoiced_credited_paid_and_refunded_separate`, `test_pro_rata_unfinished_milestone_uses_accepted_story_points` |

## B9 — Retention, Severity 1 and precedence

- **Retention (Clause 10):** synthetic test data is deleted **90 calendar days after Final
  Acceptance** or **30 calendar days after early termination**, whichever applicable period
  occurs earlier. Archiving is allowed only as an intermediate operation before mandatory
  deletion; deletion (including archived data) is logged in the audit trail.
- **Severity 1 (Clause 6):** total system unavailability, critical data loss or corruption, or
  unavailability of a critical function with no acceptable workaround. The responsible Service
  Manager classifies initially; in dispute, pending agreement, the **higher** criticality
  applies. The SLA remains a **4-hour response and 1 Business Day restoration from incident
  registration**.
- **Precedence (Clause 17):** **Signature Page → Schedule 2 → substantive SOW clauses →
  Schedule 1 → fixed Blueprint**.

Availability **99.0%**, hypercare **30 days**, warranty **90 days**, **no monetary service
credits**, and the single **Final Acceptance** start point are unchanged.

Implemented in Clauses 10, 6 and 17, the structured `retention`, `service_levels` and
`precedence` objects, the relevant synthetic evidence sources and
`SYN-COMMERCIAL-VARIATION-01-C3`.

## Versioning and historical preservation

The active commercial record is version **5.13A-2**; the previous **5.12B-1** record and its
semantic support map are preserved byte-for-byte under
`docs/fin-509/scenario-b/archive/`. Phase 5.13B recomputes the saved live Revision 2 against
the archived prior parameters and against the new B7–B9 parameters without overwriting any
audit or status. See `docs/fin-509/phase5.13b-rules-recompute.json` and
`docs/fin-509/phase5.13ab-report.md`.

## Boundaries

Paid/live LLM calls **0**; network calls **0**; external writes **0**; Scenario A files modified
**0**; historical Revision 1–2 audits/statuses modified **0**; commits **0**; approval,
publication, provisioning, Jira/Notion, Film, verifier and customer contact **none**.
