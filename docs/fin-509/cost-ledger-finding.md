# Cost ledger gap — finding and remediation (AI-REPAIR-01 readiness)

## Observation

* `run-6521f215cc54` and `run-7e0941225880` each have a `run_report.json` whose `cost` shows **one critic call**
  (`$0.0349` and `$0.0422`); `run-8edd9ef439d9` has no `run_report.json`.
* The live logs of attempts 1 and 2 show Legal/Architect calls and, in attempt 2, a second critic assessment.
* The AgentNodes, ScopingSession and telemetry tracker share one `session_id`; `AnthropicClient` inherits
  `BaseLLMClient` and its calls go through `tracker.record_call`.

## Likely cause (evidence-based)

The cost ledger is **in-process** (`telemetry.tracker._LEDGERS` keyed by session id). `run_report.json` is rendered
from the current process ledger. The revision scripts (`scripts/revision_audit.py`) restore a run in a **new
process**, make their own audit calls and render artefacts again — overwriting `run_report.json` with the cost of
the restored process only (one critic call). The original attempt cost was never persisted anywhere.

This matches the file timestamps and the single-call cost entries, and it means every cost figure in the saved
reports is a **lower bound from a single process**, not the run's total spend.

## Remediation

1. Persist the cumulative session ledger with the run (e.g. a `cost` column / ledger snapshot table written on every
   `record_call` or at each node boundary), so a restored process continues the same spend total.
2. Make the export merge persisted cost with the current process ledger instead of replacing it.
3. Recompute the estimate for one controlled live run from the persisted total; until then keep the readiness report's
   range and the existing `$2.50` session cap as the only hard ceiling.

## Status

Open item under #328/#311 readiness; no live budget is requested while this and the structured-repair wiring remain
open.
