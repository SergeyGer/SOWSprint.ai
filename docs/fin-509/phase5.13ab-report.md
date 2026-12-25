# Phase 5.13A/B report — Scenario B synthetic owner decisions B7–B9 and deterministic rule fix

**Bottom line.** The synthetic owner decisions **B7, B8 and B9** are recorded as a new versioned
commercial-requirements record (`5.13A-2`) with the prior `5.12B-1` snapshot preserved. The three
Revision 2 deterministic false-positive findings are cleared by parameter-driven, equivalence-aware
checks (`SCENARIO_B_RULES_VERSION = 5.13B-1`). The offline recompute of the saved Revision 2 proves
the false-positive fix **3/3 → 0/0** with the saved parameters. Applying the new B7–B9 parameters
to that older document correctly finds **12/12** substantive missing-decision gaps. A deterministic,
**not-yet-audited** Revision 3 candidate applies the decisions and passes all deterministic checks
(0 findings, semantic 37/37, grounding 1.0). No paid/live LLM, network, external write, approval,
publication, provisioning, Jira/Notion, Film, verifier or customer contact occurred.

> **SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.** No result here is a
> real contract, signature, payment, legal opinion or approval.

## 1. Scope and boundaries

- Phase 5.13A = owner decisions B7–B9. Phase 5.13B = deterministic check audit, equivalence-aware
  structured checks, tests and offline Revision 2 recompute.
- Zero paid/live LLM or network calls; external writes **0**; no commit.
- The Scenario A artifacts, `phase5.12a-*`, `phase5.11*`, `run-0627ffc6a2ac`, `data/runs.db`,
  `data/clarifications.db` and the historical Revision 1–2 live result/status/audit records were
  not changed. The private audit trail still verifies as **2 records / 20 files / 0 errors**.
- No real approval, publication, provisioning, Jira/Notion write, Film call, verifier or customer
  contact occurred.
- Historical `scripts/phase512b_resume.py` targets the Phase 5.12 result files and must not be
  rerun for Phase 5.13C.

## 2. Phase 5.13A — versioned owner decisions B7–B9

The active commercial record is `docs/fin-509/scenario-b/commercial-terms.json` version
**5.13A-2**. The prior **5.12B-1** record and semantic matrix are preserved byte-for-byte under
`docs/fin-509/scenario-b/archive/`. The decisions are recorded in
`phase5.13a-owner-decisions.{md,json}`. They are treated as a synthetic written variation under
Clause 7 in `SYN-COMMERCIAL-VARIATION-01`; **no real signature, approval or legal opinion is
created or imitated**.

| ID | Decision | Implementation |
|---|---|---|
| **B7** | General aggregate liability cap **USD 480,000**; one combined increased aggregate cap **USD 960,000** for data-protection, IP and confidentiality breaches; total limited liability across all categories **≤ USD 960,000**; caps do not add to **USD 1,440,000**; same damage counted once; fixed amounts independent of payments; exceptions for gross negligence, wilful misconduct, death/personal injury and mandatory law; project price/payment schedule unchanged. | Clause 9; Schedule 2; structured `liability` object; `SYN-LIABILITY-CAP-01` and `SYN-COMMERCIAL-VARIATION-01-C1`; semantic-support claims; checks and negative tests. |
| **B8** | P1 **USD 48,000** standalone mobilisation fee, fully earned only after **both** kick-off held **and** initial Blueprint version recorded; after both, non-refundable solely due to early termination. Earned includes P1 if earned, fully accepted milestones, pro-rata unfinished milestone, P6 only on Final Acceptance + acceptance-pack transfer, and documented non-refundable third-party costs at actual cost. Maximum aggregate earned **USD 480,000**, no double counting. Final reconciliation: positive → additional invoice; zero → no invoice; negative → Credit Note reducing unpaid debt; overpayment actually received above earned returned within **30 calendar days after final reconciliation**; no carry-forward. Track earned, invoiced, credited, paid and refunded separately. | Clause 15; Schedule 2; P1 payment trigger; structured `termination_reconciliation` object; termination/payment evidence; `termination_reconciliation` calculator; seven required automatic scenarios plus pro-rata/tracking tests. |
| **B9** | Retention: delete synthetic test data **90 calendar days after Final Acceptance** or **30 calendar days after early termination**, whichever applicable period occurs earlier; archiving only as an intermediate operation before mandatory deletion; deletion logged. Severity 1: total system unavailability, critical data loss/corruption, or critical function unavailable with no acceptable workaround; initial classification by responsible Service Manager, higher criticality applies in dispute pending agreement; SLA remains **4-hour response / 1 Business Day restoration from incident registration**. Precedence: **Signature Page → Schedule 2 → substantive SOW clauses → Schedule 1 → fixed Blueprint**. Availability 99.0%, hypercare 30 days, warranty 90 days, no monetary service credits and the single Final Acceptance start point are unchanged. | Clauses 10, 6 and 17; structured `retention`, `service_levels`, `precedence` objects; `SYN-DPO-01`, `SYN-SLA-HYPERCARE-01`, `SYN-COMMERCIAL-01`, `SYN-COMMERCIAL-VARIATION-01-C3`; semantic-support claims; checks and negative tests. |

