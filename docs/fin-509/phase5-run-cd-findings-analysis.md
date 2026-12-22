# Phase 5 — Run C remaining findings and Run D new blocking findings: detailed analysis

> **Superseded classification (Phase 5.1):** removed/new counts in this file used exact key differences. See [phase5.1-run-cd-recount.md](phase5.1-run-cd-recount.md) for the recount with the unified tracking mechanism; the per-finding detail and §13.1/§19.1 findings here remain valid.

Built only from saved artifacts (`data/runs.db`, run logs, `docs/fin-509/phase4-*.json`); **no new paid model call**. Run C `run-3e7295529549`: 4 audits, final stored rev 2 accepted (6 findings, 1 blocking), cost $2.657447. Run D `run-7c978b08584d`: 4 audits, final stored rev 2 rejected for a new blocking finding (9 findings, 2 blocking in candidate), cost $4.110008. Unchanged audit rules; dry-run; external writes 0.

**History note:** both runs started before #393, so intermediate rejected candidates share number 2 and were overwritten in `revisions`; every in-cycle decision is in the run log (C: rejected with 2 new blockers, rejected with 1, accepted; D: rejected 1, rejected 2, rejected 1). The tables below compare the initial audit (rev 1) with the final stored candidate (rev 2).


## Run C

- stored revisions: rev 1 (audited), rev 2 (accepted)
- initial findings: 8; final audited candidate findings: 6; removed by exact key: 8

| # | Severity / category | Clause(s) | Critic finding | Present initially? | Repair/attempt | Re-audit result | Cause and required follow-up |
|---|---|---|---|---|---|---|---|
| 1 | medium/ambiguity | 1.1 | The Supplier is identified only as the 'SOWSprint Delivery Team'. The draft does not identify the legal person behind that team, leaving uncertainty over who owes the contractual obligations and is liable for breach. | no (new) | introduced by the candidate during repair | audit passed=False; finding still reported | **clarification required** (customer/product decision: missing commercial or organisational data or contradictory customer requirements); must not be invented |
| 2 | medium/ambiguity | 18.1 | The variance formula is undefined when ERP cost is zero. If ERP cost is negative, division by that negative value produces a negative variance that can pass the 1% test even for a large discrepancy. | no (new) | introduced by the candidate during repair | audit passed=False; finding still reported | auto-fixable document/blueprint/evidence defect; not resolved within the 3 repair cycles and unchanged audit |
| 3 | medium/scope_drift | 5.3 and 7.2 | The blueprint requires dashboard filter changes to re-render within two seconds in the UAT environment, but the milestone criteria omit that requirement. Because rejection is restricted to criteria in clauses 5 and 7.5, Nordwind cannot rely on this blueprint requirement to reject M3 or M4. | no (new) | introduced by the candidate during repair | audit passed=False; finding still reported | auto-fixable document/blueprint/evidence defect; not resolved within the 3 repair cycles and unchanged audit |
| 4 | high/commercial_risk | 5.4 and 19.1 | Schedule A is not supplied, although it must define the support duration, severity definitions, response and fix times, credits and maintenance windows. Without those terms, the UAT exit test and material post-delivery obligations cannot be determined. | no (new) | introduced by the candidate during repair | audit passed=False; finding still reported | **clarification required** (customer/product decision: missing commercial or organisational data or contradictory customer requirements); must not be invented |
| 5 | medium/scope_drift | 5.6 | The draft deems the OPS-2 calendar-month reporting criterion satisfied by fixture data or whatever probe data is available, including potentially less than a month's data. That permits acceptance without demonstrating the blueprint's full calendar-month calculation or its repeatability. | no (new) | introduced by the candidate during repair | audit passed=False; finding still reported | auto-fixable document/blueprint/evidence defect; not resolved within the 3 repair cycles and unchanged audit |
| 6 | medium/scope_drift | executive_summary and 13.1 | The summary says only aggregated operational data is processed, while clause 13.1 expressly permits source-level operational records in the pipeline, as required by the blueprint. A party could invoke the summary to dispute necessary extraction and processing. | no (new) | introduced by the candidate during repair | audit passed=False; finding still reported | auto-fixable document/blueprint/evidence defect; not resolved within the 3 repair cycles and unchanged audit |

Removed between the initial audit and the final candidate (8):

