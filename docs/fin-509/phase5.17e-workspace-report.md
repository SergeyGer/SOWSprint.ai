# Phase 5.17E — Workspace update for Scenario B Revision 7 and the three audits

**Bottom line.** The working Workspace under `data/workspace-5.16d/` was refreshed **in place**
from the live Scenario B store to **Revision 7** (digest
`873c1b5fcfd6432a95a6ef4344d8c94824518608c0d8b037ad7eda367eb3d94b`). The refresh copied the six
new immutable audit entries `0015`–`0020`, left all review decisions and provisioning records in
place, kept the real and synthetic contours separate, and did not delete a directory. The owner can
now inspect the full SOW (including a contract PDF **and Word** download), the primary audit and
each diagnostic audit separately, the consolidated unique findings table, all mandatory-check
statuses, the clarification question/answer history with decision mapping, revision-to-revision
diffs including **Revision 6 → Revision 7** and **Revision 1 → Revision 7**, and the Jira/Notion
dry-run plan bound to the exact revision digest. **Revision 7 is negative:** the primary audit and
diagnostic 2 failed document quality while diagnostic 1 passed, so the server gate blocks approval,
the business label is **Corrections applied — issues remain**, and no human approval was recorded.
Thirty-two screenshots (desktop + 390 px) were captured under `docs/fin-509/workspace-5.17/`. Changes
are uncommitted; no real approval, publication, provisioning, Jira/Notion/Film/verifier/customer
call or other external write was made.

> **Synthetic states are test fixtures** labelled `SYNTHETIC TEST STATE`; the synthetic captures
> include a historical **test-only** approval/provisioning confirmation in the demo contour. No real
> human approval, publication, provisioning or legal opinion is represented.

## 1. Scope, files and boundaries

This phase implemented the Workspace UI/refresh/export/tests/report layer and consumed the server
gates and audit-binding code produced by the parallel Phase 5.17 agent. It did not change
`scenario_b*`, `review/acceptance.py`, `data/runs.db`, `data/clarifications.db`, Scenario A files,
or the parallel agent's server-side gate files; it did not commit, approve or reject the real
Scenario B document, publish, provision, or write any external system.

Files added/changed by this phase:

- `src/sowsprint/workspace/insights.py` — read-only three-audit, consolidated-finding, checks,
  plan-binding and clarification-mapping views. Primary selection uses the explicit
  `audit_group` binding (not "last matching entry"); missing diagnostics are shown as missing.
- `src/sowsprint/workspace/export.py` — complete contract Word export from the canonical SOW
  Markdown, labelled with the explicit user-facing revision and status note.
- `src/sowsprint/workspace/refresh.py` — primary-by-binding selection in the real refresh,
  audit-group metadata, and safe copying of the regenerated synthetic audit group into the
  synthetic contour without touching the real audit trail or decision ledgers.
- `demo/pages/6_Run_Approval.py` — new Three audits, Consolidated findings and Checks &
  dry-run plan tabs; contract Word button; full revision-field captions; expanded clarification
  history with decision mapping; Revision 6→7 and Revision 1→7 diff presets; primary/diagnostic
  gate warning and dedicated checks.
- `scripts/phase517e_workspace_refresh.py` — in-place refresh command with optional
  `--require-revision` / `--require-audits` readiness checks.
- `scripts/phase517e_workspace_screenshots.py` — desktop/mobile screenshot capture and real
  contract PDF/Word download verification.
- `tests/test_phase517e_workspace.py` — **10 passed**.
- `tests/test_phase517e_workspace_browser.py` — **9 passed** at 1440×1000 and 390×844
  (including a synthetic primary-PASS/diagnostic-findings-block fixture).
- `tests/test_phase516d_workspace_browser.py` — updated assertions for the new clarification
  label and the current latest-pair diff; the existing suite passed.
- `docs/fin-509/workspace-5.17/` — **32 PNGs** plus `screenshot-manifest.json`.
- this report.

Parallel-agent inputs read but not modified by this phase include
`src/sowsprint/workspace/audit_binding.py`, the P0 changes in
`src/sowsprint/workspace/{status,service,store,publication,roles}.py`,
`src/sowsprint/workspace/synthetic.py`, `docs/fin-509/phase5.17-report.md` and the live Rev7 stores.
Their changes are not claimed as this phase's work.

