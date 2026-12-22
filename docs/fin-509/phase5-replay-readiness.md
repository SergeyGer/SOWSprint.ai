# Phase 5 — controlled replay of saved Run B: protocol, readiness and cost estimate

Status: **preparation only — NOT READY for a live replay.** No live call has been made for the replay; the remaining
$17.23 of the approved budget is untouched. A separate live-replay permission is required after engineering acceptance.

## What is replayed

The saved Phase 3 **Run B** (`run-20c8c8f229f8`, Legal Claude Sonnet 5.5, Critic GPT-6.1 Terra) is the frozen source:

| Input | Source | Frozen rule |
|---|---|---|
| Initial document | revision 1 document of `run-20c8c8f229f8` in `data/runs.db` | identical bytes for both arms |
| Blueprint | saved run state (`data/checkpoints.db`); if unavailable, the blueprint hash recorded in the revision plan hash is checked against the rerun | must be identical for both arms; otherwise the replay aborts |
| Critic findings | revision 1 `audit_report` of the same run | passed verbatim as `critique` (the exact finding texts and severities) |
| Evidence | deterministic retrieval for the saved scope/blueprint/jurisdiction with the same corpus and retrieval settings | same retrieval parameters for both arms; retrieval is deterministic and is not an LLM call |
| Repair instructions | the same minimal instruction: address the supplied findings with targeted edits, no full regeneration unless a justified structural rework is required | identical text for both arms |

## Arms

| | Arm 1 (reference) | Arm 2 (comparison) |
|---|---|---|
| Legal / repair model | Claude Sonnet 5.5 (`SOWPRINT_LEGAL_MODEL=claude-sonnet-5-5`) | Claude Opus 5.5 (`SOWSPRINT_LEGAL_MODEL=claude-opus-5-5`) |
| Triage / Architect / Tools | not used in the replay (one repair cycle, one audit) | same |
| Critic | GPT-6.1 Terra | GPT-6.1 Terra |
| Repair cycles | exactly 1 | exactly 1 |
| Fresh audits | exactly 1 | exactly 1 |
| Integrations | dry-run only (`--experiment`, `require_dry_run`; `integrations_mode=dry_run`) | same |
| Approval / publication | never requested; approval blocked; no provisioning | same |

Both arms must receive **identical** initial document, blueprint, findings, evidence and instructions; the runner
records SHA-256 of each input and aborts on any mismatch. No approval, no publication, no external write. The runner
records actual models/providers per node and fails if any node uses offline/mock or a model other than the configured
arm model.

## Work still required before the live replay (engineering acceptance)

1. `scripts/replay_run_b.py` (or equivalent): load the frozen inputs, run exactly one Legal repair + one fresh critic
   audit per arm with the same evidence and instructions, record SHA-256 of all inputs, actual models, tokens, cost,
   findings before/after, applied/rejected edits and citations; dry-run guard enforced; no approval path.
2. Deterministic tests: identical inputs hash for both arms; exactly one repair and one audit; offline/mock abort;
   dry-run confirmation; no approval/publication; cost/token recording.
3. Confirm the saved blueprint is readable from the checkpoint; otherwise freeze the blueprint JSON into
   `docs/fin-509/replay-run-b-blueprint.json` from the saved run before running (a read-only extraction, no LLM call).
4. Critic location/numeration mismatch (`13.1`/`19.1` vs clauses `13`/`19`) resolved or explicitly accepted for the
   replay comparison (it affects both arms equally and is reported, not silently ignored).
5. P0 closeout and Phase 5 Readiness Report.

## Cost estimate (no live call yet)

Anchor: full Phase 3 Run B cost **$2.9004** for 4 audits + 3 repair cycles + tools.

One replay arm = one repair cycle (structured-policy proposal + up to one citation-repair proposal + up to one bounded
retry) and one critic audit:
* Sonnet arm: roughly one quarter to one third of Run B → **$0.7–1.2**;
* Opus arm: Legal is the dominant call; Opus at ~4–6× the Sonnet rate → **$1.5–3.5**;
* evidence retrieval and tool planning are not part of the replay; no tools/approval calls.

Total estimate **$2.2–4.7**, proposed hard caps **Sonnet arm $2.00, Opus arm $3.50, replay total ≤ $5.50**, well inside
the remaining **$17.23**. The session ledger enforces the caps and records the actual figure; if a cap is reached the
arm stops and is reported as incomplete.

## Preconditions for the live replay permission

- Engineering items above done and the full suite green; dry-run guard (`--experiment`, `require_dry_run`) confirmed.
- Owner approves the live replay and the caps ($2.00 / $3.50 / total $5.50) from the remaining $17.23.
- Changes from the frozen source are forbidden: same corpus, retrieval settings, jurisdiction and audit rules; critic
  rules and thresholds unchanged; no approval/publication/provisioning; Film V3 remains blocked; verifier FAIL 0.643
  unchanged.