- medium/ambiguity at 1.1 and signature parties: 'SOWSprint Delivery Team' identifies a team but does not clearly identify the legal person undertaking the Supplier obligations. The parties could dispute who is bound or liable.
- medium/compliance_gap at 11.5: The processor undertakes to provide compliance information but does not undertake to allow and contribute to controller audits and inspections. Nordwind could be unable to exercise the audit rights re
- medium/unsupported_claim at 11.7, 15.4 and 16.2: The draft presents contractual conditions as universal legal rules: an unsigned DPIA or missing SCCs does not necessarily make every processing activity or transfer unlawful, and use of anonymous aggr
- high/scope_drift at 13.1 and 5.2: The promise to process aggregated operational data only conflicts with the required extraction and storage of allow-listed source records in raw tables. A party could argue that the contracted pipelin
- medium/scope_drift at 5.3 and 7.2: The blueprint's two-second dashboard filter re-render requirement is not an express milestone criterion. Although the blueprint is incorporated, clause 7.2 permits rejection only for failures of claus
- high/commercial_risk at 5.3(e), 13.3 and 18.4: The CSV must match the unsuppressed reconciliation report to the cent, while small cells and derivable totals must be suppressed. Where cost cells are suppressed, the matching requirement can be impos
- high/commercial_risk at 5.4, 19.1 and Schedule A: Schedule A is not supplied. Without its severity definitions, M4's zero-Severity-1/2-defect criterion cannot be applied; support duration, fix times and credits are also unresolved.
- medium/ambiguity at 5.5 and 7.5 AC-1: The stated latest AC-1 start does not ensure the promised week of reset buffer. With the stated 22 December 2026 effective date, the first Monday of week 10 is 1 March 2027; accounting for the Berlin 

## Run D

- stored revisions: rev 1 (audited), rev 2 (rejected)
- initial findings: 8; final audited candidate findings: 9; removed by exact key: 8

| # | Severity / category | Clause(s) | Critic finding | Present initially? | Repair/attempt | Re-audit result | Cause and required follow-up |
|---|---|---|---|---|---|---|---|
| 1 | medium/compliance_gap | 14.1–14.2 | The SOW says all real-data processing is technically blocked before the signed DPIA, but the specified control checks only extraction DAGs. Other processing, such as production account or access-log processing, is not shown to be technically gated. | no (new) | introduced by the candidate during repair | audit passed=False; finding still reported | auto-fixable document/blueprint/evidence defect; not resolved within the 3 repair cycles and unchanged audit |
| 2 | high/commercial_risk | 2.3(a), 6.4(f), 7.1(h), 9.5–9.6, 10.2, payment_schedule and acceptance_process | The operative clauses make AC-1 a condition of M4 acceptance and payment, while the payment schedule, acceptance process, executive summary and compliance notes say it does not gate payment. Clauses 9.5 and 9.6 also conflict over whether silence can produce deemed acceptance before all M4 criteria are met or expressly waived. | no (new) | introduced by the candidate during repair | audit passed=False; finding still reported | **clarification required** (customer/product decision: missing commercial or organisational data or contradictory customer requirements); must not be invented |
| 3 | medium/unsupported_claim | 21.5 | The AI Act classification and worker-monitoring high-risk example are cited only to evidence on controller and processor roles. Relevant AI Act evidence was available, but the cited passage does not substantiate those assertions. | no (new) | introduced by the candidate during repair | audit passed=False; finding still reported | auto-fixable document/blueprint/evidence defect; not resolved within the 3 repair cycles and unchanged audit |
| 4 | medium/ambiguity | 23.2 and intellectual_property summary | The summary says all foreground IP vests by present assignment, while Clause 23.2 grants an exclusive copyright licence and assigns other assignable rights. A counterparty could rely on the summary to claim a different rights transfer. | no (new) | introduced by the candidate during repair | audit passed=False; finding still reported | auto-fixable document/blueprint/evidence defect; not resolved within the 3 repair cycles and unchanged audit |
| 5 | medium/commercial_risk | 25.4–25.5 | Defect response and fix times are left to a future change order. If the parties do not agree, the warranty refers to times that do not exist, leaving the client without the stated measurable remedy. | no (new) | introduced by the candidate during repair | audit passed=False; finding still reported | **clarification required** (customer/product decision: missing commercial or organisational data or contradictory customer requirements); must not be invented |
| 6 | medium/scope_drift | 6 and 28.4 | The draft incorporates blueprint story criteria but does not attach or identify a version of the blueprint. It also calculates termination fees using individual story points without listing those points in the SOW. A party could dispute which criteria and point values govern acceptance or the termination payment. | no (new) | introduced by the candidate during repair | audit passed=False; finding still reported | auto-fixable document/blueprint/evidence defect; not resolved within the 3 repair cycles and unchanged audit |
| 7 | medium/ambiguity | 6.1, 6.2, 13.3 and 6.4(d) | Extraction is limited to fields in a signed data dictionary, but M1 requires only a draft and M4 is the stated final-signature point. The client could withhold signature until M4, preventing the real-data extraction needed for M2 and subsequent milestones. | no (new) | introduced by the candidate during repair | audit passed=False; finding still reported | **clarification required** (customer/product decision: missing commercial or organisational data or contradictory customer requirements); must not be invented |
| 8 | medium/scope_drift | 7.1(e)–(f) | The blueprint requires the ten-day proof count to restart after the root cause of a missed run is documented. The draft exempts client-attributable misses from a root-cause document, weakening that acceptance requirement. | no (new) | introduced by the candidate during repair | audit passed=False; finding still reported | auto-fixable document/blueprint/evidence defect; not resolved within the 3 repair cycles and unchanged audit |
| 9 | high/commercial_risk | 7.2 and 24 | The support period has a start but no agreed end, and service credits will not accrue unless a later change order is signed. The parties could dispute both the duration of the vendor's availability obligation and whether a missed target has the promised credit remedy. Clause 24.1 also covers each calendar month during support, while Clause 7.2 starts measurement with the first full month. | no (new) | introduced by the candidate during repair | audit passed=False; finding still reported | **clarification required** (customer/product decision: missing commercial or organisational data or contradictory customer requirements); must not be invented |

