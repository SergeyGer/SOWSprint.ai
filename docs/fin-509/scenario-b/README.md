# Scenario B — positive / complete synthetic workflow (offline preparation)

> **SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL**
>
> Every person, organisation, confirmation, evidence source, commercial term, and delivery
> commitment in this folder is fabricated for the SOWSprint demonstration. Nothing here is a
> real customer requirement, a real contract, real legal advice, a real approval, real evidence,
> or a real Jira/Notion write.

## What Scenario B is

Scenario B is the positive/complete counterpart to Scenario A (the negative/controlled review
track). It exercises a happy path **without disabling or bypassing any existing check**:

1. fully specified requirements and a fixed four-milestone technical Blueprint;
2. fixed commercial parameters (USD 480,000, six payments, 100% total, pro-rata termination,
   90-day warranty, German law, Berlin jurisdiction) plus the synthetic owner decisions B7–B9:
   general liability cap USD 480,000, combined increased aggregate cap USD 960,000, P1 USD 48,000
   and final reconciliation, and the retention/Severity 1/precedence positions;
3. explicitly labelled synthetic evidence and synthetic confirmations for DPO, Compliance Lead,
   Works Council, liability-cap confirmation, and legal review;
4. a parent revision with exactly one deterministic Blueprint-conformance defect (an undefined
   `M5` reference in clause 3) and a candidate revision that removes only that defect;
5. a deterministic offline mock audit (clearly labelled `MOCK AUDIT`) using the real
   `audit_status`, `score_from_findings`, `commercial_terms`, and `evaluate_candidate` functions;
6. a TEST ONLY Jira/Notion dry-run payload plan, with no credentials and no external calls;
7. an exact-revision approval-binding expectation and temporary-ledger tests — no real human
   approval is recorded in production data.

Scenario A is a separate negative/controlled-review track. Scenario B fixtures do not reference
Scenario A state, use their own `run-scenario-b-synthetic-001` identifiers, and do not modify
Scenario A artifacts.

## Files

| File | Purpose |
| --- | --- |
| `business-brief.json` | Fully specified requirements, scope, constraints, metrics, risks, and compliance flags. |
| `technical-blueprint.json` | Fixed Blueprint (`SOWB-BLUEPRINT-001` v1.0.0) with 4 milestones, 13 stories, 73 points, 16 weeks, AC, dependencies, NFRs, DoD, and SHA-256. |
| `commercial-terms.json` | Active versioned commercial-requirements record (`5.14B-1`) with B7–B9 structured parameters, the approved exact IP liability summary, six payments / 100%, payment triggers, pro-rata and final reconciliation, liability caps, 90-day warranty, German law and Berlin jurisdiction. |
| `archive/commercial-terms-v5.12B-1.json` | Immutable prior commercial-requirements snapshot preserved for history and the Revision 2 recompute. |
| `archive/commercial-terms-v5.13A-2.json` | Immutable `5.13A-2` snapshot that introduced B7–B9; it is the exact input used to build and audit the saved live Revision 3. |
| `archive/semantic-support-matrix-v5.12B-1.json` | Immutable prior semantic-support snapshot used for the saved-parameter recompute. |
| `synthetic-evidence-sources.json` | Manifest of 15 synthetic sources (five confirmation sources, nine prior evidence-only support sources and the synthetic Clause 7 variation record) with file paths, SHA-256 values, 33 chunk ids, and explicit non-real flags. |
| `synthetic-confirmations.json` | DPO, Compliance Lead, Works Council, liability-cap, and legal-review confirmations marked unusable as real opinions/approvals. |
| `semantic-support-matrix.json` | Clause-level semantic support map: every material claim to its allowed synthetic evidence chunks, including the B7–B9 claims. Separate from the unchanged grounding formula. |
| `controlled-live-config.json` | Separate versioned controlled-live configuration (`SCENARIO-B-CONTROLLED-LIVE-001` v1.3.0): real generation/audit allowed for the authorised run only; TEST ONLY; zero external writes; offline mock audit not accepted as live evidence. |
| `synthetic-sources/*.md` | The 15 synthetic evidence source files, each starting with the exact fixture marker. |
| `sow-revision-1-parent.json` | Initial draft (revision record 1 / document revision field 0) with the intended deterministic defect. |
| `sow-revision-2-candidate.json` | Candidate (revision record 2 / document revision field 1) that fixes only clause 3. |
| `expected-audit-acceptance-trail.json` | Deterministic expected audit, status, Candidate Acceptance, and approval-binding trail; mock audits are labelled. |
| `approval-binding-fixture.json` | Exact approval snapshot expected for revision 2; approval remains pending, with no recorded human decision. |
| `jira-notion-test-plan.json` | TEST ONLY Jira/Notion payload plan: 1 project, 4 epics, 13 stories, 1 Notion page, dry-run only. |

Related implementation and tests:

