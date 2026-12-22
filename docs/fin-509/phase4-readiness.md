# Phase 4 readiness report and Run C / Run D cost estimate

Status: **READY — Run C launched under the approved $24 budget.** P0 is done except owner-side actions (external key
rotation, GitHub Support purge, Dependabot PRs, incident report). P1 is complete for the automatic correction cycle:
Candidate Acceptance runs immediately after every fresh audit, a rejected candidate is never the basis of the next
repair, and an improving intermediate with remaining blockers may become current while approval stays blocked. The
manual revision path still uses the historical key comparison (tracked follow-up; it does not participate in the
automatic experiment).

## P0 — security and execution safety

| Item | State |
|---|---|
| Publish-scrubbing, allow-list export, CI artifact scan | done (#370) |
| Git history rewrite, force-push with owner approval, local sync | done (`8b08e8d` rewrite; 0 leaked attempt JSONs in history; runs-table count 0) |
| Dry-run discrepancy (`dry_run_integrations: false` in both P2 metadata) | diagnosed and reconciled (#380): runs were live-configured; report corrected; zero external writes (`integrations=0`, approval never passed) |
| Mandatory dry-run guard for experiments | `require_dry_run`; `--experiment` refuses live integration mode; records `integrations_mode`, `dry_run_confirmed` (#380) |
| External key rotation | **owner action, pending** |
| GitHub Support purge of PR refs/cache; recreate Dependabot PRs | **pending** |
| Incident report | pending |

## P1 — engineering

| Item | State |
|---|---|
| Structured Repair Recovery (per-edit validation; malformed element to bounded retry; no full regeneration for one bad edit) | done (#382) |
| Reliable Finding Tracking (Resolved / Persisting / Partially resolved / Reintroduced / New / Requires clarification / Uncertain; similarity calibrated) | done (#383, #386) |
| Human-in-the-loop clarification (5 categories, clarification questions for missing commercial/organisational data and customer contradictions, no invented terms) | done (#385) |
| Tracking-based automatic Candidate Acceptance at approval time | done (#387) |
| Run B diagnostic report (saved artifacts only) | done (#381) |
| Candidate Acceptance inside the correction cycle after every fresh audit | **done** (#389, #390): decision recorded in the critic immediately after the audit; rejected candidate non-approvable; digest reconciliation covers accepted/rejected; manual revisions keep select_revision |
| Rejected candidate never the basis of the next repair | **done** (#391): the critic returns the last accepted revision's document as the next repair base; test covers a new-blocker rejection |
| Improving intermediate with remaining blockers accepted while approval blocked | **done** (#389) |
| Manual revision path on tracking | **open follow-up** (three mock scenarios rely on key comparison; not part of the automatic experiment) |
| `SOWSPRINT_LEGAL_MODEL` (per-node Legal override) | done (#384) |

## Run C / Run D design check

| Parameter | Run C | Run D |
|---|---|---|
| Triage | Claude Haiku 5.5 | Claude Haiku 5.5 |
| Architect | Claude Sonnet 5.5 | Claude Sonnet 5.5 |
| Legal | Claude Sonnet 5.5 | **Claude Opus 5.5** (`SOWSPRINT_LEGAL_MODEL`) |
| Critic | GPT-6.1 Terra | GPT-6.1 Terra |
| Max automatic repairs / audits | 3 / 4 | 3 / 4 |
| Integrations | dry-run (guard enforced) | dry-run (guard enforced) |
| Brief / answers / corpus / retrieval / audit rules | identical | identical |
| Code version | same commit for both | same commit for both |

Both runs must also replay one saved Run B draft with the same critic findings under the respective Legal model for a
controlled repair-quality comparison.

## Cost estimate

Observed full costs (cumulative ledger, all calls):
* Run A (Haiku reasoning, critic Terra): **$0.2505** (17 calls, 4 audits).
* Run B (Sonnet reasoning, critic Terra): **$2.9004** (19 calls, 4 audits, one full regeneration).

Run C matches Run B's slow-tier composition (Architect + Legal on Sonnet 5.5, Triage on Haiku, critic Terra), so the
expected cost is **$2.5–3.5** (Run B + the bounded retry/citation calls now part of the loop).

Run D adds Opus 5.5 for Legal only. Legal calls in Run B were the dominant non-critic share; assuming Opus is roughly
4–6× the Sonnet rate, the Legal share grows accordingly, giving **$6–12** for the run. Opus pricing is not in the local
price book, so the estimate is a range, not a quote; the session budget cap will be set to the run allocation and the
cumulative ledger will record the actual figure.

Total expected: **$9–15.5**, within the approved **$24** (headroom ~$8.5–15). The replay of the saved Run B draft is
bounded by the same caps and adds at most one repair cycle per model; its cost is included in the upper bound above.

## Pre-launch gates

1. ~~In-cycle Candidate Acceptance implemented and full suite green~~ — done: **1620 passed, 36 skipped**; manual
   tracking follow-up scoped as non-blocking for the automatic experiment.
2. Dry-run preflight: `--experiment` with `require_dry_run`; `integrations_mode == "dry_run"` recorded in metadata;
   any offline/mock node aborts the run (exit 3).
3. Same commit for C and D; same brief v2; same clarification answers; same corpus/retrieval/audit rules.
4. Session caps: **Run C $4.00, Run D $14.00** (sum $18.00 ≤ $24.00); expected spend $9–15.5, budgets enforced by the
   session ledger; the guard aborts at the cap.
5. Actual models/providers per node recorded; no silent fallback accepted.
6. No approval/publication/provisioning without separate human decision; Film V3 remains blocked; verifier FAIL 0.643
   unchanged.
