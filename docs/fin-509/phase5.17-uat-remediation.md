# Phase 5.17 — Workspace 5.16 UAT remediation report

**Scope:** independent Workspace UAT of PR #445 / `a4edd08` (report `SOWSprint_Workspace_UAT_5.16_RU`, 4 pages) fixed as an extension of Phase 5.17.  
**Status:** all 12 independent UAT checks pass; all other targeted suites and lint pass; no commit was made; no paid LLM call, approval, publication, provisioning, Jira/Notion, Film, verifier, customer contact or external write occurred. External writes: **0**.

## 1. UAT acceptance result

| Point | Result |
| --- | --- |
| Independent UAT report at `a4edd08` (before fixes) | **3 passed / 9 failed** of 12 |
| Measured baseline on the Phase 5.17 base commit `a8e7655` before this work | **6 passed / 6 failed** of 12 (some gate/primary-audit defects had already been addressed by Phase 5.17) |
| After this remediation | **12 passed / 0 failed** — no xfail, no skip |
| Command | `.venv/bin/python -m pytest tests/test_uat_workspace_516.py -o addopts="" -q` |

### UAT test and fixture adaptation (single adaptation)

* Copied the attached 202-line test verbatim to [`tests/test_uat_workspace_516.py`](../../tests/test_uat_workspace_516.py), with **one** changed line: `SOURCE` now points to the frozen fixture.
* Created the frozen tracked fixture from `git archive a4edd08 data/scenario_b_live` at [`tests/fixtures/uat_workspace_516/scenario_b_live/`](../../tests/fixtures/uat_workspace_516/scenario_b_live/) (181 files, Revision 6, digest `81da638331ae…`, audits 0010 primary / 0012 / 0014 diagnostics). All assertions/behaviour are unchanged; every test mutation uses `tmp_path` copies.
* Added a per-file `I001` ruff ignore for the attached UAT file in `pyproject.toml`; this only preserves the supplied file's import order and does not change its behaviour.
* Added `pymupdf>=1.24` to `requirements-dev.txt` and installed `pymupdf 1.28.7` in `.venv` (PDF text checks).
* No working store, historical Scenario B revision, Scenario A data, test-store backup or audit trail was modified (see §5).

## 2. Defect-by-defect resolution

### P0-01 — Viewer could answer clarifications
* Added explicit `answer_clarifications` permission, granted to **Reviewer and Approver** only (composite owner has both); Viewer remains `view` only — `src/sowsprint/workspace/roles.py:44-75`.
* New single Workspace write path `WorkspaceService.answer_clarification(...)`: authenticates the actor, enforces `answer_clarifications` server-side, rejects read-only copies, and records the applied revision — `src/sowsprint/workspace/service.py:132-176`.
* Clarifications page now calls that service method, removes the form entirely for Viewer, and shows a read-only explanation — `demo/pages/7_Clarifications.py:104-116,190-207`.
* Tests: server refusal leaves `status/answer/answered_by` unchanged (`tests/test_phase517_uat_remediation.py::test_viewer_answer_is_refused_and_row_is_unchanged`), reviewer/approver success, browser Viewer no Save form (`tests/test_phase517_uat_remediation_browser.py::test_viewer_is_read_only_and_reviewer_saves_with_provenance`) and the independent UAT browser test.

### P0-02 — Approval allowed at PAUSED / empty / unknown status
* Explicit allow-list is now exactly `{"accepted", "audited"}` — `src/sowsprint/workspace/status.py:56-65`; every other mandatory gate (audit execution PASS, document quality PASS, Candidate Acceptance ACCEPTED, zero active findings, zero open clarifications, current revision/numbering, explicit primary/diagnostic binding, complete diagnostics, whole-trail integrity) is still required.
* `approve()` re-reads the revision and re-evaluates the gate immediately before recording; publication rebuilds the case and evaluates the current gate — `src/sowsprint/workspace/service.py:413-420`; `src/sowsprint/workspace/publication.py:362-400`.
* Updated Phase 5.17 gate test to the strict allow-list; added audited-with-every-mandatory-gate tests, status-change-between-show-and-click tests for paused/rejected/unknown/empty, and publication re-check.
* Independent UAT covers `audited → True` and `rejected/paused/unrecognised_state/"" → False`.

