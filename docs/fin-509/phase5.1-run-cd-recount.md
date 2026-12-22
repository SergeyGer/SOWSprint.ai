# Phase 5.1 — Run C / Run D findings re-counted with unified tracking

Supersedes the key-difference tables of the Phase 5 analysis for removed/new classification. Built only from saved `data/runs.db` revisions; no model call and no change to historical audit reports. The stored comparison is initial audit (rev 1) vs final stored candidate (rev 2): Run C/D ran before #393, so intermediate rejected candidates reused number 2 and were overwritten; their decisions stay in the logs and are not re-audited here.

Rules: `Resolved` only when a previous finding has no match in the current audit; a reworded/renumbered/moved finding is `Persisting`/`Partially resolved`/`Uncertain`; a finding needing customer data or a decision is `Requires clarification`; `New`/`Reintroduced` only without a plausible match to the previous revision.


## Run C (`run-3e7295529549`)

- initial findings: 8; final audited candidate findings: 6
- final-audit findings by tracking status: {'Persisting': 2, 'Uncertain': 2, 'New': 2}
- initial findings no longer reported: {'Resolved': 4}

### Final audited candidate findings

| # | Tracking status | Severity / category | Clause(s) | Critic finding | Reason |
|---|---|---|---|---|---|
| 1 | Persisting | medium/ambiguity | 1.1 | The Supplier is identified only as the 'SOWSprint Delivery Team'. The draft does not identify the legal person behind that team, leaving uncertainty over who owes the contractual obligations and is liable for breach. | wording, clause number or section changed but the defect is still the same issue |
| 2 | Uncertain | high/commercial_risk | 5.4 and 19.1 | Schedule A is not supplied, although it must define the support duration, severity definitions, response and fix times, credits and maintenance windows. Without those terms, the UAT exit test and material post-delivery obligations cannot be determined. | possible re-description of an earlier defect; needs human review |
| 3 | Uncertain | medium/scope_drift | executive_summary and 13.1 | The summary says only aggregated operational data is processed, while clause 13.1 expressly permits source-level operational records in the pipeline, as required by the blueprint. A party could invoke the summary to dispute necessary extraction and processing. | possible re-description of an earlier defect; needs human review |
| 4 | New | medium/ambiguity | 18.1 | The variance formula is undefined when ERP cost is zero. If ERP cost is negative, division by that negative value produces a negative variance that can pass the 1% test even for a large discrepancy. | no matching defect in the previous revision |
| 5 | New | medium/scope_drift | 5.6 | The draft deems the OPS-2 calendar-month reporting criterion satisfied by fixture data or whatever probe data is available, including potentially less than a month's data. That permits acceptance without demonstrating the blueprint's full calendar-month calculation or its repeatability. | no matching defect in the previous revision |
| 6 | Persisting | medium/scope_drift | 5.3 and 7.2 | The blueprint requires dashboard filter changes to re-render within two seconds in the UAT environment, but the milestone criteria omit that requirement. Because rejection is restricted to criteria in clauses 5 and 7.5, Nordwind cannot rely on this blueprint requirement to reject M3 or M4. | wording, clause number or section changed but the defect is still the same issue |

### Initial findings no longer reported in the final audit