The evidence corpus is now **15 synthetic sources / 33 chunks**: the 14 prior sources plus
`SYN-COMMERCIAL-VARIATION-01` (four chunks covering B7, B8, B9 and the Clause 7 synthetic
variation). The semantic-support matrix is version
`scenario-b-semantic-support-5.13B-1` with **37 material claims**. The controlled-live
configuration is version **1.1.0** and binds the new semantic version and commercial parameters.

## 3. Phase 5.13B — deterministic check audit

### False positives in the saved Revision 2

| # | Old check | Revision 2 wording | Disposition |
|---|---|---|---|
| 1 | Clause 9 required the exact fragment `fixed at usd 480,000` | Clause 9.1 said the fixed general cap “is USD 480,000” / “capped at this fixed amount” | replaced by structured general/increased-cap and non-additivity checks |
| 2 | Clause 5 and Clause 8 required the exact fragment `intermediate milestone acceptance does not start` | Clause 5.7 said “Intermediate milestone acceptance starts neither hypercare nor the warranty” | replaced by equivalent-form checks (including “starts neither”, “no intermediate … starts”, “only Final Acceptance …”) |
| 3 | Clause 5 required the exact fragment `not conditional on the start of the warranty` | Clause 5.6 said “Final Acceptance is not conditional on warranty start or on payment” | replaced by semantic non-circularity checks (not conditional / does not depend / neither … nor is a condition; affirmative conditional wording still rejected) |

### Other similar checks audited and replaced

The same exact-fragment pattern existed in other commercial-wording checks and was replaced:

- Clause 6: exact `no monetary service credits`, `no separate monthly run fee`, `10%`/`service
  credits are limited to`, and `hypercare starts on final acceptance`.
- Clause 8: exact `90 calendar days from final acceptance` and
  `intermediate milestone acceptance does not start`.
- Clause 9: exact `fixed general liability cap of USD 480,000` and the fees-formula phrases.
- `validate_commercial_terms`: exact `service_credits` phrases, exact warranty-scope phrasing,
  exact final-trigger phrasing, and the liability-cap-basis forbidden-fragment loop.

All commercial wording checks now derive the required amount, category, period, rank and polarity
from the structured commercial record and accept equivalent formulations. Real contradictions,
wrong amounts, meaning inversions and missing obligations still produce blocking HIGH findings.
Non-commercial deterministic checks (Blueprint conformance, schedule completeness, semantic
citation support, PDF consistency, exact approved payment/heading matching) were audited and
left structural. Fixed identity/value checks (USD, German law, Berlin, exact agreed amounts and
exact headings) remain exact because they identify a required value rather than one wording.
No check was deleted and no severity was lowered.

### Tests added

- `tests/test_phase513_scenario_b_rules.py`: positive equivalent wording for liability, single
  start point/non-circularity, Severity 1/classification/SLA, retention and precedence; negative
  tests for wrong general cap, additive USD 1,440,000 inversion, missing increased cap, intermediate
  acceptance/hypercare inversion, circularity inversion, missing service-credit prohibition,
  missing retention period, wrong precedence, missing P1 condition, and wrong structured values.
- `tests/test_phase513_scenario_b_owner_decisions.py`: versioning/archive preservation, B7/B8/B9
  content, all required B8 reconciliation scenarios, pro-rata and tracking, deterministic Revision 3
  assembly and no-regression expectations.
- Existing Scenario B/live tests updated for the new structured caps, 33 chunks, live-config
  version and Revision 2 approval digest.

## 4. Offline Revision 2 recompute — before/after

Source: the immutable saved live Revision 2 audit record
`0002-audit-d08d8040e4a26621` (input SHA-256
`28d9204bc6b6aaede75c6fc736dfa33024052a1e1d2161dcf5520bd82f26470f`). No Critic call was made.

| Layer | Historical Rev 2 (rule 5.12B-1) | Rule 5.13B-1 with archived 5.12B-1 parameters | Rule 5.13B-1 with B7–B9 parameters | Deterministic Rev 3 candidate |
|---|---:|---:|---:|---:|
| Deterministic commercial consistency | **3 findings / 3 blocking** | **0 / 0** | **12 / 12** | **0 / 0** |
| Semantic citation support | PASS (32/32) | PASS (32/32) | PASS (37/37) | PASS (37/37) |
| Blueprint / schedule completeness | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Historical Critic findings | 5 (not recomputed) | not recomputed | not recomputed | not audited |
| Saved overall verdict | 8 findings / 5 blocking, REJECTED | unchanged history | not a verdict | NOT_AUDITED |

