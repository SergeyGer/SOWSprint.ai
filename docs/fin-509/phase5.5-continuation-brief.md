# Phase 5.5B — continuation instruction (draft, derived from saved Revision 1 data)

Restore `run-0627ffc6a2ac` Revision 1 unchanged; produce the next revision with the customer's four verbatim answers applied to the named clauses and the remaining audit findings fixed. Do NOT change price, payment schedule, total contract value or locked terms. Do not invent any answer.

## Customer answer 1 — 6 (missing_commercial_or_organisational_data, question clar-323b50ff0748e6ea, source revision 1)

Acceptance shall be assessed separately for each milestone against its agreed acceptance criteria and required deliverables.

All mandatory deliverables must have been supplied and all material acceptance criteria satisfied before the milestone can be accepted.

Testing, pilot deployment, partial operational use or business use of an individual deliverable shall not, by itself, constitute acceptance of the entire milestone or trigger the corresponding milestone payment.

Acceptance shall normally be documented by written confirmation from an authorised Customer representative. Minor defects that do not materially impair the agreed functionality may be recorded for subsequent correction without preventing acceptance.

Any deemed acceptance mechanism must comply with applicable mandatory law and require completion of the milestone and an appropriate opportunity for Customer review.

The existing milestone payment amounts and overall contract value remain unchanged.

## Customer answer 2 — 2, 13, 14; Schedule 2 (customer_contradiction, question clar-9bbfd39d702b5748, source revision 1)

Both requirements shall be retained with clearly separated processing purposes and access controls.

Standard analytics dashboards, operational reports, business-facing API responses and ordinary exports must contain aggregate information only and must prevent identification or reasonable re-identification of individual employees.

Data subject access requests shall be handled through a separate, restricted GDPR compliance workflow under the Customer's documented instructions.

This workflow may provide the requesting individual with their own personal data actually processed by the system, subject to appropriate identity verification, role-based access control, secure delivery, audit logging and protection of third-party rights.

The system shall not collect additional employee identifiers solely to enable re-identification of anonymous analytics data.

The GDPR compliance workflow must not create an employee monitoring or individual performance reporting capability. All affected clauses and schedules shall be aligned with this distinction.

## Customer answer 3 — 20 (missing_commercial_or_organisational_data, question clar-cfe3a5c23ef78b56, source revision 1)

For all bespoke deliverables created specifically for this project, including source code, documentation, configurations and technical designs, the Customer shall receive exclusive, worldwide rights of use for the full duration of the applicable intellectual property rights, with no additional licence fees beyond the agreed contract price.

These rights shall include operation, reproduction, modification, adaptation, further development, distribution, maintenance, transfer and sublicensing to the extent legally permissible.

The Supplier shall obtain all necessary permissions from its employees, authors and subcontractors to grant these rights.

Pre-existing Supplier intellectual property shall remain with the Supplier. Where incorporated into the deliverables, the Customer shall receive a non-exclusive, worldwide, royalty-free licence for the full period necessary to operate, maintain and further develop the solution.

Third-party and open-source components shall be disclosed and remain subject to their applicable licence terms. Mandatory statutory rights of authors shall remain unaffected.

## Customer answer 4 — 19 (missing_commercial_or_organisational_data, question clar-afed73dfe80e95a5, source revision 1)

Confidential Information means all non-public information disclosed by either party in connection with the project that is identified as confidential or that a reasonable recipient would understand to be confidential given its nature or the circumstances of disclosure, regardless of whether it is marked as confidential.

This includes commercial terms, pricing, business processes, operational data, technical architecture, source code, security information, credentials, customer information, personal data and project documentation.

Each party shall use Confidential Information solely for the purposes of performing this agreement and restrict disclosure to authorised personnel and subcontractors with a genuine need to know and equivalent confidentiality obligations.

Standard exclusions shall apply to information lawfully in the public domain, previously lawfully known, independently developed or lawfully obtained from a third party without confidentiality restrictions.

Legally required disclosures shall be permitted subject to prior notification where legally permissible and disclosure of only the necessary information.

Confidentiality obligations shall survive termination for five years. Trade secrets shall remain protected for as long as they qualify as trade secrets. Applicable data protection obligations shall remain unaffected.

## Remaining audit findings from Revision 1 to fix (4; the other 4 findings map to the customer answers above)

- [medium] 3: Clause 3.2 requires every story to pass, but Clause 3.3 says the M3 and M5 Acceptance Criteria require only two measurement capabilities. A party could argue that the remaining dashboard, security, UAT and rollout criteria are not conditions of acceptance.
- [medium] 10; Schedule 3: The interim processor terms do not require Article 28 data protection obligations to be imposed on sub-processors by contract. They also restrict audits to annual or post-breach audits, although the supplied processor evidence provides an audit right without those limits. The sub-processor list is deferred to the later DPA even though processing is planned beforehand.
- [medium] 15: The high-risk production gate requires closure only of gaps assigned to the Customer. Predictions could be enabled with Vendor-assigned gaps unresolved. The draft also lacks an express production gate while the classification remains undetermined.
- [medium] 14, 15; REL-5: The draft records approval or sign-off decisions rather than the approvals required by GDPR-1 and, for a high-risk assessment, AI-1. It also replaces REL-5's unconfirmed liability-cap placeholder with binding amounts without expressly making their agreement a pre-signature condition.

## Findings covered by the customer answers (for alignment; use the answers above as the authority)

- [high] 6: Business use of any one deliverable constitutes acceptance of the entire milestone, even if other deliverables fail or have not been supplied. The Vendor could claim milestone payment based on use of a minor component.
- [medium] 2, 13, 14; Schedule 2: The blanket prohibition on identifying an employee in any API response or export conflicts with the required individual data-subject access export. A party could refuse the export as prohibited or treat its delivery as a breach.
- [high] 20: The German-law foreground IP clause relies on outright assignment of all IP rights and provides no express licence for foreground works if copyright itself cannot be assigned. The Customer's rights to use and modify the delivered software could therefore be disputed.
- [medium] 19: The confidentiality clause uses 'Confidential Information' without defining it. A recipient could dispute whether unmarked commercial, technical or operational information is protected.
