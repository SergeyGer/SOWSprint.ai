# Phase 5.1 Readiness Report — engineering completion before controlled replay

Date: 2026-12-23. Main baseline: `0ed5524`; full suite **1657 passed, 36 skipped**; ruff, docs and public-artifact
checks clean. **AI-REPAIR-01 is not accepted**; #311 open. **No live call** was made in Phase 5.1. Remaining budget
**$17.23** of the approved $24 is untouched; the replay budget **$2.00 (Sonnet 5.5) / $3.50 (Opus 5.5) / total
$5.50** is reserved and requires separate owner permission.

## 1. P0.1 — deterministic conformance false positive

`check_blueprint_conformance` now distinguishes obligations from explicit exclusions at sentence level, for any
milestone number: "There is no M5", "M5 is excluded", "limited to M1–M4" are not obligations; "Delivery ends at M5"
and a payment triggered by "Acceptance of M5" remain findings even beside an exclusion clause. The frozen Run B
document (M5 excluded in the clause and in `change_control`) raises no blocker; historical audit reports were not
modified; no demo-specific rule was added. Attached `MilestoneScope` 5/5; existing conformance tests green (#403).

## 2. P0.2 — replay runner controls

`scripts/replay_run_b.py` hardened against the attached 14 controls:
* frozen-input SHA-256 verified **before any provider call**; `--experiment` mandatory;
* per-arm caps $2.00 / $3.50 bound to the ledgers **before the first call**, total cap $5.50 checked;
* actual Legal/Critic models and providers confirmed; offline/mock fallback or unexpected model → arm `invalid` and
  non-zero exit; no success without a complete, non-degraded fresh audit;
* a valid first-attempt candidate survives an unproductive bounded retry;
* cost, calls, tokens, models, providers, reasons, `fatal_reasons`, `within_budget` recorded for valid, invalid and
  incomplete arms; results written even without a candidate;
* no approval/publication/provisioning path; dry-run guard enforced.

**Attached tests:** `tests/test_phase5_replay_controls.py` verbatim — **14 passed** (was 3 PASS / 11 FAIL); the Phase 4
attached lineage file remains **6 passed**.

## 3. P1.2 — revision and finding consistency

* **Run C/D re-count with unified tracking** (#404): Run C final findings Persisting 2 / Uncertain 2 / New 2, Resolved 4;
  Run D final findings Requires clarification 2 / Uncertain 2 / New 5, Resolved 6, Uncertain 1. The missing Schedule A
  is **Uncertain** (same defect, initial `5.4, 19.1 and Schedule A` vs final `5.4 and 19.1`) — the old key-difference
  double-count is removed; the recount is authoritative.
* **Section/subsection alignment** (#405): sub-clause references (`13.1`, `19.1`, ranges, party suffixes) normalise to
  the existing top-level clause when its base exists; unknown references stay visible; new findings are normalised in
  the critic.
* **Rejected → Rejected → Rejected** at full-graph level (#406): three candidates rejected against the working base,
  each keeps a unique revision number, status, reason and explicit parent link (`parent_number`, `parent_digest`,
  `parent_audit_id`); approval-time acceptance and reconciliation now preserve/persist the parent link (real defect
  found and fixed); after `ScopingSession.restore` the history and working base survive.
* **Single tracking mechanism** for manual `select_revision`/`revise` and automatic in-cycle/approval acceptance
  (#399); advisory→blocking escalation is a regression; rejected candidates are never the repair base (#391, #397).

## 4. P1.1 — clarification workflow through the Workspace

* `review/clarification_workflow.py`: persisted questions per human-category finding (clause, reason, question,
  finding key), verbatim customer answers, empty answers refused, open questions stop automatic repair of the affected
  condition, addendum of customer answers, `requirements_with_clarifications` (addendum appended to scope constraints).
* Critic raises questions from audit findings and clears the automatic repair target while a question is open;
  `pending_questions` is exposed in graph state. Approval fails closed while any question is unanswered
  (`approval.clarification_open`); answering unblocks it; a broken clarification store also blocks approval.
* Workspace page `demo/pages/7_Clarifications.py` (sidebar): open questions with clause/reason, answer form, saved
  verbatim, answered addendum and the explicit next step.
* **Demonstration** (`docs/fin-509/phase5.1-clarification-demo.md`, offline mock, no live call): finding needing
  customer data → question → repair stopped + approval blocked → verbatim answer → addendum in requirements → new
  revision via the normal revision path → re-audit attempted. **Limitation stated in the transcript:** the mock
  re-audit carries no verdict, so Candidate Acceptance records `no complete fresh audit`, keeps the previous revision
  current and approval stays blocked; a verdict-bearing fresh audit is exercised by the live runs/replay, not by this
  offline demo. No commercial term was invented at any point.

## 5. P1.3 — security and parallel work

Owner action checklist: [phase5.1-owner-action-checklist.md](phase5.1-owner-action-checklist.md) (key rotation for
OpenAI/Anthropic/Groq/Gemini/Cohere/Qdrant/Whisper/Jira/Notion and local auth hashes/API keys; GitHub Support purge of
old PR refs/caches; Dependabot PR recreation; ruleset check). Incident report draft:
[../security/p0-incident-report.md](../security/p0-incident-report.md). None of these owner actions was performed by
the agent. Independent Workspace tasks #299/#300/#301/#302/#271 remain open and continue in parallel; not claimed done.

## 6. Budget confirmation

| Item | Limit | Spent | Remaining |
|---|---|---|---|
| Approved total (Phase 3/4/5) | $24.00 | $6.767455 (Run C+D) | **$17.232545** |
| Replay — Legal Sonnet 5.5 arm | $2.00 | $0 | reserved |
| Replay — Legal Opus 5.5 arm | $3.50 | $0 | reserved |
| Replay total | $5.50 | $0 | reserved |

The replay runner binds each arm cap to its ledger before the first call, records the ledgers' budget and rejects an
arm whose spend or ledger budget violates the cap; total spend is checked against $5.50. The estimate remains
$2.2–4.7 from the Run B anchor ($2.9004).

## 7. Readiness verdict and remaining items

* **Controlled replay (one repair cycle + one fresh audit on the frozen Run B document, Sonnet 5.5 vs Opus 5.5,
  dry-run): READY** — all 14 attached controls and the 6 lineage controls pass; frozen inputs verified; caps bound;
  **awaiting separate owner permission** and the reserved $5.50.
* **New full live generation: NOT READY by default** — requires a new owner decision; remaining non-blocking gaps:
  verdict-bearing fresh audit in the offline clarification demo (live path has it), owner P0 actions, independent
  Workspace tasks.
* Thresholds and critic rules unchanged; independent verifier **FAIL 0.643** unchanged; Film V3, publication and real
  provisioning remain blocked.