| # | Tracking status | Severity / category | Clause(s) | Initial finding | Reason |
|---|---|---|---|---|---|
| 1 | Resolved | medium/compliance_gap | 11.5 | The processor undertakes to provide compliance information but does not undertake to allow and contribute to controller audits and inspections. Nordwind could be unable to exercise the audit rights required in an Article 28 processor agreement. | absent from the current revision and no plausible re-description |
| 2 | Resolved | high/commercial_risk | 5.3(e), 13.3 and 18.4 | The CSV must match the unsuppressed reconciliation report to the cent, while small cells and derivable totals must be suppressed. Where cost cells are suppressed, the matching requirement can be impossible to satisfy without exposing protected values. | absent from the current revision and no plausible re-description |
| 3 | Resolved | medium/unsupported_claim | 11.7, 15.4 and 16.2 | The draft presents contractual conditions as universal legal rules: an unsigned DPIA or missing SCCs does not necessarily make every processing activity or transfer unlawful, and use of anonymous aggregated data does not itself make the Supplier a GDPR controller. | absent from the current revision and no plausible re-description |
| 4 | Resolved | medium/ambiguity | 5.5 and 7.5 AC-1 | The stated latest AC-1 start does not ensure the promised week of reset buffer. With the stated 22 December 2026 effective date, the first Monday of week 10 is 1 March 2027; accounting for the Berlin public holiday on 8 March, the tenth Business Day is 15 March, the final day of week 12. | absent from the current revision and no plausible re-description |

**Schedule A (the double-count case):**
- final finding at `5.4 and 19.1` → **Uncertain** (matched: `5.4, 19.1 and Schedule A :: Schedule A is not supplied. Without its severity def`): possible re-description of an earlier defect; needs human review


## Run D (`run-7c978b08584d`)

- initial findings: 8; final audited candidate findings: 9
- final-audit findings by tracking status: {'Requires clarification': 2, 'Uncertain': 2, 'New': 5}
- initial findings no longer reported: {'Uncertain': 1, 'Resolved': 6}

### Final audited candidate findings

| # | Tracking status | Severity / category | Clause(s) | Critic finding | Reason |
|---|---|---|---|---|---|
| 1 | Requires clarification | high/commercial_risk | 2.3(a), 6.4(f), 7.1(h), 9.5–9.6, 10.2, payment_schedule and acceptance_process | The operative clauses make AC-1 a condition of M4 acceptance and payment, while the payment schedule, acceptance process, executive summary and compliance notes say it does not gate payment. Clauses 9.5 and 9.6 also conflict over whether silence can produce deemed acceptance before all M4 criteria are met or expressly waived. | the defect needs customer data or a decision; a human must clarify |
| 2 | Uncertain | high/commercial_risk | 7.2 and 24 | The support period has a start but no agreed end, and service credits will not accrue unless a later change order is signed. The parties could dispute both the duration of the vendor's availability obligation and whether a missed target has the promised credit remedy. Clause 24.1 also covers each calendar month during support, while Clause 7.2 starts measurement with the first full month. | possible re-description of an earlier defect; needs human review |
| 3 | New | medium/ambiguity | 6.1, 6.2, 13.3 and 6.4(d) | Extraction is limited to fields in a signed data dictionary, but M1 requires only a draft and M4 is the stated final-signature point. The client could withhold signature until M4, preventing the real-data extraction needed for M2 and subsequent milestones. | no matching defect in the previous revision |
| 4 | Requires clarification | medium/scope_drift | 6 and 28.4 | The draft incorporates blueprint story criteria but does not attach or identify a version of the blueprint. It also calculates termination fees using individual story points without listing those points in the SOW. A party could dispute which criteria and point values govern acceptance or the termination payment. | the defect needs customer data or a decision; a human must clarify |
| 5 | New | medium/compliance_gap | 14.1–14.2 | The SOW says all real-data processing is technically blocked before the signed DPIA, but the specified control checks only extraction DAGs. Other processing, such as production account or access-log processing, is not shown to be technically gated. | no matching defect in the previous revision |
| 6 | Uncertain | medium/commercial_risk | 25.4–25.5 | Defect response and fix times are left to a future change order. If the parties do not agree, the warranty refers to times that do not exist, leaving the client without the stated measurable remedy. | possible re-description of an earlier defect; needs human review |
| 7 | New | medium/ambiguity | 23.2 and intellectual_property summary | The summary says all foreground IP vests by present assignment, while Clause 23.2 grants an exclusive copyright licence and assigns other assignable rights. A counterparty could rely on the summary to claim a different rights transfer. | no matching defect in the previous revision |
| 8 | New | medium/scope_drift | 7.1(e)–(f) | The blueprint requires the ten-day proof count to restart after the root cause of a missed run is documented. The draft exempts client-attributable misses from a root-cause document, weakening that acceptance requirement. | no matching defect in the previous revision |
| 9 | New | medium/unsupported_claim | 21.5 | The AI Act classification and worker-monitoring high-risk example are cited only to evidence on controller and processor roles. Relevant AI Act evidence was available, but the cited passage does not substantiate those assertions. | no matching defect in the previous revision |

