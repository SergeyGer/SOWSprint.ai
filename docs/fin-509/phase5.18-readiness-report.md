# Phase 5.18 readiness report — deterministic Scenario B Revision 8 (CF-01/CF-02)

**Bottom line.** Revision 8 is a deterministic, **unaudited** Scenario B candidate built from the
saved Revision 7. Owner decisions **CF-01** (remove every residual repeated-rejection limitation;
all representations carry B23's four grounds) and **CF-02** (prohibit every external call,
including any read-only external call; zero external calls and zero external writes; local
synthetic data and simulation of integrations only) are applied across the document, Schedules,
Blueprint, commercial record, evidence, brief, live config and Jira/Notion plan. All prior and new
deterministic checks are green, the semantic matrix is **54/54**, PDF/Word/plan consistency is
green, and both CF findings are deterministically reproduced on Revision 7 and cleared on
Revision 8. **No paid LLM call, audit, audit-trail entry, approval, publication, provisioning,
Jira/Notion/Film/verifier call, customer contact or commit was made.** The overall approved budget
is unchanged at **USD 15.099945 spent / USD 8.900055 remaining**. Revision 8 is
`CANDIDATE_READY_FOR_SEPARATE_PAID_AUDIT_AUTHORISATION`; the three Revision 7 audits remain
historical, and **a separately authorised paid audit of Revision 8 has not been requested by this
report**.

> **SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.** Nothing here is a
> real contract, signature, payment, legal opinion, publication, audit or human approval.

## 1. Scope and boundaries

- **Offline only:** no paid provider call, no Critic/Legal/LLM repair call, no full regeneration,
  no audit, no new audit-trail record, no approval, no publication, no provisioning.
- **Historical boundaries:** Scenario A, `data/runs.db`, `data/clarifications.db`, the Scenario B
  live revisions 1–7, the live `runs.db` revision rows, audit entries `0001`–`0020`, the existing
  archives and all prior Scenario B reports were not modified. Workspace stores
  (`data/workspace-*`) were not refreshed or modified and remain pinned to Revision 7.
- **Parallel work:** the Phase 5.17F Workspace UAT work owns `demo/`,
  `src/sowsprint/workspace/*`, `review/report.py` and the Workspace fixtures; this phase did not
  touch them. The `docs/fin-509/workspace-5.15`, `workspace-5.16`, `workspace-5.17` and
  `workspace-5.17-uat` UAT screenshots/reports were observed changed by that parallel agent and
  are excluded from this phase's historical-document invariant check (the excluded paths are
  recorded in `phase5.18-protected-verification.json`). No Scenario B, audit or budget file
  changed.
- **No live-store row:** no Revision 8 row was inserted into `data/scenario_b_live/runs.db`. The
  prepared candidate row is recorded only as
  [phase5.18-revision-8-row-prepared.json](phase5.18-revision-8-row-prepared.json). The live store
  remains at 7 revision rows, latest Revision 7, `current_version = 7`, with 20 audit entries.

## 2. Owner decisions

| Decision | Finding | Owner decision applied |
|---|---|---|
| **CF-01** | REV7-FINDING-1, medium, ambiguity, primary + diagnostic | Remove the residual single-ground limitation. Every representation of repeated rejection/remediation must match B23's four grounds: (1) a previously registered defect was not fully fixed; (2) the fix introduced a new material defect or regression; (3) a material defect objectively could not have been detected in the prior review; or (4) the fix violated a related acceptance criterion or mandatory requirement. Each repeated rejection must describe the violation and cite the applicable criterion; re-review must not introduce requirements outside agreed scope. No new requirements outside scope. |
| **CF-02** | REV7-FINDING-2, medium, scope_drift, diagnostic | SOWB-9 and all related surfaces prohibit **every external call, including any read-only external call**, and every external write. Only local synthetic data and simulation of integrations are used; zero external calls and zero external writes. No wording may permit read-only or external access. |

The exact CF-02 statement carried by the SOW and supporting surfaces is:

