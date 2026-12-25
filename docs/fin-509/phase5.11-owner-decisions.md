# Phase 5.11A — owner decisions for the synthetic SOW scenario

**Synthetic demonstration policy — not real legal advice.** These are new versioned records that refine the Phase 5.9 owner decisions and the stated customer answers. They do not determine any real contract, do not confirm legal applicability and do not replace qualified legal advice. No Customer approval or legal sign-off is simulated. All previous decisions remain valid.

Run `run-0627ffc6a2ac` · record version `5.11-1` · working **Revision 1** · Revision 6 candidate prepared offline · **$0 additional spend in this file.**

| ID | Topic | Refines | Status |
|---|---|---|---|
| OD-7 | LG-3 liability caps — commercial parameter confirmation | OD-4 | commercially_confirmed_for_synthetic_demo_legal_review_pending |
| OD-8 | Clause 6 acceptance and Definition of Done | clar-323b50ff0748e6ea, clar-ad69c1e5bea8c09c | implemented |
| OD-9 | Technical Blueprint attachment and versioning | clar-80d62c766a0c9674, clar-2f49050f177f1b51 | implemented |
| OD-10 | LG-4 works council gate | clar-323b50ff0748e6ea, OD-6 | implemented_legal_gate_open |
| OD-11 | Clause 10.2(b) unlawful-instruction notification | clar-9bbfd39d702b5748 | implemented |
| OD-12 | Effective Date | — | implemented |
| OD-13 | Financial reporting controls | clar-80d62c766a0c9674 | implemented |
| OD-14 | Warranty and governing law | OD-4 | confirmed_for_synthetic_demo_legal_review_pending |
| OD-15 | LG-1, LG-2 and GDPR deliverables — prior rules stand | clar-9bbfd39d702b5748, OD-1, OD-2, OD-3, OD-6 | unchanged_gates_open |

## Decision details

### OD-7 — LG-3 liability caps — commercial parameter confirmation

Confirm for the synthetic demonstration the commercial parameters General aggregate EUR 120,000, Data protection & international transfers EUR 240,000, and Confidentiality & IP EUR 240,000. Keep the existing responsibility allocation, combined-incident rules, no double recovery and exclusions/limitations carve-outs. Record commercial_confirmation_status = confirmed by synthetic owner, legal_review_status = pending and signature_eligibility = blocked until mandatory conditions met. This closes commercial-parameter uncertainty for the demo but does not confirm legal applicability or replace qualified legal review.

- **Implementation:** Clause 22, Schedule 5, Clauses 19.7 and 20.6, REL-5, structured data_protection and intellectual_property summaries, compliance notes and PDF.
- **Legal gate:** LG-3 qualified legal review remains pending; signature eligibility remains blocked.
- **Commercial change:** no

### OD-8 — Clause 6 acceptance and Definition of Done

Acceptance requires all mandatory milestone deliverables supplied, all Acceptance Criteria of the relevant stories met and all applicable Definition of Done requirements met. Minor observations may be recorded for later correction only when all mandatory criteria are met. Any exception to an agreed criterion requires a prior written change by authorised representatives and cannot override mandatory legal or regulatory requirements. Deemed acceptance only after all mandatory criteria and the previously agreed notice procedure; deemed acceptance does not replace mandatory regulatory approvals. Customer use of an individual deliverable is not acceptance of the whole milestone. Keep the 10-Business-Day review, 5-Business-Day reminder and pro-rata methodology; post-go-live success targets remain separate.

- **Implementation:** Clause 3.2, Clauses 6.2–6.4 and 6.8, structured acceptance_process, payment triggers M1–M5, Schedule 1 and related representations.
- **Legal gate:** None added; mandatory legal and regulatory approvals remain unaffected.
- **Commercial change:** no

### OD-9 — Technical Blueprint attachment and versioning

Approve the Phase 5.10 Technical Blueprint as the baseline specification. Assign stable identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.1 and SHA-256, and attach the full Blueprint as Schedule 6 with all milestones, epics, stories, story points, dependencies, Acceptance Criteria, NFRs and Definition of Done. Synchronise references in Clauses 1, 2, 3, 6 and 23 and bind the pro-rata calculation to the Blueprint version. Any Blueprint change creates a new revision and invalidates the relevant prior approval.

- **Implementation:** Schedule 6 — Technical Blueprint; document blueprint_id/version/SHA-256 fields; Clauses 1.4, 2.3, 2.5, 3.1, 3.2, 6.1, 8, 23.3; structured change_control, termination and compliance notes; all supported exports.
- **Legal gate:** Blueprint is a technical baseline, not a legal opinion. The owner-decision synchronisation of REL-4 and REL-5 is recorded; no legal approval is simulated.
- **Commercial change:** no

### OD-10 — LG-4 works council gate

Amend Clause 13.5: where co-determination law applies, production usage analytics is allowed only after a documented Works Council agreement or an applicable conciliation-committee decision; where it does not apply, a documented and legally reviewed justification is required; until the applicable confirmation, usage analytics stays disabled in production. Sync Clause 13.5, REL-4, go-live checklist, compliance notes and statuses. Never invent actual agreements or present synthetic test records as real documents.

