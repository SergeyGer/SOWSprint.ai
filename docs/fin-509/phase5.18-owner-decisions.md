# Phase 5.18 owner decisions — CF-01 and CF-02

> SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.

- Commercial record: **5.18A-1** (previous 5.17A-1)
- Blueprint: **SOWB-BLUEPRINT-001 v1.4.0** (previous v1.3.0)
- Authorisation: offline preparation only; no paid call, audit, approval or publication.

These owner decisions respond to the two consolidated Revision 7 findings. The three Revision 7 audits remain historical records; Revision 8 is a candidate awaiting a separately authorised paid audit.

| Decision | Finding | Owner decision |
|---|---|---|
| **CF-01** | REV7-FINDING-1 (medium, ambiguity) | Remove every residual limitation to previously stated non-conformities; every representation of repeated rejection or remediation must carry B23's four grounds with the violation described and the applicable criterion cited. No new requirements outside scope. |
| **CF-02** | REV7-FINDING-2 (medium, scope_drift) | SOWB-9 must prohibit any external call, including any read-only external call, and any external write; use only local synthetic data and simulation of integrations; zero external calls and zero external writes. Related Clause/Schedule/evidence/brief/plan/structured surfaces must match. |

## CF-02 exact statement

> Every SOWB-9 integration check uses only local synthetic data and simulation of integrations. No external call of any kind, including any read-only external call, and no external write, is permitted. Zero external calls and zero external writes apply to all validation, acceptance-pack and dry-run activities.

## Blueprint and commercial history

- Blueprint v1.3.0 SHA-256 `eb1d8f063d2ec1d92d6a524b2c2a89bb29cb003ba28a165c24f7d3e064089a47` is preserved in `archive/technical-blueprint-v1.3.0.json` and in `change_history`.
- Commercial record 5.17A-1 is preserved at `archive/commercial-terms-v5.17A-1.json`.
- The complete pre-5.18 active fixture set is preserved under `archive/phase5.17A-1/` with `SHA256SUMS.txt`.
- B7–B25 remain valid; four milestones, 13 stories, 73 story points, 16 delivery weeks, the USD 480,000 price and the B19–B25 rules are unchanged.

## Boundaries

- No paid LLM call, audit, audit-trail entry, approval, publication, provisioning, Jira/Notion/Film/verifier call, customer contact or commit.
- Scenario A, `data/runs.db`, `data/clarifications.db`, the Scenario B live revisions 1–7, audit entries 0001–0020 and Workspace stores were not modified.
- The overall approved budget remains USD 15.099945 spent / USD 8.900055 remaining; no Phase 5.18 paid phase was recorded.