> Every SOWB-9 integration check uses only local synthetic data and simulation of integrations. No external call of any kind, including any read-only external call, and no external write, is permitted. Zero external calls and zero external writes apply to all validation, acceptance-pack and dry-run activities.

The owner-decision record is [phase5.18-owner-decisions.json](phase5.18-owner-decisions.json)
with a readable companion [phase5.18-owner-decisions.md](phase5.18-owner-decisions.md).

## 3. What changed

### 3.1 Versioned records and preserved history

- Commercial record advances from **5.17A-1** to **5.18A-1**. 5.17A-1 is preserved at
  `docs/fin-509/scenario-b/archive/commercial-terms-v5.17A-1.json`; the full pre-5.18 active
  fixture set is preserved at `docs/fin-509/scenario-b/archive/phase5.17A-1/` with
  `SHA256SUMS.txt`.
- Blueprint advances from **v1.3.0** to **v1.4.0** because SOWB-9 and the Definition of Done
  changed. v1.3.0 SHA-256
  `eb1d8f063d2ec1d92d6a524b2c2a89bb29cb003ba28a165c24f7d3e064089a47` is preserved in
  `archive/technical-blueprint-v1.3.0.json` and in `change_history`; v1.0.0, v1.1.0 and v1.2.0
  remain preserved. v1.4.0 SHA-256 is
  `02de7ade8a5bc250c18bba5dc72cf9267f540e6fc8ac1ee3771765500f5b3478`.
- The controlled-live config advances from v1.4.0 to v1.5.0; the previous file is archived.
  The semantic matrix advances to `scenario-b-semantic-support-5.18A-1`; the 5.17A-1 file is
  archived. The business brief, evidence manifest, evidence source files, Jira/Notion plan,
  offline SOW fixtures and derived expected trail were regenerated deterministically.
- B7–B25, the four milestones M1–M4, 13 stories, 73 story points, 16 delivery weeks, the
  USD 480,000 fixed fee, six payments, B19–B25 rules, audit rules, quality thresholds and the
  grounding formula are unchanged.

### 3.2 CF-01 surfaces

- `acceptance_process` is rebuilt from the 5.18A-1 commercial record; the residual
  “Any repeated rejection is limited to the stated non-conformities” sentence is gone.
- Clause 5, Schedule 2 (`acceptance_process`, `final_acceptance_definition` and structured
  `repeated_rejection`), executive summary, assumptions, compliance notes, evidence, PDF and
  Word all carry the complete B23 four-ground rule with description and applicable-criterion
  requirements. Clause 5.5A applies B23 to individual story acceptance (SOWB-10–SOWB-12) and
  Final Acceptance; no narrower repeated-rejection wording exists in SOWB-10–SOWB-13, the
  Jira/Notion plan or the structured fields.
- The commercial `repeated_rejection` object marks the four grounds as exhaustive
  (`four_grounds_only: true`); its grounds equal the four B23 grounds exactly.

### 3.3 CF-02 surfaces

- Clause 2 (2.2(d), 2.3(f) and 2.5), Clause 5 (acceptance-pack evidence), Schedule 1 SOWB-9
  acceptance criteria, Schedule 2 (`acceptance_process`, `final_acceptance_definition` and
  structured `external_calls_policy`), `acceptance_process`, executive summary, assumptions,
  compliance notes, evidence, business brief, Jira/Notion plan, controlled-live config, PDF and
  Word carry the exact CF-02 statement.
- SOWB-9 now states every simulated call matches the tool schema, only local synthetic data is
  used, zero external calls (including any read-only external call) and zero external writes
  occur. The Blueprint v1.4.0 SOWB-9 and Definition of Done were updated.
- The structured `external_calls_policy` and Schedule 2 mirror prohibit external calls, include
  read-only calls, require zero external calls and zero external writes, forbid external access,
  and require local synthetic data and simulation only. Old write-only wording (“no external
  writes”, “without external writes”, “no live writes”, and the conditional Jira/Notion write
  authorisation) was removed from the document, Blueprint, brief, plan, config and evidence.