## 2. Refresh state — Revision 7, audit group and decisions

Refresh command executed (in place; no target directory deletion):

```bash
.venv/bin/python scripts/phase517e_workspace_refresh.py --contour all \
    --require-revision 7 --require-audits 3
```

Recorded refresh time: **2026-12-26T22:14:04+00:00**. Real contour result:

- latest revision: **Revision 7**; snapshot digest
  `873c1b5fcfd6432a95a6ef4344d8c94824518608c0d8b037ad7eda367eb3d94b`;
  row status **rejected**; row audit id `audit-0f797511301e994b`;
  business label **Corrections applied — issues remain**;
- audit group **`audit-group-873c1b5fcfd6432a`**; explicit binding verified;
  primary entry **`0016-audit-0f797511301e994b`**; diagnostic entries
  **`0018-audit-0f797511301e994b`** and **`0020-audit-0f797511301e994b`**;
- new audit entries copied: `0015`–`0020` (three freeze + three audit records); the entire copied
  audit trail verifies **246 artifact hashes in 20 records**;
- review decisions: **0 → 0** preserved; provisioning confirmations: **0 → 0** preserved; no human
  decision was recorded for Revision 7;
- the audit trail entries `0001`–`0014`, Revisions 1–6 and the prior refresh history remain in
  place; the target directory and its local ledgers were not deleted;
- synthetic contour (separate): **8 fixtures**, decisions **4 → 4** preserved, provisioning
  confirmations **1 → 1** preserved, with its own audit group and audit trail; no real run id,
  digest or ledger is shared.

Revision 7 is shown rather than hidden. The server gate's full blocking reason is displayed:
the revision row is `REJECTED` (approval requires an explicitly accepted revision), the primary
document quality is `FAIL` with one active finding, diagnostic 2 is incomplete (its document
quality is `FAIL` with two active findings), two diagnostic findings remain unresolved, and one
primary finding remains unresolved. The manual Approve control is therefore unavailable; no real
decision is recorded. The parallel Phase 5.17 audit report is the authority for the underlying
Rev7 content: the primary and diagnostic 2 (its audit ordinal 3) found a repeated-rejection
contradiction, and diagnostic 2 also found the SOWB-9 external-calls wording issue. This Workspace
does not resolve either finding.

### 2.1 Three-audit results (displayed separately)

The Workspace's UI labels are **Primary audit**, **Diagnostic audit 1** and **Diagnostic audit 2**
(entry 0016, 0018 and 0020 respectively). In the parallel Phase 5.17 report's global wording these
are audit ordinals 1, 2 and 3; the entry IDs below remove that ambiguity.

| UI audit | Entry | Execution | Document quality | Candidate Acceptance | Raw quality | Calibrated quality | Findings | Cost USD |
|---|---|---|---:|---|---|---:|---:|---:|---:|
| Primary audit | `0016-audit-0f797511301e994b` | PASS | **FAIL** | ACCEPTED | 0.88 | 0.95 | 1 | 0.058168 |
| Diagnostic audit 1 | `0018-audit-0f797511301e994b` | PASS | **PASS** | ACCEPTED | 1.00 | 1.00 | 0 | 0.010994 |
| Diagnostic audit 2 | `0020-audit-0f797511301e994b` | PASS | **FAIL** | ACCEPTED | 0.84 | 0.90 | 2 | 0.013014 |

All three audits have a **PASS** deterministic verdict (six check groups each), **54/54** claims
verified, grounding 1.0 and human approval `NOT_REQUESTED`; all total **$0.082176**, 148,854
prompt tokens, 5,518 completion tokens and 99,230 cached tokens. The UI displays each audit's raw,
calibrated and deterministic verdicts, scores, findings, identifying entry/audit IDs, model/cost
and expandable raw/calibrated JSON separately. The primary selection was checked against the
explicit audit-group binding, so it is entry `0016`, never the later diagnostic entry `0020`.

## 3. New owner views

### 3.1 Consolidated findings

The consolidated table (tab **Consolidated findings**) contains unique findings only, with IDs,
source audits, highest severity, candidate-acceptance classification, sources and per-audit
occurrence. Grouping uses explicit finding identifiers when present; otherwise it uses normalised
description similarity (Jaccard ≥ 0.20). This is disclosed in the UI. For Rev7 it produces
**2 unique findings**:

| ID | Finding (short) | Severity | Classification | Candidate-acceptance classification | Occurrence |
|---|---|---|---:|---|---|---|
| CF-01 | Repeated-rejection wording contradicts the B23 grounds | medium | Shared by 2 audits | Uncertain | Primary ×1, Diagnostic audit 2 ×1 |
| CF-02 | SOWB-9 dry-run criterion says external writes but not external calls | medium | Found by 1 audit | Uncertain | Diagnostic audit 2 ×1 |

The table is backed by per-finding detail expanders containing each source audit's full
description, evidence, remediation and candidate-acceptance classification. No primary-only or
diagnostic-only finding is hidden; missing diagnostic audits are shown as missing rather than
invented.

### 3.2 Mandatory-check dashboard

The **Checks & dry-run plan** tab shows every required row:

| Check | Result for Revision 7 |
|---|---|
| Deterministic checks | **PASS** — 3 of 3 audit records present; each audit `PASS` (6 check groups each) |
| Semantic evidence | **PASS** — primary, diagnostic 1 and diagnostic 2 each 54/54 claims verified |
| Audit-trail integrity | **PASS** — 246 artifact hashes in 20 records; audit group explicitly bound |
| Commercial integrity | **PASS** — all three Candidate Acceptance commercial checks pass |
| PDF / Word consistency | **PASS** — 64 content anchors; 29 PDF pages; 774 Word paragraphs |
| Approval gates (server-side) | **FAIL** — document quality FAIL; revision row REJECTED; diagnostic audit incomplete; 2 unresolved diagnostic findings; 1 primary active finding |

The approval-gate row uses the server's `WorkspaceCase.gate` verbatim; the UI never allows a
decision the server denies. A dedicated temporary `SYNTHETIC TEST STATE` browser fixture makes the
primary and both diagnostic audits complete and passing, but gives each diagnostic one medium
finding. The server gate then fails only `diagnostic_findings` with "2 unresolved diagnostic
finding(s)", the UI shows **Diagnostic audits block approval**, and the Approve button is disabled.
This proves the primary-PASS + unresolved-diagnostic-findings requirement independently of the
negative real Rev7 result.

### 3.3 SOW, contract PDF/Word and downloads

The **Full SOW** tab displays the complete canonical SOW and explicitly reports the saved document
revision fields (`revision_index=6`, `revision_number=7`, `revision_label=Revision 7`, plus the
legacy 0-based field). The Review tab offers:

- **Download contract PDF** — Revision 7, 88,589 bytes, `%PDF-`;
- **Download contract Word** — Revision 7, 63,903 bytes, generated from the canonical Markdown
  with the full clause/schedule content (774 paragraphs);
- separate **Download review report — PDF** and **Download review report — Word** outputs.

Both contract files carry the current business status and the explicit status note "REAL SCENARIO
B copy — not approved for publication; no real human approval recorded". Both were actually
downloaded in the browser and screenshot verification at desktop and 390 px.

### 3.4 Clarification history and decision mapping

The Review tab shows **Clarification question/answer history (14)** — **open: 0**, **answered/
closed: 14** for Rev7. Every closed row has its question, answer, status, request id, source
revision, answering actor/time, origin and an explicit **Decision mapping** line. The five
Rev7 closures map through their origins to B19, B20, B21, B22 and B19 respectively; older history
maps to B7–B14. Rows with no B/OD/A ID (for example the pre-agreed synthetic parameters) state
that no ID is recorded and show the origin rather than inventing one.

### 3.5 Revision history and diffs

The **Revision history & diffs** tab lists every saved revision with canonical label, internal
0-based index, status, digest, audit id and timestamp. Two preset buttons provide
**Show Revision 6 → Revision 7** and **Show Revision 1 → Revision 7**; the form still allows any
other pair. The displayed headings and legend use canonical user-facing labels. The current
history ends with Revision 7 (row status rejected); no human decision is recorded for the run.

### 3.6 Jira/Notion dry-run plan binding