- **Implementation:** Clause 13.5, Clause 4.4(c), Clause 5(h), Blueprint REL-4 and employment NFR, Schedule 1 post-delivery dependencies, structured data_protection, compliance notes.
- **Legal gate:** LG-4 remains open: Customer-specific agreement, conciliation-committee decision or legally reviewed non-applicability justification.
- **Commercial change:** no

### OD-11 — Clause 10.2(b) unlawful-instruction notification

Notification to the controller of a suspected unlawful instruction must be immediate; 24 hours may remain only as a maximum contractual limit, never permission to delay. Customer confirmation of an instruction is not permission for unlawful processing. Resume processing only after the unlawfulness is removed and an applicable documented instruction is received. Align Clause 10.5.

- **Implementation:** Clause 10.2(b), Clause 10.5(b)-(c), structured data_protection, compliance notes.
- **Legal gate:** LG-1 sub-processor authorisation remains open; no sub-processor is authorised.
- **Commercial change:** no

### OD-12 — Effective Date

The Effective Date is the last signature date. An unsigned contract must not automatically receive today's date. A planned project start date may be stored separately. The actual Effective Date is set only by the relevant signature event. Relative milestone periods and calendar dates are clearly distinguished. A date change must not silently alter the approved schedule. Preserve backward compatibility for historical revisions and fix model, serialization, Workspace and export.

- **Implementation:** SOWDocument effective_date nullable with no date default; effective_date_basis, planned_project_start_date and schedule_basis fields; clauses 1.1, 1.2, 3.1, 3.5; PDF, Markdown, structured exports and Workspace serialization.
- **Legal gate:** None added; the date is a factual signature event.
- **Commercial change:** no

### OD-13 — Financial reporting controls

Confirm Clause 16 technical requirements as synthetic Customer/Blueprint requirements (SAP reconciliation, unreconciled-period flags, variance reporting, export reproducibility, screen-versus-export parity and audit trail), linked to relevant stories and Acceptance Criteria. Do not attribute a normative origin without a supporting source. Accounting decisions and financial reporting responsibility remain with the Customer.

- **Implementation:** Clause 16.6; Blueprint NFR and stories INT-3, MET-3, DASH-3 and SEC-2; compliance notes.
- **Legal gate:** No normative origin asserted; HGB evidence gap remains recorded.
- **Commercial change:** no

### OD-14 — Warranty and governing law

Confirm for the demo the 90-day contractual Warranty Period, existing severity-based fix times, existing commercial warranty-support terms, German law and Berlin court jurisdiction subject to mandatory law. The 90-day contractual support period must not be presented as automatically shortening statutory rights or limitation periods. Legal review of applicability remains a separate mandatory status.

- **Implementation:** Clauses 21.5–21.6, 24.2, 24.4, governing_law summary, assumptions, warranty/governing-law compliance notes.
- **Legal gate:** Qualified legal review of warranty/statutory limitation interaction and governing-law applicability remains pending.
- **Commercial change:** no

### OD-15 — LG-1, LG-2 and GDPR deliverables — prior rules stand

Prior rules stand: no fictitious sub-processors; no production AI activation until mandatory conditions are met; do not simulate Customer DPO or Compliance Lead approval; the Article 30 processing register and retention schedule remain contractual project deliverables with an agreed review and approval procedure.

- **Implementation:** Clauses 10.3, 14.1, 14.3, 14.4 and 15.6; structured data_protection; compliance notes; gate ledger.
- **Legal gate:** LG-1 sub-processor authorisation, LG-2 AI risk classification and production approval, and Customer DPO/Compliance Lead approvals remain open.
- **Commercial change:** no

## Blueprint identity

- Identifier: `TECH-BLUEPRINT-DEMO-FIN-001`
- Version: `1.1`
- SHA-256: `7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae`
- Phase 5.10 baseline version: `1.0` (`e456fe3bc03d8830156e1df0f9c29433f69f233b5b76b93ad283a4a7b91818b2`)

## Legal gates still open

- **LG-1 — Sub-processor authorisation** (OPEN): No sub-processor is authorised. Prior written Customer approval with legal name, location, purposes, data categories and authority is required before any sub-processor handles Customer Personal Data.
- **LG-2 — AI Act risk classification and production approval** (OPEN): The risk classification, responsibility allocation, blocker closure evidence and written Compliance Lead confirmation remain outstanding; production usage remains blocked.
- **LG-3 — Liability-cap commercial confirmation and legal applicability** (OPEN_LEGAL_REVIEW): Commercial parameters are confirmed by the synthetic owner for this synthetic demonstration only. Qualified legal review of applicability remains pending and signature eligibility remains blocked until mandatory conditions are met.
- **LG-4 — Works council agreement, conciliation-committee decision or legally reviewed non-applicability justification** (OPEN): Usage analytics remains disabled in production until the Customer provides the applicable agreement, decision or documented and legally reviewed justification. No agreement or decision is invented or simulated.
- **LG-5 — Warranty and statutory limitation interaction** (OPEN_LEGAL_REVIEW): The 90-day contractual Warranty Period and severity-based fix times are confirmed commercial terms for the demo. Qualified legal review of their interaction with statutory rights and limitation periods remains pending.
- **LG-6 — Governing-law and mandatory-law applicability** (OPEN_LEGAL_REVIEW): German law and Berlin court jurisdiction are confirmed demo parameters subject to mandatory law. Qualified legal review of applicability, including mandatory-law questions, remains pending.

External writes: 0. No model or network call was made while creating this record.