Removed between the initial audit and the final candidate (8):

- high/commercial_risk at 23.1–23.4: The client receives no express licence to vendor Background IP needed to operate the deliverables, and the blanket vesting and assignment language may not secure the intended rights in copyright-prote
- high/scope_drift at 6.4, 7.1: The draft expressly removes the ten-day refresh proof from M4 acceptance, although the blueprint makes it an M4 deliverable. Clause 6 also incorporates OPS-1 by reference, creating conflicting accepta
- medium/ambiguity at 7.1(d), 9.2–9.5: The refresh evidence pack is sent through the milestone rejection and deemed-acceptance procedure, but that procedure permits rejection only for Clause 6 milestone criteria, while Clause 6.4 removes t
- medium/commercial_risk at 7.1(i)–(j): The vendor must operate and correct the pipeline without additional fee until proof is achieved, with no outside end date. A continuing client-controlled source outage can prevent achievement while al
- high/commercial_risk at 7.2, 24.1–24.5, 25.4: The support period has no end date, and service credits and defect response and fix times are left to future change orders. The parties could dispute both the duration of the 99.5% commitment and whet
- medium/ambiguity at Executive summary, 5, 13.2–13.3: The draft treats source-system processing as aggregated operational data only, but the pipeline loads individual WMS activity, shipment and ERP posting records into staging. Excluding named employee a
- medium/ambiguity at effective_date, 1.1: The structured effective date is 2026-12-22, while Clause 1.1 defines it as the date of last signature. If signature occurs later, the two dates produce different milestone and dependency deadlines.
- high/scope_drift at milestones: The approved blueprint defines 4 milestone(s) (M1, M2, M3, M4), but the document references M5, which do not exist in the blueprint.

## Mandatory requirements §13.1 and §19.1

The Phase 5 decision and the attached regression tests single out two mandatory requirements: **§13.1** — supplier processing must not exceed aggregated/operational datasets (aggregated reporting only); **§19.1** — urgent incident response deadline (Severity 1/2 response and fix times, linked to acceptance/Schedule A).

### Run C final accepted candidate

- Clause **13.1** is **not present as a numbered clause** in the saved document.
- Clause **19.1** is **not present as a numbered clause** in the saved document.
- Topic coverage: aggregated/source-record language in clauses ['2', '13', '16', '23']; severe-incident response/fix language in clauses ['5', '19', '23'].
- Critic findings on these topics: high at 5.4 and 19.1: Schedule A is not supplied, although it must define the support duration, severity definitions, response and fix times, credits an; medium at executive_summary and 13.1: The summary says only aggregated operational data is processed, while clause 13.1 expressly permits source-level operational recor
### Run D final audited candidate (rejected)

- Clause **13.1** is **not present as a numbered clause** in the saved document.
- Clause **19.1** is **not present as a numbered clause** in the saved document.
- Topic coverage: aggregated/source-record language in clauses ['2', '5', '6', '15', '24', '27']; severe-incident response/fix language in clauses ['1', '5', '6', '25', '27'].
- Critic findings on these topics: none

**Conclusion on §13.1/§19.1:** the requirements are *represented* in both final documents through aggregated-data and severity/response wording, and both runs' critics raised findings on them (§13.1: summary/13.1 scope drift vs raw source records — medium in C, medium in D; §19.1: missing Schedule A severity definitions, response/fix times and support duration — **high/commercial_risk**, blocking in both runs). Neither run resolves them; the §19.1 gap is a missing commercial term and therefore triggers **clarification**, not invention. The critic's locations cite clause numbers (`13.1`, `19.1`) that do not exist as numbered clauses in the saved documents — a separate location/numeration mismatch that should be fixed in the critic prompt or clause numbering before the next live run.


## Clarification triggers

- **Run C:** Schedule A severity definitions, response/fix times, credits, support duration; supplier legal person/requisites; payment/suppression reconciliation conflict (commercial). These need customer input → clarification questions.
- **Run D:** support period end date and service credits/change orders; payment schedule vs AC-1 acceptance sequencing; customer acceptance process; data dictionary signature timing. These need customer input → clarification questions.
- Auto-fixable remaining items (scope/ambiguity/grounding) are candidates for the controlled replay/next engineering cycle; thresholds, critic rules and evidence checks stay unchanged.