The **Checks & dry-run plan** tab loads the plan from the primary audit's immutable input-freeze
entry `0015-freeze-audit-0f797511301e994b`. The plan is **BOUND** to the exact snapshot digest
`873c1b5fcfd6432a95a6ef4344d8c94824518608c0d8b037ad7eda367eb3d94b` and plan SHA-256
`0e6fa067762df06766e1fec35309027485a851efd3ac97801bcb1b307e188a08`. Its frozen counts are 1 Jira
project, 4 epics, 13 stories, 1 Notion page and 19 planned calls; environment `TEST_ONLY`,
`dry_run=true`, live execution not allowed and external calls executed 0. The page shows the
freeze entry, audit id, digest, counts, preview calls and dry-run guardrails. **Nothing was
executed**; no Jira, Notion or other external system was called.

## 4. Screenshots

Directory: `docs/fin-509/workspace-5.17/`; manifest:
`docs/fin-509/workspace-5.17/screenshot-manifest.json` (32 screenshots; 2 download-verification
records; no password/token/VPS address). Every listed stem below exists as `-desktop.png` and
`-mobile.png` at 1440×1000 and 390×844:

| Stem | Shows |
|---|---|
| `01-real-current-state` | Real Rev7, negative business label, 7 blocking reasons, no human approval |
| `02-real-three-audits-overview` | Audit group, binding, primary + both diagnostics, cost table |
| `02b-real-primary-audit` | Primary audit (entry 0016) opened separately with verdicts and finding |
| `03-real-diagnostic-audit-1` | Diagnostic 1 (entry 0018) opened separately |
| `03b-real-diagnostic-audit-2` | Diagnostic 2 (entry 0020) opened separately |
| `04-real-consolidated-findings` | 2 unique findings with IDs/sources/classification/occurrence |
| `05-real-checks-dashboard` | Deterministic, semantic, audit-trail, commercial, PDF/Word, gate |
| `06-real-jira-notion-plan` | Plan bound to digest, freeze entry, plan SHA-256 and guardrails |
| `07-real-downloads` | Contract PDF + Word and separate review-report downloads |
| `08-real-clarification-history` | Clarification heading, counts and decision-mapping note |
| `08b-real-clarification-closed-history` | Closed Q/A, origin, status and decision mapping |
| `09-real-diff-latest-pair` | Canonical **Revision 6 → Revision 7** diff |
| `10-real-diff-first-to-latest` | Canonical **Revision 1 → Revision 7** diff |
| `11-synthetic-positive-approved-provisioned` | **SYNTHETIC TEST STATE** — existing test approval + provisioning (not real) |
| `12-synthetic-negative-review-required` | **SYNTHETIC TEST STATE** — primary failure, blocked |
| `13-synthetic-negative-awaiting-clarification` | **SYNTHETIC TEST STATE** — open clarification, blocked |

The real captures contain only the local `127.0.0.1` URLs, no credentials and no VPS address.
The positive synthetic fixture was not reset or fabricated by the screenshot script; the
existing synthetic decision/provisioning history was preserved.

## 5. Tests, lint, docs and isolation

- `tests/test_phase517e_workspace.py` — **10 passed**.
- `tests/test_phase517e_workspace_browser.py` — **9 passed** (desktop + 390 px, including
  three-audit separation, consolidated table, checks/plan, contract PDF/Word downloads,
  clarification history, revision presets and the synthetic primary-PASS/diagnostic-block gate).
- `tests/test_phase516d_workspace_browser.py` — **16 passed**.
- Existing Workspace suites `tests/test_phase515c_workspace_browser.py`,
  `tests/test_phase515c_workspace_review.py` and `tests/test_phase516d_workspace.py` — **66 passed**.
- Full suite `.venv/bin/pytest tests/ -o addopts="" -q` in an isolated setup — **2113 passed,
  36 skipped, 1 warning in 832.25 s (exit 0)**.
- Ruff on the Phase 5.17E files — **All checks passed**; repository-wide `ruff check`:
  **All checks passed**.
- `scripts/check_docs.py` — **426 references checked across 240 documents**. The only 38 findings
  are links in the parallel `docs/fin-509/phase5.17-report.md` to new Phase 5.17 files that exist
  locally but are not yet git-tracked; they are expected to be tracked by the lead commit. This
  report introduced **no markdown link references** and no broken or missing reference. After the
  lead stages the Phase 5.17 files, the check should be clean.