### 3.4 Revision 8 diff

- Parent: saved Revision 7, audit entry `0020-audit-0f797511301e994b` (primary `0016`, audit
  group `audit-group-873c1b5fcfd6432a`), snapshot digest
  `873c1b5fcfd6432a95a6ef4344d8c94824518608c0d8b037ad7eda367eb3d94b`, document SHA-256
  `e58e16c7324eb51ce7f8b25f2dcd4197334659a5cbda8ee044c52a86dbf0b142`.
- Revision 8 document SHA-256:
  `58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d`.
- Revision 8 records: revision field 7, `revision_index = 7`, `revision_number = 8`,
  `revision_label = "Revision 8"`; `document_revision_field = 7`, parent revision 7.
- Changed clauses: **2, 3, 5, 7**. Changed fields: `acceptance_process`,
  `assumptions_and_dependencies`, `blueprint_sha256`, `blueprint_version`, `change_control`,
  `compliance_notes`, `executive_summary`, `revision_index`, `revision_label`,
  `revision_number`, `schedules`. Material regression: **false**; no unexpected clause or field
  changed.
- Candidate artifacts: [phase5.18-revision-8-candidate.json](phase5.18-revision-8-candidate.json),
  [phase5.18-revision-8-candidate.pdf](phase5.18-revision-8-candidate.pdf),
  `phase5.18-revision-8-word.docx`.
- Full diff: [phase5.18-revision-7-to-8-diff.md](phase5.18-revision-7-to-8-diff.md) and
  [phase5.18-revision-7-to-8-diff.json](phase5.18-revision-7-to-8-diff.json).

## 4. Deterministic checks and historical reproduction

All layers were run on the candidate before recording the result
([phase5.18-deterministic-checks.json](phase5.18-deterministic-checks.json)):

| Layer | Result | Findings |
|---|---|---:|
| Phase 5.15 advanced checks | PASS | 0 |
| Phase 5.16 checks | PASS | 0 |
| Phase 5.17 checks (B19–B25) | PASS | 0 |
| Phase 5.18 CF-01/CF-02 checks | PASS | 0 |
| Live document validation | PASS | 0 errors |
| Semantic verification | PASS | 54/54 claims, grounding 1.0 |
| PDF consistency | PASS | 0 |
| Word + Jira/Notion plan surfaces | PASS | checked |
| Revision 4/5/6 finding resolutions on Rev8 | PASS | all resolved |

**Historical reproduction** used the frozen git `8071198` Revision 7 snapshot in
`tests/fixtures/phase518_rev7` and the archived 5.17A-1/v1.3.0 inputs — not the live store
([phase5.18-historical-repro-checks.json](phase5.18-historical-repro-checks.json)):

| Check | Findings on Rev7 | Findings on Rev8 | Reproduced |
|---|---:|---:|---|
| CF-01 B23 four-grounds consistency | 6 | 0 | yes |
| CF-02 zero external calls | 52 | 0 | yes |

Witnesses: the Rev7 `acceptance_process` contains the residual “stated non-conformities”
sentence (absent in Rev8); Rev7 SOWB-9 has no “zero external calls” wording and no exact CF-02
policy, while Rev8 SOWB-9 and every required surface carry it. Every new Phase 5.18 test is in
`tests/test_phase518_scenario_b_revision_8.py`; the historical path does not depend on the live
store once a Revision 8 row exists.

The prior-deterministic-check and finding-resolution summary is
[phase5.18-regression-results.json](phase5.18-regression-results.json); Blueprint/document/PDF/
Word/plan/evidence/commercial/config hashes are in
[phase5.18-blueprint-surfaces.json](phase5.18-blueprint-surfaces.json). The protected baseline
and post-change verification are in
[phase5.18-protected-baseline.json](phase5.18-protected-baseline.json) and
[phase5.18-protected-verification.json](phase5.18-protected-verification.json); verification is
green (prior Scenario B archives byte-identical, Scenario A/main DBs unchanged, live store and
Workspace real store pinned at Revision 7, 20 audit entries, budget files unchanged).

