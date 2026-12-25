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
   90-day warranty, liability cap, German law, Berlin jurisdiction);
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
| `commercial-terms.json` | Six payments / 100%, payment triggers, pro-rata rules, liability cap confirmation status, 90-day warranty, German law and Berlin jurisdiction. |
| `synthetic-evidence-sources.json` | Manifest of five synthetic sources with file paths, SHA-256 values, chunk ids, and explicit non-real flags. |
| `synthetic-confirmations.json` | DPO, Compliance Lead, Works Council, liability-cap, and legal-review confirmations marked unusable as real opinions/approvals. |
| `synthetic-sources/*.md` | The five synthetic evidence source files, each starting with the exact fixture marker. |
| `sow-revision-1-parent.json` | Initial draft (revision record 1 / document revision field 0) with the intended deterministic defect. |
| `sow-revision-2-candidate.json` | Candidate (revision record 2 / document revision field 1) that fixes only clause 3. |
| `expected-audit-acceptance-trail.json` | Deterministic expected audit, status, Candidate Acceptance, and approval-binding trail; mock audits are labelled. |
| `approval-binding-fixture.json` | Exact approval snapshot expected for revision 2; approval remains pending, with no recorded human decision. |
| `jira-notion-test-plan.json` | TEST ONLY Jira/Notion payload plan: 1 project, 4 epics, 13 stories, 1 Notion page, dry-run only. |

Related implementation and tests:

- `src/sowsprint/review/scenario_b_fixtures.py` — deterministic source-fixture builder.
- `src/sowsprint/review/scenario_b.py` — validation, mock audit, Candidate Acceptance example,
  PDF/commercial checks, dry-run plan guardrails, and exact-revision approval demo.
- `scripts/scenario_b_build.py` — writes the generated fixtures under this folder.
- `scripts/scenario_b_validate.py` — read-only offline validation report.
- `tests/test_scenario_b_fixtures.py` and `tests/test_scenario_b_workflow.py`.
- `docs/fin-509/scenario-b-readiness-report.md` — readiness verdict and remaining gates.

## Offline commands

```bash
.venv/bin/python scripts/scenario_b_validate.py
.venv/bin/python scripts/scenario_b_build.py --write   # only regenerates Scenario B files
.venv/bin/pytest tests/test_scenario_b_fixtures.py tests/test_scenario_b_workflow.py -q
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

## Not yet authorised

Controlled live generation, a real Critic call, a real Workspace approval, and any creation of
Jira/Notion objects in a test environment each require a later owner decision. No real external
object, approval, publication, commit, or production-data change is made by this preparation.
