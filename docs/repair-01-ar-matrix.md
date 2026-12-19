# AI-REPAIR-01 — AR-01…AR-18 evidence matrix (#323)

Statuses use PASS (observed passing assertions), PARTIAL (some required assertions covered), NOT RUN (not yet written/executed). Only observed passing assertions count. Run: `.venv/bin/python -m pytest tests/ -o addopts="" -q` (deterministic suite) — current full result: **1563 passed, 36 skipped**.

| ID | Requirement | Status | Evidence / gap |
| :-- | :-- | :-- | :-- |
| AR-01 | Initial audit passes -> no correction; one assessment linked | PASS | `tests/test_repair_ar.py::test_ar01_a_passing_initial_audit_requests_no_correction_and_no_edit`; `test_repair_requests.py::test_a_passing_audit_never_requests_a_correction` |
| AR-02 | Critic finds SOW defect -> Legal receives parent draft, report, remediation, evidence | PASS | builder: `test_legal_repair_request_carries_the_critique_and_the_previous_draft`; node: `test_agents_graph.py::TestSelfCorrection::test_the_legal_repair_call_receives_the_critique_and_the_previous_draft` |
| AR-03 | Critic finds plan defect -> Architect receives previous plan + instructions; the next SOW uses the corrected plan | PASS | builder: `test_architect_repair_request_carries_the_previous_plan_and_instructions`; node-level capture: `test_agents_graph.py::TestArchitectRepairCapture` (first Architect call has no `previous_plan`; the repair call carries `previous_plan` and the instructions) |
| AR-04 | Apply Scenario A correction | PASS | `test_repair_ar.py::test_ar04_a_structured_edit_removes_the_m5_defect_without_touching_other_clauses` (verify + conformance clean + Candidate Acceptance) |
| AR-05 | Candidate introduces a new blocker | PASS | `test_repair_ar.py::test_ar05_a_candidate_that_adds_a_new_blocker_is_rejected_and_the_parent_stays`; unit `test_candidate_acceptance.py` |
| AR-06 | Model edits a locked clause | PASS | refusal in `test_targeted_repair.py::test_a_locked_clause_cannot_be_edited`; node-level `test_agents_graph.py::TestLockedClauseInAutomaticRepair`: a scripted Legal candidate appends TAMPERED text and sets revision 99, the node restores the locked clause verbatim and the candidate becomes parent+1 |
| AR-07 | Unchanged content stops after first unchanged response | PASS | unit `test_repair_requests.py::test_unchanged_candidate_stops_after_the_first_response`; end-to-end `test_agents_graph.py::TestProgressStoppingEndToEnd::test_ar07_...` (2 critic calls, same digest) |
| AR-08 | Alternating A -> B -> A stops | PASS | unit `test_an_a_b_a_cycle_is_detected`; end-to-end `test_ar08_...` (3 critic calls, history A, B, A) |
| AR-09 | Limits 0, 1, 3 -> at most 1, 2, 4 assessments | PASS | `test_retry_limits_allow_at_most_0_1_and_3_corrections`; `test_repair_loop_is_bounded`; live session limit in #313 |
| AR-10 | Session budget exhausted during repair | PASS | `test_agents_graph.py::TestBudgetStopDuringRepair`: the repair call raises `BudgetExceededError`; the run ends `budget_exceeded`, the initial failed audit is the only critic call, no approval, no external writes, the last usable draft and report are kept |
| AR-11 | Edited passing draft fails audit; exception/empty/invalid/degraded fallback cannot inherit a pass | PASS | `test_revision.py::TestFailedReauditCannotInheritAPass` (exception, missing critique, degraded, empty/summaryless report); fresh report required in `revise()` |
| AR-12 | Missing commercial or scope decision -> clarification with the disputed field identified; no invented term, no locked-clause change | PASS | `test_agents_graph.py::TestMissingCommercialDecision`: a brief without a budget stops at clarification, asks a question naming the budget/price/cost field and drafts nothing; repair can only run after the scope passed this gate |
| AR-13 | Required source absent/incompatible -> no fabricated citation; failed retrieval not silently reused | PARTIAL | grounding checks and citation verification exist and run before the verdict (#327); repair-specific missing-source scenario NOT RUN |
| AR-14 | Edit of approved document/plan/destination invalidates stale approval and confirmation; second tab rejected | PASS | `test_review_workflow.py` (revision-bound approval, stale approval, changed content), `test_provisioning_confirmation.py` (stale confirmation), `test_release_2_1_blockers.py::test_a_stale_button_cannot_approve_a_changed_version` |
| AR-15 | Restart after a correction resumes from the corrected document with correct target/limits; replay avoids duplicate revisions | PASS | `test_revision.py::TestRestartAfterACorrection`: a restored session reads the corrected revision and its critique, the next revision is N+1, the earlier revision keeps its digest; persistence/no-overwrite from #314/#319 |
| AR-16 | Repair cycle passes fresh audit -> stop at human review; no synthetic decision/approval; zero writes | PASS | `test_agents_graph.py::TestRepairPassStopsAtHumanReview`: one failed audit, one fresh passing assessment of the repaired candidate, run stops at `awaiting_approval`; no `approved` in state, no approval in the Workspace ledger, no integrations, plan prepared for the human |
| AR-17 | Human approval missing/stale blocks publication through Workspace, legacy Chainlit, scripts | PASS | `test_review_workflow.py`, `test_sow_review.py` (legacy cannot bypass, stale revision), `test_provisioning_resume`/`test_release_2_1_blockers` (publication decision required); Workspace UI disabled state in `test_workspace_pages.py` |
| AR-18 | Approval without current confirmation blocks integrations; confirmation must match revision/destinations | PASS | `test_release_2_1_blockers.py::test_live_provisioning_needs_the_explicit_confirmation`; `test_provisioning_confirmation.py`; `test_workspace_pages.py` full loop (approval -> separate confirmation) |

## Summary

* **PASS:** AR-01, AR-02, AR-03, AR-04, AR-05, AR-06, AR-07, AR-08, AR-09, AR-10, AR-11, AR-12, AR-14, AR-15, AR-16, AR-17, AR-18 (17)
* **PARTIAL:** AR-13 (1)
* **NOT RUN:** none (0)

The live-testing admission criterion is **18 of 18 PASS**; the deterministic implementation is not yet at that gate. Next: the partial/not-run items and the wiring of Targeted Clause Repair + Candidate Acceptance + revision history (#322, #325, #326, #324) into the cycle.