## 5. Candidate state and what is not done

- Candidate state: `CANDIDATE_READY_FOR_SEPARATE_PAID_AUDIT_AUTHORISATION`. Audited: **false**.
  Approved: **false**. Published: **false**. Approval status: **NOT_REQUESTED**. Publication
  eligibility: **NOT_ELIGIBLE**. Paid audits completed: 0. External writes: 0.
- **No paid audits of Revision 8** (the three Revision 7 audits `0016`, `0018`, `0020` remain
  historical and rejected; their findings were not re-run as paid calls).
- No Revision 8 live-store row, no audit-trail entry, no Workspace refresh, no approval, no
  publication, no provisioning, no Jira/Notion/Film/verifier/customer contact and no commit.
- No paid phase or budget ledger entry was recorded for Phase 5.18. The overall approved budget
  remains **USD 15.099945 spent / USD 8.900055 remaining**; the Phase 5.17 three-audit reference
  cost was USD 0.082176 and is not a Phase 5.18 authorisation.
- The Workspace stays pinned to Revision 7 (digest
  `873c1b5fcfd6432a95a6ef4344d8c94824518608c0d8b037ad7eda367eb3d94b`), and its real store still
  has latest revision 7.

## 6. Residual risks

- Revision 8 is still a candidate. A paid Critic audit may find new advisory or blocking issues;
  no audit outcome is claimed here. The deterministic checks are not a substitute for the
  separately authorised paid audit.
- The parallel Phase 5.17F Workspace UAT work may change Workspace files and UAT screenshots
  after this report; those changes are outside this phase and do not alter the Scenario B
  candidate or audit history. The UAT remediation should be completed before any paid Revision 8
  audit is requested.
- No live-store Revision 8 row or paid-audit runner is implemented in this offline phase. Any
  future paid phase must freeze the exact Revision 8 document and inputs, create its own audit
  trail entries and budget ledger record, and preserve the historical rows.
- Workspace publication/approval remains gated and separate; the candidate has no human
  approval and no publication eligibility.

## 7. Readiness checklist for a separately authorised paid audit

- [x] Revision 8 built deterministically from saved Revision 7 with preserved parent lineage.
- [x] CF-01 removed the residual limitation and all representations carry B23's four grounds.
- [x] CF-02 prohibits every external call, including read-only calls, and every external write;
      local synthetic data and simulation only.
- [x] All Phase 5.15/5.16/5.17 deterministic checks and both Phase 5.18 checks are green.
- [x] CF-01 and CF-02 reproduce on the frozen Revision 7 snapshot and pass on Revision 8.
- [x] Semantic 54/54, grounding 1.0, PDF/Word/plan consistency, structured/Blueprint/commercial/
      evidence consistency verified.
- [x] Historical revisions 1–7, audit entries 0001–0020, Scenario A, main DBs, live store and
      Workspace stores unchanged; overall budget unchanged.
- [x] Candidate state is unaudited, unapproved and unpublished; Workspace remains on Revision 7.
- [ ] **Separate owner authorisation of a new paid audit phase for frozen Revision 8** (including
      an explicit phase cap).
- [ ] **Exactly three Critic audits** (one primary, two diagnostic) on the frozen Revision 8
      document and inputs; any Legal call, LLM repair, full regeneration, retry, additional audit
      or token-limit increase requires further separate authorisation.
- [ ] Budget ledger entry for that separately authorised phase (not this report).
- [ ] Real human approval of the exact Revision 8, if later requested.
- [ ] Publication/provisioning/Jira/Notion/Film/verifier/customer contacts, each separately
      authorised and gated.

**Verdict:** READY for a separately authorised paid audit of Revision 8 after the UAT
remediation is completed. This report does not itself authorise, request or record that audit.
The overall approved budget remains USD 15.099945 spent / USD 8.900055 remaining; Phase 5.18
spent USD 0.000000 and no paid phase was recorded.