Reading the table:

1. The **false-positive isolate** uses the saved document and its original parameters. The three
   old blocking findings become **0**. This is the fix requested for 5.13B.
2. The **B7–B9 gap scan** uses the new active parameters. The saved Revision 2 predates B7–B9, so
   the 12 findings are genuine missing obligations, not false positives. They cover Clause 9
   (B7 caps/non-additivity/exceptions/uncapped contradiction), Clause 15/P1 trigger (B8), Clause 10
   (B9 retention), Clause 6 (B9 Severity 1), Clause 17 (B9 precedence) and Schedule 2.
3. The **Revision 3 candidate** applies the decisions and has no deterministic finding. It has not
   been audited, so this is not a pass verdict.

The historical saved Revision 2 remains **audit execution PASS / document quality FAIL /
Candidate Acceptance REJECTED / 8 findings / 5 blocking**; none of that history was overwritten.
The 5 historical Critic findings are retained as history and are not recomputed by this offline task.

## 5. Deterministic Revision 3 handoff

`src/sowsprint/review/scenario_b_upgrade.py` exposes
`load_saved_revision_document()` and `build_scenario_b_revision_3_candidate(...)`. The function
reads the exact saved parent (read-only), replaces only the clauses and fields affected by B7–B9
from the approved revised templates, attaches the approved Schedule 1/Schedule 2/payment schedule/
evidence list through the existing normaliser, and verifies there are no unexpected changes.

- Changed clauses: **6, 7, 9, 10, 15, 17**.
- Unchanged clauses include **5 and 8** — the false-positive wording was accepted, not rewritten.
- Expected changed fields: `payment_schedule`, `schedules`, `retrieved_evidence_ids`,
  `change_control`, `data_protection`, `termination`, `compliance_notes`, `executive_summary`,
  `assumptions_and_dependencies`.
- No full SOW regeneration; no Legal call is required for the deterministic assembly.
- Candidate document SHA-256: `f8e1bae4a21483f28a37bc4c334009ade60acf374ca37d4e6b4d230a677e35f7`.
- Artifact: `docs/fin-509/phase5.13a-revision-3-candidate.json`
  (artifact SHA-256 `6ed02ae1d0357ae7cbf5e56f65374d7592610dcc3d1f5591c7992e307cbb4940`).

`revision_3_acceptance_expectations()` returns the exact expected change sets. The existing
`candidate_acceptance(...)` rule now accepts an explicit `expected_changed_fields` set; any other
field change remains a material regression, so the rule is not weakened. The later live script can
load the candidate artifact or rebuild it from the saved parent.

## 6. Phase 5.13C readiness and remaining gaps

Ready for the separate live continuation:

- a deterministically assembled Revision 3 candidate with 0 deterministic findings, semantic
  37/37, grounding 1.0, PDF consistency PASS and valid approved inputs;
- `rules_version = 5.13B-1`, commercial record `5.13A-2`, semantic version
  `scenario-b-semantic-support-5.13B-1`;
- read-only parent loading and expected-change sets for Candidate Acceptance;
- Phase 5.13C budget context remains **USD 3.957634** of the Phase 5.12 cap and about
  **USD 9.198237** overall remaining (not spent by this task).

Not yet done / gaps:

1. Revision 3 has **not** received the fresh full Critic audit. Phase 5.13C still needs one
   fresh full audit (max 1) with `gpt-6.1-terra`; no Legal call is needed unless the audit reveals
   a genuinely new substantive defect.
2. The five historical Critic findings are not recomputed; the fresh audit must establish the new
   verdict.
3. Real qualified legal review, a real human Workspace approval, publication, provisioning and
   any Jira/Notion/Film/verifier/customer contact remain separate gates and were not performed.
4. No commit was created; all changes are left uncommitted.

## 7. Validation evidence

- Scenario B offline validation: **READY (offline)**, all **17/17** checks pass.
- Targeted tests: **84 passed** — Scenario B fixtures/workflow (30), Phase 5.12B audit trail/live
  inputs (21), Phase 5.13B rules (16), Phase 5.13A/B owner decisions and reconciliation (17).
- Ruff: clean on all modified/new Python and test files listed above.
- Historical Scenario B audit-trail verification: **2 records / 20 files / 0 errors**.
- No Scenario A file, `data/runs.db`, `data/clarifications.db`, historical Revision 1–2 audit/status
  file, `phase5.12a-*` or `phase5.11*` file was modified.
