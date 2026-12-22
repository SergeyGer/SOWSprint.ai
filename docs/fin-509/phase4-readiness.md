# Phase 4 readiness report and Run C / Run D cost estimate

Status: **NOT READY to launch Run C / Run D yet** — P0 is done except owner-side actions; P1 is mostly done, with
Candidate Acceptance *inside* the correction cycle still open. Budget approved: **$24 total** (double the $12
guideline); untouched so far.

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
| **Candidate Acceptance inside the correction cycle after every fresh audit** (last accepted revision kept; rejected candidate never the basis of the next repair; improved intermediate with remaining blockers may be accepted while approval stays blocked; passed audit with advisory findings goes to human review) | **open** — critic-time evaluation attempt reverted; three `test_revision` tests must first be adapted to Phase 4 semantics (a reworded grounding defect is no longer "removed", so the mock candidate is rejected and the parent stays current) |
| Manual revision path on tracking | **open** (three tests depend on the historical key comparison) |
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

## Pre-launch gates (all must hold before Run C starts)

1. In-cycle Candidate Acceptance implemented and full suite green; manual tracking follow-up resolved or explicitly
   scoped; `test_revision` adapted to Phase 4 semantics.
2. Dry-run preflight: `--experiment` with `require_dry_run`; `integrations_mode == "dry_run"` recorded in metadata;
   any offline/mock node aborts the run (exit 3).
3. Same commit for C and D; same brief v2; same clarification answers; same corpus/retrieval/audit rules.
4. Session caps: Run C $2.50–3.50, Run D $7.50–12.00 (sum ≤ $24); budgets enforced by the session ledger.
5. Actual models/providers per node recorded; no silent fallback accepted.
6. No approval/publication/provisioning without separate human decision; Film V3 remains blocked; verifier FAIL 0.643
   unchanged.