### P0-03 — Refresh lost saved answers
* Refresh now computes a merge plan **before any write**; local answers for matching request ids are carried over with all answer fields (`status`, `answer`, `answered_by`, `answered_at`, `source_revision`, `origin`, `applied_revision`), new source questions still appear, and local-only answered rows are kept — `src/sowsprint/workspace/refresh.py:136-270,588-600`.
* If local and live source both hold different answers for the same request id, refresh raises `WorkspaceRefreshError("clarification answer conflict…")` before touching the target; local copy remains byte-identical. Covered by `tests/test_phase517_uat_remediation.py::test_refresh_conflict_stops_and_keeps_local_copy_intact`.
* Single Workspace write location is documented on `WorkspaceService.answer_clarification`; the page never calls `ClarificationStore.answer` directly.
* Read-only copies: marker file `READ_ONLY_COPY` in a store root or `SOWSPRINT_WORKSPACE_READ_ONLY=1` disables answers server-side; the UI removes Save and points to the working form. Optional loopback working URL via `SOWSPRINT_WORKSPACE_WORKING_URL` — `src/sowsprint/workspace/config.py:41-42,81-91`. Covered by unit + browser tests.
* Independent UAT `test_refresh_preserves_saved_test_answer` passes.

### P1-04 — Wrong audit entry referenced
* `verify_audit_binding` now has backward-compatible legacy resolution for the pre-audit-group `a4edd08` snapshot: primary `0010-audit-14a898e3385500ea`, diagnostics `0012` / `0014`; freeze entries and ambiguous primaries are excluded — `src/sowsprint/workspace/audit_binding.py:288-364,422-466`.
* Legacy resolution is **display only**: `binding_ok` remains false, so approval stays blocked (and the frozen Rev6 is blocked by multiple gates). Current Revision 7 keeps the explicit audit-group/primary binding (0016 primary; 0018/0020 diagnostics).
* Workspace trail detail and publication basis show the primary entry and diagnostics separately — `src/sowsprint/workspace/service.py:250-278`, `demo/pages/6_Run_Approval.py:240-...`.
* Tests: `test_frozen_rev6_primary_audit_is_0010_and_legacy_binding_stays_blocked`, existing `test_primary_selection_is_never_matches_last`, `test_ambiguous_binding_without_explicit_group_is_rejected`, and independent UAT `test_primary_audit_is_bound_to_displayed_revision`.

### P1-05 — Reports truncated findings and mislabelled system reason
* Removed the 200-character slice; exports now carry full descriptions plus clause/location, number and severity — `src/sowsprint/workspace/export.py:317-371`.
* System gate reason moved to `system_status` and printed as **“System status (automated gate — not a human reviewer decision)”**; **“Reviewer decisions recorded”** now contains only actual recorded human decisions (`src/sowsprint/review/report.py:85-115`, `src/sowsprint/workspace/export.py:317-371`).
* Tests: independent UAT full-text checks for PDF and DOCX; `test_review_export_is_untruncated_and_separates_system_from_human`. Existing review-report tests pass.

### P1-06 — Answer lost `source_revision` / `origin`
* `ClarificationStore.answer` now preserves original `source_revision` and `origin` (unless an explicit non-empty value is supplied) and records the applied revision in the new `applied_revision` column, read with `applied_revision_of(request_id)`; the legacy `revision=` keyword remains accepted as an applied-revision alias — `src/sowsprint/review/clarification_workflow.py:43-56,66-98,176-248`. The persisted clarification row's dataclass fields are intentionally unchanged, so the pinned historical Scenario B row hashes remain identical.
* Migration adds `applied_revision` to existing stores on open (a read-only reader is used by the Workspace pages, so merely viewing clarifications does not migrate a working store); Scenario A/B historical rows are not modified. The Workspace service passes the current latest revision as applied revision. Page/service no longer lose provenance.
* Tests: independent UAT `test_answer_keeps_revision_and_origin`; applied-revision and legacy-schema migration tests.

