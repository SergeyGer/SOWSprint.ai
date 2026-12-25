# Phase 5.9A — owner decisions for the synthetic SOW scenario

**Synthetic demonstration policy — not real legal advice.** These decisions describe how the synthetic `run-0627ffc6a2ac` demonstration is prepared. They do not determine any real contract, do not approve any liability figure, do not approve production AI use and do not replace qualified legal advice. No customer confirmation or legal sign-off is simulated.

Run `run-0627ffc6a2ac` · working **Revision 1** · Revision 2/3/4 rejected historical candidates · Revision 5 candidate prepared offline. **$0 additional spend; no paid LLM or network call.**

## Decision ledger

| ID | Decision | Implementation in Revision 5 | Human/legal gate |
|---|---|---|---|
| OD-1 | No sub-processor is authorised for Customer personal-data processing at project start; until prior written Customer permission the sandbox uses synthetic data only; any sub-processor requires prior written Customer approval with legal name, location, processing purposes, data categories and authority defined; equivalent data-protection obligations flow down. No names or permissions are invented. | clause-10-subprocessors | Customer prior written approval of each named sub-processor, with its legal name, location, purposes, data categories and authority. No approval is simulated. |
| OD-2 | At the end of processing the Vendor returns or deletes personal data at the Customer's choice; in both cases existing copies are deleted with written confirmation, except legally required retention; the existing 30-day period is kept and Clause 23.5 is synchronised. | clause-10-return-deletion | None for this technical step. |
| OD-3 | Production use of the relevant AI functionality is prohibited until all applicable mandatory conditions are met and documentable evidence covers the risk classification, responsibility allocation, resolution of all mandatory blockers regardless of responsible party, and written Compliance Lead confirmation with a qualified legal specialist. Unknown classification or unresolved mandatory requirements keep production blocked. Synthetic demonstration is allowed without simulating real production approval. | clause-15-ai-production-gate | AI risk classification, responsibility allocation and written Compliance Lead confirmation with qualified legal specialist involvement. Production remains blocked until then; no approval is simulated. |
| OD-4 | The existing proposed cap amounts are kept unchanged. Until separate Customer confirmation they are marked 'TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW' and are never presented as agreed terms. Clauses 19.7 and 20.6, structured fields, appendices and the PDF are checked/synchronised. Legal review and written Customer confirmation remain mandatory and are not simulated. | clause-22-liability-marker | Written Customer confirmation of each cap and qualified legal review. The caps remain proposed limits in this candidate; no confirmation is simulated. |
| OD-5 | Apply clar-cc97f81c4a5bbb0d and clar-0ebadc4b9000ef47 fully, including the case where the Measurement Month close is recorded but an adoption metric is unavailable. Synchronise Clause 4 and payment trigger 5; keep EUR 6,000 and all other commercial terms. | clause-4-success-measurement | None for this technical step. |
| OD-6 | Add the verified source 44eac8566c68 only after its content supports the one-month deadline and extension; remove contradictions between the text, evidence and Compliance Notes; explicitly record missing evidence and never compensate with invented or merely formal citations. | clause-14-deadline | German works-council evidence or recorded decision under Clause 13.5 remains with the Customer; the local corpus contains no such source. AI classification remains pending story AI-1. |

## 1. Sub-processors (Clause 10 + Schedule 3)

No sub-processor is authorised for Customer personal-data processing at project start. Until the Customer gives prior written permission, sandbox processing uses synthetic data only. Any sub-processor for Customer personal-data processing requires prior written Customer approval; its legal name, location, processing purposes, data categories and authority must be defined; equivalent data-protection obligations must be imposed. **No organisation name, location, contract or permission was invented or assumed.** Clause 10.3, Schedule 3 and the `data_protection` summary are aligned.

## 2. Return and deletion (Clause 10.2(g))

At the end of processing the Vendor returns or deletes personal data at the Customer's choice. In both cases existing copies are deleted with written confirmation, except retention required by law. The existing 30-day period is kept. Clause 10.2(g), Clause 23.5 and the `termination` summary are synchronised.

## 3. AI production gate (Clause 15.6)

Production use of the relevant AI functionality is prohibited until all applicable mandatory conditions are met. Documentable evidence is required for: the applicable risk classification; the allocation of responsibility between Customer and Vendor; resolution of all mandatory blockers to production deployment regardless of responsible party; and written Compliance Lead confirmation with the involvement of a qualified legal specialist. An undetermined classification or any unresolved mandatory requirement keeps production deployment blocked. Synthetic demonstration is permitted without simulating or representing real production approval.

## 4. Liability caps (Clause 22, Schedule 5, REL-5)

The existing proposed cap amounts are unchanged: general EUR 120,000; data protection and transfers EUR 240,000; confidentiality and IP EUR 240,000. Until separate Customer confirmation they are marked `TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW`. Clauses 19.7 and 20.6, Schedule 5, the `data_protection` and `intellectual_property` summaries and the PDF are synchronised. Legal sign-off and written Customer confirmation remain mandatory and are **not** simulated. REL-5 remains open.

## 5. Clause 4

The stored decisions `clar-cc97f81c4a5bbb0d` and `clar-0ebadc4b9000ef47` are applied fully, including the case where the Measurement Month close is recorded but an adoption metric is unavailable. Clause 4 and payment trigger 5 are synchronised. EUR 6,000 and all other commercial terms are unchanged.

## 6. Clause 14 + Compliance Notes

Source `44eac8566c68` was inspected in the local corpus; its text supports the one-month response deadline and the two-month extension for complex requests with notice to the data subject. Clause 14.2(d) now states those conditions and Clause 14 cites the source. Contradictions between text, evidence and Compliance Notes were removed; evidence gaps remain recorded explicitly. The corpus contains EU AI Act passages, but no German works-council source; no citation was invented for the works-council gate.

## Human / legal decisions still open

1. Customer prior written approval of any named sub-processor, with its legal name, location, purposes, data categories and authority.
2. AI Act risk classification, responsibility allocation, closure evidence and written Compliance Lead confirmation with a qualified legal specialist.
3. Written Customer confirmation of the liability caps and qualified legal review.
4. Customer works-council evidence or a recorded decision under Clause 13.5.
5. The remaining evidence gaps recorded in the readiness report (Article 30 register, retention schedule, financial-reporting/warranty/governing-law passages).