- `src/sowsprint/review/scenario_b_fixtures.py` — deterministic source-fixture builder.
- `src/sowsprint/review/scenario_b.py` — validation, mock audit, Candidate Acceptance example,
  PDF/commercial checks, dry-run plan guardrails, and exact-revision approval demo.
- `src/sowsprint/review/scenario_b_rules.py` — B7–B9 structured commercial rules,
  equivalence-aware text-to-parameter checks, derived-text consistency checks, and the B8
  reconciliation calculator.
- `src/sowsprint/review/scenario_b_commercial_sync.py` — renders the derived liability fields
  (IP summary, executive summary, compliance notes, Clause 9, Clause 14.5, Schedule 2) from
  the single structured commercial record.
- `src/sowsprint/review/scenario_b_upgrade.py` — read-only saved-Revision-2 loader and
  deterministic Revision 3 candidate builder (`build_scenario_b_revision_3_candidate`).
- `scripts/scenario_b_build.py` — writes the generated fixtures under this folder.
- `scripts/scenario_b_validate.py` — read-only offline validation report.
- `scripts/phase513b_recompute.py` — offline Revision 2 recompute and Revision 3 candidate
  handoff artifact.
- `tests/test_scenario_b_fixtures.py`, `tests/test_scenario_b_workflow.py`,
  `tests/test_phase513_scenario_b_rules.py` and
  `tests/test_phase513_scenario_b_owner_decisions.py`.
- `docs/fin-509/scenario-b-readiness-report.md` — readiness verdict and remaining gates.

## Offline commands

```bash
.venv/bin/python scripts/scenario_b_validate.py
.venv/bin/python scripts/scenario_b_build.py --write   # only regenerates Scenario B files
.venv/bin/python scripts/phase513b_recompute.py        # offline Rev 2 recompute + Rev 3 candidate; no live call
.venv/bin/pytest tests/test_scenario_b_fixtures.py tests/test_scenario_b_workflow.py \
  tests/test_phase513_scenario_b_rules.py tests/test_phase513_scenario_b_owner_decisions.py -q
```

The build and validation scripts make no model, network, Jira, Notion, or production-database
call. The validation function renders a SOW PDF into a temporary directory and removes it after
the existing PDF consistency check.

## Approval and publishing are deliberately not automatic

The candidate's quality audit can be PASS and Candidate Acceptance can be ACCEPTED while the
Workspace still shows **human approval NOT_REQUESTED** and **publication NOT_ELIGIBLE**. The
approval-binding fixture records no approval. The tests use temporary SQLite ledgers and a
synthetic test reviewer only to demonstrate that approval is bound to the exact snapshot digest
and becomes stale after any edit. A real reviewer must still record a real approval in the
Workspace, and a separate provisioning confirmation is required before any external write.

## Controlled-live run status (Phase 5.12B)

The offline fixtures remain offline-only. A separate versioned configuration,
`controlled-live-config.json`, was used for the authorised Phase 5.12C controlled-live run.
The run made one real generation, two real Critic audits, zero external writes and no approval.
It did not reach a passing final candidate: it stopped when the real Critic raised genuinely new
commercial decisions. The rejected candidate, raw responses, audit trail and full report are
preserved; see `docs/fin-509/phase5.12b-report.md`. Real Workspace approval, publication and
Jira/Notion test-environment creation remain separate human owner gates.

## Phase 5.13A/B owner decisions and deterministic handoff

Phase 5.13A records the synthetic owner decisions B7–B9 in
`docs/fin-509/phase5.13a-owner-decisions.{md,json}` and in the active
`commercial-terms.json` record (`5.13A-2`). The prior `5.12B-1` commercial and semantic snapshots
are preserved under `archive/`. The new deterministic rules in
`src/sowsprint/review/scenario_b_rules.py` (`5.13B-1`) check structured parameters and accept
equivalent wording instead of exact text fragments.

Phase 5.13B leaves the saved live Revision 2 audit history untouched. It recomputes the saved
Revision 2 offline (`docs/fin-509/phase5.13b-rules-recompute.json`) and writes a deterministic
**not-yet-audited** Revision 3 candidate
(`docs/fin-509/phase5.13a-revision-3-candidate.json`). The later Phase 5.13C live continuation
should run a fresh full Critic audit of that candidate; no Legal call is needed for the
deterministic assembly. The historical `scripts/phase512b_resume.py` path must not be rerun
because it targets the Phase 5.12 result files.

## Phase 5.14B Revision 4

Phase 5.14B records the owner-approved exact IP liability summary in commercial record
`5.14B-1` and renders every derived liability text field from that structured record. The
Revision 3 candidate (rejected) remains immutable; Revision 4 is built deterministically from
it by `scripts/phase514b_build.py` and differs only in `intellectual_property` plus the
revision/generated-at metadata. The B7–B9 decisions are unchanged.