### P1-07 — Revision diff incomplete
* `revision_diff_markdown` now includes leaf-level structured-field diff, appendices/schedules matched by identifier, a separate **Payment and acceptance changes** highlight, and an explicit **Comparison boundaries** section — `src/sowsprint/workspace/export.py:54-215`.
* Frozen Revision 5→6 diff shows Schedule 1 and Schedule 2 changes (`SOWB-13`, `Final Acceptance`, `definition_of_done`), structured fields (`blueprint_version 1.2.0`, `schedule_basis`) and P6 / `payment_schedule` changes. Test: `test_rev5_to_rev6_diff_covers_appendices_structured_fields_and_payment`.

### UX (report pages 2–4)
1. **Next step:** first screen now has the concise headline (frozen Rev6: *“Revision 6. Approval blocked. 5 open questions and 5 findings.”*) and an **Answer 5 questions** button that opens the Clarifications page filtered to this case — `demo/pages/6_Run_Approval.py:130-197,1284-1299`; page 7 reads `?run=` and shows only that case (`demo/pages/7_Clarifications.py:61-79`). On 390 px, questions, findings and the human-decision block come before gate/download sections, and the Full SOW tab is last. Internal revision index/hash/run id moved into a collapsed Technical details expander.
2. **One route / clear separation:** automatic Streamlit sidebar navigation is disabled (`.streamlit/config.toml:23-26`); one grouped sidebar shows the current Scenario B route first and fictional Northwind demo fixtures under a clearly labelled Demo section (`demo/navigation.py:21-58`). Home, Cases and demo Review pages show the current Scenario B case (or a link to it) separately; on the demo Review page the current-case banner precedes the demo selector, and the demo fixture is labelled — `demo/pages/1_Contract_Workspace.py:32-68`, `demo/pages/3_Cases.py:42-87`, `demo/pages/5_Review_Approval.py:49-99`.
3. **Language / context:** translation helper shows clause/appendix names (e.g. “Clause 4 — Fees, Payment Schedule and Currency … Schedule 2 — Commercial Terms”), links the two P6 questions as the same payment milestone, and shows decision mappings for answered questions — `src/sowsprint/workspace/clarification_context.py`; pages 6 and 7. Request ids/hashes are in per-item technical details, not the primary view.

## 3. Tests and browser results

| Check | Result |
| --- | --- |
| `pytest tests/test_uat_workspace_516.py -o addopts="" -q` | **12 passed** (before: 6 passed / 6 failed on `a8e7655`; 3/9 per report at `a4edd08`) |
| New `tests/test_phase517_uat_remediation.py` | 16 passed |
| New `tests/test_phase517_uat_remediation_browser.py` | 5 passed (desktop + 390 px; frozen Rev6, synthetic viewer/reviewer, read-only copy, Cases/Review routes) |
| `tests/test_phase516d_workspace_browser.py` | 16 passed (desktop + 390 px) |
| `tests/test_phase517e_workspace_browser.py` | 9 passed (desktop + 390 px, includes updated Technical details assertion) |
| Targeted units: `test_phase517e_workspace.py`, `test_phase517_workspace_gate.py`, `test_phase516d_workspace.py`, `test_phase515c_workspace_review.py`, `test_phase512b_*`, `test_phase513c_*`, `test_phase515c_workspace_browser.py` | 128 passed |
| Full isolated suite (`pytest tests/ -o addopts="" -q`) | **2158 passed, 36 skipped, 0 failed** |
| `ruff check .` | All checks passed |
| `python scripts/check_private_infra.py` | clean: 1688 tracked files, no Office documents/public addresses, 7 private terms checked |

## 4. Screenshots and running apps

New assets (45 PNGs + 2 secret-free manifests) are under [`docs/fin-509/workspace-5.17-uat/`](workspace-5.17-uat/):

* Real current Rev7 state and existing Phase 5.17E view set: `01-real-current-state-*`, `02…10-*`, `11/12/13-synthetic-*` (synthetic positive/negative, labelled `SYNTHETIC TEST STATE`), `screenshot-manifest.json`.
* New UAT remediation set: `14-real-uat-first-screen-next-step-*`, `15-real-clarifications-filtered-*`, `16-real-cases-current-vs-demo-*`, `17-real-review-demo-labelled-*` (current live Rev7), plus `18-frozen-rev6-uat-first-screen-*`, `19-frozen-rev6-questions-filtered-*`, `18/19` mobile and `20-frozen-rev6-viewer-readonly-clarifications-desktop` (temporary isolated copy of frozen a4edd08 Rev6, explicitly labelled as a UAT fixture, not current live); manifest `screenshot-manifest-ux.json`.