- `scripts/check_private_infra.py` — **passed** (no Office documents or public addresses).
- Isolation: 19 protected file hashes and three audit-trail trees were captured immediately before
  and after the full-suite run and compared exactly. **No file was added, removed or changed**
  (`changed_files=[]`, `missing_files=[]`, `tree_changes={}`). Unchanged protected hashes included
  Scenario A `data/runs.db` `6b1d57d4…`, `data/clarifications.db` `7339759d…`,
  `src/sowsprint/review/acceptance.py` `0abca586…`; live Scenario B `runs.db` `af6a8d4e…` and
  `clarifications.db` `19becd46…`; real `runs.db` `6636a307…`, `clarifications.db` `c04b5786…`,
  `review_workflow.db` `57c386ce…`, `provisioning.db` `c69254d2…`, and the 266-file real audit
  trail; synthetic `runs.db` `96728d20…`, `clarifications.db` `35f6d217…`,
  `review_workflow.db` `715c8e57…`, `provisioning.db` `4c419c35…`, and the 264-file synthetic
  audit trail; live audit trail 266 files; both mode-600 local-account files. Decision/provisioning
  counts remained real **0/0** and synthetic **4/1**. The tests used temporary stores and the
  extended SQLite write guard; no protected store changed.

## 6. Running services and owner access

| Contour | URL | PID | Workspace |
|---|---|---|---|
| Real Scenario B review | `http://127.0.0.1:8517/Run_Approval` | `1126631` | `data/workspace-5.16d/real` |
| Synthetic demo | `http://127.0.0.1:8518/Run_Approval` | `1126632` | `data/workspace-5.16d/synthetic` |

Both bind `127.0.0.1` only. From the owner's computer, keep this SSH tunnel open and browse
`http://127.0.0.1:8517/Run_Approval` (host placeholder only; no address is stored in the repo):

```bash
ssh -N -o ExitOnForwardFailure=yes -L 8517:127.0.0.1:8517 root@<VPS_PUBLIC_HOST>
# optional synthetic demo:
# ssh -N -o ExitOnForwardFailure=yes -L 8518:127.0.0.1:8518 root@<VPS_PUBLIC_HOST>
```

The personal owner account is **`sergey`** with roles
`viewer,reviewer,approver,provisioning_authorizer`. Its credentials are only in
`data/workspace-5.16d/local-auth-credentials.json` (mode 600, gitignored); the password is not in
this report, git, screenshots or the manifest. The owner can retrieve the file over the same SSH
access. The launcher enables local-only accounts and disables API-key auth. No real approval is
recorded for Scenario B; any real Approve/Request changes action remains the owner's own
server-gated decision for the exact digest.

## 7. Remaining gaps and owner actions

- **Revision 7 is rejected and must not be approved.** The server gate blocks it. The next step is
  a separately authorised repair revision that resolves the repeated-rejection contradiction and
  the SOWB-9 external-calls wording gap, followed by a fresh three-audit group. This phase did not
  modify the Rev7 document or run another audit.
- **No real external operation.** The Jira/Notion plan is a bound, preliminary dry-run artifact;
  no Jira/Notion/Film/verifier/customer call or publication was made. Any real provisioning still
  requires the separate server-side approval, provisioning confirmation and publication handoff.
- **Synthetic approval and provisioning screenshots are test fixtures**, not evidence of a real
  approval or provisioning. The synthetic contour keeps its own limited test history; the real
  contour has no decision.
- **Docs tracking.** New Phase 5.17E screenshots and this report are untracked until the lead
  commits them (the phase is intentionally uncommitted); no broken reference was introduced in
  this report.
- **Follow-up refresh.** If the live Scenario B store gains a later revision, re-run
  `.venv/bin/python scripts/phase517e_workspace_refresh.py --contour real` and reload the page.
  Do not fabricate a revision or audit result that is not in the live store.

## 8. Result

The working Workspace is on Scenario B **Revision 7** with the three separately displayed audits,
the consolidated two-finding view, all mandatory-check statuses, clarification history with
decision mapping, revision diffs including 6→7 and 1→7, contract PDF and Word downloads, and a
Jira/Notion dry-run plan bound to the exact digest. The owner can reach it at the localhost URL
through an SSH tunnel. Revision 7 remains rejected and approval remains blocked; no real approval,
publication, provisioning or external write occurred. Changes are left uncommitted.
