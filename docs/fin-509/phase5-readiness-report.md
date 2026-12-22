# Phase 5 Readiness Report — AI-REPAIR-01 engineering remediation and controlled replay

Date: 2026-12-22. Main baseline: `ecc582c` (replay runner), full suite **1632 passed, 36 skipped**; ruff clean; docs and
public-artifact checks pass. **AI-REPAIR-01 is not accepted**; issue #311 stays open. No live generation or replay was
run in Phase 5; **$17.23** of the approved $24 budget remains untouched.

## 1. Models and budget

Baseline configuration (unchanged): Triage Claude Haiku 5.5; Architect Claude Sonnet 5.5; Legal Claude Sonnet 5.5;
Critic GPT-6.1 Terra; Tools Claude Sonnet 5.5. Opus 5.5 remains available only for the controlled replay/comparison
via `SOWSPRINT_LEGAL_MODEL`. No live generation is authorised; the remaining **$17.23** is preserved.

## 2. Candidate Acceptance fixes

| Requirement | State | Evidence |
|---|---|---|
| Explicit parent link (revision, digest, audit ID) per candidate | done | `RevisionRecord.parent_number`, `parent_audit_id`, `parent_digest`; schema + migration + upsert protection (#395) |
| Comparison against the effective working revision | done | `_working_parent` selects the latest non-rejected revision with a document; used by in-cycle and approval-time acceptance (#395) |
| Rejected candidate kept in history, excluded from the working base | done | rejected rows remain; `_working_parent` skips them; rejection returns the last accepted document as the repair base (#391, #395) |
| Consistent document/critique/repair context on rejection | done | in-cycle rejection returns the accepted parent document while the candidate's findings stay the audit of record; approval refuses the rejected candidate (#390, #391, #395) |
| Advisory → blocking is a regression | done | escalation counted in `new_blockers`; tests in attached suite and own tests (#395) |
| Approval recheck uses the same logic | done | `_record_candidate_acceptance` uses `_working_parent` and tracking; rejected candidate cannot be approved (#376, #395) |
| Six attached regression tests | **6 passed unchanged** | `tests/test_phase4_revision_lineage.py` verbatim; `_working_parent` made module-level for the lightweight test node (#396) |
| Rejected → Rejected → Accepted and Rejected → Rejected → Rejected, including restart | done | sequence + restart test with the real store (#397) |
| Mock-version of the run log | full suite green | 1632 passed |

Remaining niche gap: in the `Rejected → Rejected → Rejected` path where the critic limit stops further repair, the
graph keeps the last candidate's critique with the parent working document for the blocked approval; the candidate is
never approvable and its status/reason stay in history. This is recorded, not hidden.

## 3. Unified finding tracking

`select_revision` and the automatic in-cycle/approval acceptance now use the same `evaluate_candidate(...,
use_tracking=True)` rules (#399): reworded, renumbered or moved defects are never counted as removed; persisting
blockers are not new; advisory→blocking escalation is a regression; `Uncertain`/`Requires clarification` are not
treated as resolved. Manual revise keeps its own audit path (`manual_revision`) and three `test_revision` scenarios
were adapted to the Phase 5 semantics.

## 4. Run C / Run D analysis

Published in [phase5-run-cd-findings-analysis.md](phase5-run-cd-findings-analysis.md) (#398): every remaining Run C
finding and every Run D new blocking finding with severity/category, clauses, critic text, persistence/new status,
repair attempted, re-audit result and cause; clarification triggers listed; **§13.1/§19.1** checked separately
(aggregated-data and incident-response requirements are represented, both critics raise findings; the blocking §19.1
gap is missing commercial terms → clarification, not invention). Finding: critic locations cite `13.1`/`19.1` while
saved documents have clauses `13`/`19` — a location/numeration mismatch that affects both replay arms equally and must
be fixed before the next live run (open, not blocking the replay decision).

## 5. Controlled replay of saved Run B

Prepared in [phase5-replay-readiness.md](phase5-replay-readiness.md) (#400) and implemented:
`scripts/replay_run_b.py` with frozen inputs in `docs/fin-509/replay-run-b-inputs.json` (#401):
* frozen inputs from `run-20c8c8f229f8`: revision 1 document, revision 1 critic findings, blueprint, scope, evidence
  and a single identical instruction; SHA-256 per input, verified by `--check` without any model call;
* arms: Legal **Claude Sonnet 5.5** and **Claude Opus 5.5**, Critic **GPT-6.1 Terra**; both read the same frozen dict;
* exactly one structured repair cycle (with at most one bounded retry) and one fresh critic audit per arm;
* `--run` is gated by `require_dry_run` (`--experiment`) and records actual models/providers; no approval,
  publication, provisioning or external write; offline/mock abort;
* cost estimate from the Run B anchor ($2.9004): Sonnet arm $0.7–1.2, Opus arm $1.5–3.5, total **$2.2–4.7**; proposed
  caps **$2.00 / $3.50 / total ≤ $5.50** inside the remaining $17.23.
**Status: ready to request the separate live-replay permission.** The live path has not been executed; its first
execution is the replay itself under the caps. The dry-run guard refuses to start without confirmed dry-run.

## 6. Open items

1. **Owner permission for the live replay** (Sonnet 5.5 vs Opus 5.5 on the frozen Run B document; caps $2.00 / $3.50 /
   $5.50).
2. **Clarification Questions wiring into the automatic cycle**: classification and question builder exist
   (`review/clarification.py`, #385); the cycle still reports human-category findings through the audit and the
   Run C/D analysis rather than launching a Clarification Questions round. This is the main remaining engineering gap
   before a new full live generation (not required for the replay, which runs one repair + one audit).
3. **Critic location/numeration** (`13.1`/`19.1` vs `13`/`19`): fix prompt/numbering before a new full live run.
4. Rejected → Rejected → Rejected graph-level critique/working-document pairing (niche; candidate never approvable).
5. **P0 closeout** — actions required from the owner: rotate the provider/integration keys that appeared in the
   published configuration dump (OpenAI, Anthropic, Groq, Gemini, Cohere, Qdrant, Whisper, Jira, Notion); request
   GitHub Support to purge old `refs/pull/*` objects and caches after the history rewrite; recreate the four
   Dependabot PRs. Already done: current-tree scrub, allow-list export, CI artifact scan, history rewrite with
   verification, dry-run guard, report/metadata reconciliation, 6 attached regression tests in CI.
6. Independent Workspace tasks #299/#300/#301/#302/#271 continue in parallel; P1/P2 of prior phases remain historical
   evidence. Film V3, publication and real provisioning remain blocked; thresholds and critic rules unchanged;
   independent verifier **FAIL 0.643** unchanged.

## Readiness verdict

* **Replay (one repair + one fresh audit on the frozen Run B document): READY**, pending owner permission and caps.
* **New full live generation: NOT READY** until clarification wiring, critic location/numbering, the niche
  R→R→R pairing and owner P0 actions are closed.
* AI-REPAIR-01 remains **not accepted**; #311 open.