Key images:

* ![Frozen Rev6 first screen](workspace-5.17-uat/18-frozen-rev6-uat-first-screen-desktop.png)
* ![Frozen Rev6 filtered questions (390 px)](workspace-5.17-uat/19-frozen-rev6-questions-filtered-mobile.png)
* ![Real current Rev7 first screen](workspace-5.17-uat/14-real-uat-first-screen-next-step-desktop.png)
* ![Cases current vs demo](workspace-5.17-uat/16-real-cases-current-vs-demo-desktop.png)

Running loopback apps (restarted after code changes):

* Real contour: `http://127.0.0.1:8517` — PID **1665199** (`data/workspace-5.16d/real`).
* Synthetic contour: `http://127.0.0.1:8518` — PID **1665200** (`data/workspace-5.16d/synthetic`).

Both bind only to `127.0.0.1`. The screenshot scripts, tests and app launches never print passwords or tokens; no VPS address is included in this report or in the manifests.

## 5. Isolation proof

* Hashed the protected working stores and audit trails (Scenario A stores, `data/scenario_b_live/**`, `data/workspace-5.16d/**`, `data/workspace-5.15c/**`; 897 entries before/after): **895 of 897 bytes-identical** — every database, clarification, decision/provisioning ledger and audit-trail file is unchanged. The only two changed files are `data/workspace-5.16d/{real,synthetic}/runtime.json`, which record the requested app restart PIDs/URLs (metadata only, no store content). The real Workspace refresh-copy clarification/review ledgers were restored byte-identically after the screenshot run; the Clarifications page now reads through a read-only reader so it cannot migrate a store merely by being viewed.
* No test or screenshot touched `data/runs.db`, `data/clarifications.db`, `data/scenario_b_live/**` or a test-store backup; UAT tests and new browser fixtures operate on `tmp_path` / temporary directories.
* The frozen fixture is read-only input; UAT and new browser tests copy it to `tmp_path` or a temporary server root. UAT tests write only to `tmp_path`; the new screenshot script's frozen Rev6 server uses a `TemporaryDirectory`.
* The independent UAT test was run without xfail/skip; Python `pymupdf 1.28.7` is installed via `requirements-dev.txt`.
* No commit, paid LLM call, external write, approval, publication, provisioning, Jira/Notion, Film, verifier or customer contact was performed.

## 6. Final verification

* `ruff check .`: **All checks passed**.
* `python scripts/check_private_infra.py`: **clean** (1688 tracked files; no Office documents, no public addresses; 7 private terms checked).
* Full isolated pytest suite (`.venv/bin/python -m pytest tests/ -o addopts="" -q`): **2158 passed, 36 skipped, 0 failed** (1011 s; one pre-existing Qdrant client warning, no test failure).
* Independent UAT: **12/12 passed after the final read-only-page change** (unit + browser).

## 7. Remaining gaps / owner actions

* **Commit:** all changes remain uncommitted for the lead to review and commit (including the 181-file fixture, new tests, scripts, screenshots and this report).
* **Independent re-acceptance:** the independent UAT rerun should use the frozen fixture path; the live Scenario B store is now Revision 7 (0 open clarifications, 1 active finding), so the exact 5-question/5-finding Rev6 capture is the labelled frozen fixture.
* **Deployment:** read-only clarification copies require an operator-created `READ_ONLY_COPY` marker (or `SOWSPRINT_WORKSPACE_READ_ONLY=1`); optionally set `SOWSPRINT_WORKSPACE_WORKING_URL` to a loopback working form. Without the marker the real isolated copy is writable for local answers and preserves them across refresh.
* **Residual risk:** role enforcement continues to rely on the authenticated local account's role claim (existing architecture); no alternate write path into clarification answers was added, but a future direct store caller outside `WorkspaceService` would bypass the UI permission check (the store remains the low-level persistence API used by the pipeline).
* No P0/P1 defect from this UAT is known unresolved.