### Initial findings no longer reported in the final audit

| # | Tracking status | Severity / category | Clause(s) | Initial finding | Reason |
|---|---|---|---|---|---|
| 1 | Uncertain | high/scope_drift | 6.4, 7.1 | The draft expressly removes the ten-day refresh proof from M4 acceptance, although the blueprint makes it an M4 deliverable. Clause 6 also incorporates OPS-1 by reference, creating conflicting acceptance obligations. Excluding client-attributable missed days also permits a proof spanning non-consecutive business days. | not found verbatim, but a current finding may re-describe it |
| 2 | Resolved | medium/ambiguity | Executive summary, 5, 13.2–13.3 | The draft treats source-system processing as aggregated operational data only, but the pipeline loads individual WMS activity, shipment and ERP posting records into staging. Excluding named employee and customer identifiers does not establish that those records cannot identify people, leaving the processing description and safeguards potentially incomplete. | absent from the current revision and no plausible re-description |
| 3 | Resolved | high/commercial_risk | 23.1–23.4 | The client receives no express licence to vendor Background IP needed to operate the deliverables, and the blanket vesting and assignment language may not secure the intended rights in copyright-protected work under German law. The client could pay for the platform without obtaining usable rights to all necessary components. | absent from the current revision and no plausible re-description |
| 4 | Resolved | medium/commercial_risk | 7.1(i)–(j) | The vendor must operate and correct the pipeline without additional fee until proof is achieved, with no outside end date. A continuing client-controlled source outage can prevent achievement while also excluding the long-stop breach mechanism, leaving the duration of the unpaid obligation open. | absent from the current revision and no plausible re-description |
| 5 | Resolved | medium/ambiguity | 7.1(d), 9.2–9.5 | The refresh evidence pack is sent through the milestone rejection and deemed-acceptance procedure, but that procedure permits rejection only for Clause 6 milestone criteria, while Clause 6.4 removes the proof from M4 acceptance. The parties can dispute how to reject or deem acceptance of the proof itself. | absent from the current revision and no plausible re-description |
| 6 | Resolved | medium/ambiguity | effective_date, 1.1 | The structured effective date is 2026-12-22, while Clause 1.1 defines it as the date of last signature. If signature occurs later, the two dates produce different milestone and dependency deadlines. | absent from the current revision and no plausible re-description |
| 7 | Resolved | high/scope_drift | milestones | The approved blueprint defines 4 milestone(s) (M1, M2, M3, M4), but the document references M5, which do not exist in the blueprint. | absent from the current revision and no plausible re-description |

**Schedule A (the double-count case):**


## What changed against the Phase 5 key-difference tables

- The earlier tables counted a finding as removed when its exact `location :: description` key disappeared and as new when another key appeared. That made the missing Schedule A simultaneously 'removed' (initial wording `5.4, 19.1 and Schedule A`) and 'new' (final wording `5.4 and 19.1`) in Run C. Under tracking it is the same defect and is **Uncertain** (a plausible re-description of the initial finding), so it is neither resolved nor new and stays open for a human.
- Counts in this report are authoritative for Run C/D until new live runs are produced with the Phase 5 tracking and unique numbering.
- §13.1/§19.1 remain unresolved as described in the Phase 5 analysis: aggregated-data and incident-response requirements are present, both critics keep raising findings, and the Schedule A/severity/response-time gap is a commercial clarification item, not something the system may invent.
