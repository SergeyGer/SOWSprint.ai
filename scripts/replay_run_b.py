#!/usr/bin/env python3
"""Controlled replay of the saved Phase 3 Run B draft (Phase 5 / 5.1).

Frozen inputs come from the saved run: revision 1 document and audit findings (`data/runs.db`) plus blueprint, scope
and evidence from the run checkpoint. Both arms receive byte-identical inputs, verified by SHA-256 immediately before
any provider call. One structured repair cycle (with at most one bounded retry) and one fresh critic audit per arm;
dry-run confirmed; individual and total caps bound to the ledgers before the first call; no approval, publication or
provisioning. The live path requires `--experiment` and never reports success without valid provenance and a complete
fresh audit.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sqlite3

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE_RUN = "run-20c8c8f229f8"  # Phase 3 Run B (Legal Sonnet 5.5, Critic GPT-6.1 Terra)
ARMS = {"sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5-5"}
ARM_CAPS = {"sonnet": 2.00, "opus": 3.50}
TOTAL_CAP = 5.50
EXPECTED_CRITIC_MODEL = "gpt-6.1-terra"
EXPECTED_CRITIC_PROVIDER = "openai"
EXPECTED_LEGAL_PROVIDER = "anthropic"
INPUTS_PATH = ROOT / "docs" / "fin-509" / "replay-run-b-inputs.json"
INSTRUCTION = (
    "Repair the document using targeted clause edits that address the supplied audit findings. Keep every other "
    "clause untouched, do not edit locked clauses, and require a full regeneration only for a justified structural "
    "rework."
)
HASH_KEYS = ("instruction", "initial_document", "critique", "blueprint", "scope", "evidence", "jurisdiction")


def _sha(value: object) -> str:
    raw = value if isinstance(value, str) else json.dumps(value, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def freeze_inputs() -> dict:
    """Read the frozen inputs from saved artifacts; no LLM call."""
    from sowsprint.agents import ScopingSession
    from sowsprint.config import Settings

    with sqlite3.connect(ROOT / "data" / "runs.db") as db:
        row = db.execute(
            "SELECT document, audit_report FROM revisions WHERE run_id=? AND number=1", (SOURCE_RUN,)
        ).fetchone()
    if row is None:
        raise SystemExit("saved Run B revision 1 not found")
    initial_document = json.loads(row[0] or "{}")
    audit_report = json.loads(row[1] or "{}")
    session = ScopingSession.restore(SOURCE_RUN, settings=Settings(log_json=False), session_id="replay-freeze")
    state = dict(session.state)
    inputs = {
        "source_run": SOURCE_RUN,
        "source_revision": 1,
        "instruction": INSTRUCTION,
        "initial_document": initial_document,
        "critique": audit_report,
        "blueprint": state.get("blueprint"),
        "scope": state.get("scope"),
        "evidence": state.get("evidence") or "",
        "jurisdiction": state.get("jurisdiction") or "EU",
    }
    inputs["sha256"] = {key: _sha(inputs[key]) for key in HASH_KEYS}
    return inputs


def prepare() -> int:
    inputs = freeze_inputs()
    INPUTS_PATH.write_text(json.dumps(inputs, indent=2, default=str) + "\n", encoding="utf-8")
    print("frozen replay inputs written to", INPUTS_PATH.relative_to(ROOT))
    for key, value in inputs["sha256"].items():
        print(f"  {key}: {value[:16]}")
    return 0


def changed_inputs(inputs: dict) -> list[str]:
    """Return the frozen-input keys whose current value no longer matches the recorded SHA-256."""
    hashes = inputs.get("sha256") or {}
    return [key for key in HASH_KEYS if not isinstance(hashes.get(key), str) or _sha(inputs.get(key)) != hashes[key]]


def check() -> int:
    inputs = json.loads(INPUTS_PATH.read_text(encoding="utf-8"))
    changed = changed_inputs(inputs)
    if changed:
        print("FROZEN INPUT CHANGED:", ", ".join(changed))
        return 1
    print("frozen replay inputs verified; both arms will receive the same hashes")
    return 0


def _bind_budget(session, settings) -> None:
    """Bind the arm's cap to its ledger before the first provider call."""
    from sowsprint.telemetry import tracker

    ledger = tracker.get_ledger(session.session_id)
    ledger.budget_usd = float(settings.session_budget_usd)


def _check_provenance(arm: str, cost, audit_ok: bool) -> list[str]:
    """Reasons the arm is not a valid comparison result (empty when valid)."""
    reasons: list[str] = []
    expected_legal = ARMS[arm]
    models = getattr(cost, "models_by_node", {}) or {}
    providers = getattr(cost, "providers_by_node", {}) or {}
    legal_models = models.get("legal") or {}
    legal_providers = providers.get("legal") or {}
    if not legal_models:
        reasons.append("no Legal model call was recorded")
    if any(name != expected_legal for name in legal_models):
        reasons.append(f"unexpected Legal model: {sorted(legal_models)} (expected {expected_legal})")
    if any(name != EXPECTED_LEGAL_PROVIDER for name in legal_providers):
        reasons.append(f"Legal provider was not {EXPECTED_LEGAL_PROVIDER}: {sorted(legal_providers)}")
    for node, node_providers in providers.items():
        if any(name in ("offline", "mock") for name in node_providers):
            reasons.append(f"offline/mock fallback on node {node}: {sorted(node_providers)}")
    critic_models = models.get("critic") or {}
    critic_providers = providers.get("critic") or {}
    if audit_ok:
        if any(name != EXPECTED_CRITIC_MODEL for name in critic_models):
            reasons.append(f"unexpected Critic model: {sorted(critic_models)} (expected {EXPECTED_CRITIC_MODEL})")
        if any(name != EXPECTED_CRITIC_PROVIDER for name in critic_providers):
            reasons.append(f"Critic provider was not {EXPECTED_CRITIC_PROVIDER}: {sorted(critic_providers)}")
    return reasons


def run_arm(arm: str, inputs: dict) -> dict:
    """One repair cycle and one fresh audit for one arm; never approval/publication."""
    from sowsprint.agents import ScopingSession
    from sowsprint.agents.prompts import build_repair_messages, build_repair_retry_messages
    from sowsprint.config import Settings
    from sowsprint.models import RepairProposal
    from sowsprint.review.repair import apply_proposal, parse_proposal_edits
    from sowsprint.security.experiment import require_dry_run

    cap = ARM_CAPS[arm]
    settings = Settings(log_json=False, dry_run_integrations=True, legal_model=ARMS[arm],
                        session_budget_usd=cap)
    require_dry_run(settings, experiment=True)
    session = ScopingSession(f"replay-{arm}", settings=settings)
    _bind_budget(session, settings)

    messages = build_repair_messages(
        inputs["scope"], inputs["blueprint"], inputs["evidence"], inputs["jurisdiction"],
        inputs["critique"], inputs["initial_document"],
    )

    def call(msgs):
        return session.nodes.client.complete(
            msgs, schema=RepairProposal, node="legal",
            tier=session.nodes.router.tier_for("legal"),
            max_tokens=session.nodes.router.max_tokens_for("legal"),
        )

    candidate = None
    reasons: list[str] = []
    fatal: list[str] = []
    try:
        response = call(messages)
        proposal = response.parsed
        edits, malformed = parse_proposal_edits([e.model_dump() for e in getattr(proposal, "edits", [])])
        outcome = apply_proposal(inputs["initial_document"], edits)
        candidate = outcome.candidate if outcome.applied else None
        if malformed or outcome.rejected:
            rejected = [*outcome.rejected, *malformed]
            reasons.append(f"rejected edits on first proposal: {len(rejected)}")
            try:
                retry = call(build_repair_retry_messages(messages, rejected))
                r_edits, r_malformed = parse_proposal_edits(
                    [e.model_dump() for e in getattr(retry.parsed, "edits", [])]
                )
                base = outcome.candidate if outcome.applied else inputs["initial_document"]
                r_outcome = apply_proposal(base, r_edits)
                if r_outcome.applied:
                    candidate = r_outcome.candidate
                # An unproductive retry must not discard a valid first-attempt candidate.
                if r_malformed:
                    reasons.append(f"malformed edits on retry: {len(r_malformed)}")
            except Exception as exc:  # retry failure keeps the first valid candidate
                reasons.append(f"retry failed: {type(exc).__name__}: {exc}")
    except Exception as exc:
        reasons.append(f"repair call failed: {type(exc).__name__}: {exc}")

    critique = None
    audit_status = "not_run"
    if candidate is not None:
        critic_state = {
            "run_id": f"replay-{arm}", "session_id": f"replay-{arm}", "draft_sow": candidate,
            "evidence": inputs["evidence"], "blueprint": inputs["blueprint"], "scope": inputs["scope"],
            "jurisdiction": inputs["jurisdiction"], "critique_attempts": 0, "repair_history": [],
        }
        try:
            audit_update = session.nodes.critic(critic_state)
            if isinstance(audit_update, dict) and audit_update.get("status") == "failed":
                fatal.append("critic failed: " + str(audit_update.get("halt_reason") or "no reason"))
            raw = audit_update.get("critique") if isinstance(audit_update, dict) else None
            if (
                isinstance(raw, dict)
                and "passed" in raw and "findings" in raw
                and str(raw.get("summary") or "").strip()
                and not raw.get("degraded")
            ):
                critique = raw
                audit_status = "fresh"
            else:
                fatal.append("no complete fresh audit was produced")
        except Exception as exc:
            fatal.append(f"critic call failed: {type(exc).__name__}: {exc}")
    else:
        reasons.append("no valid repair candidate was produced")

    cost = session.cost_report()
    provenance = _check_provenance(arm, cost, audit_ok=audit_status == "fresh")
    fatal.extend(provenance)
    spent = float(getattr(cost, "cost_usd", 0.0) or 0.0)
    within_budget = spent <= cap + 1e-9 and float(getattr(cost, "budget_usd", cap) or cap) == cap
    if not within_budget:
        fatal.append(f"cost {spent:.6f} or ledger budget {getattr(cost, 'budget_usd', None)} violates cap {cap:.2f}")
    if candidate is None:
        status = "incomplete"
    elif audit_status != "fresh" or fatal:
        status = "invalid"
    else:
        status = "ok"
    return {
        "arm": arm, "model": ARMS[arm], "status": status, "reasons": reasons, "fatal_reasons": fatal,
        "candidate": candidate, "audit": critique,
        "cost_usd": spent, "calls": getattr(cost, "calls", 0),
        "prompt_tokens": getattr(cost, "prompt_tokens", 0),
        "completion_tokens": getattr(cost, "completion_tokens", 0),
        "budget_usd": cap, "within_budget": within_budget,
        "actual_models_by_node": getattr(cost, "models_by_node", {}),
        "providers_by_node": getattr(cost, "providers_by_node", {}),
        "input_sha256": inputs.get("sha256", {}),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare", action="store_true", help="freeze inputs from saved Run B (no model call)")
    parser.add_argument("--check", action="store_true", help="verify the frozen inputs still match their hashes")
    parser.add_argument("--run", action="store_true", help="live replay (requires --experiment and confirmed dry-run)")
    parser.add_argument("--experiment", action="store_true")
    parser.add_argument("--out", default=str(ROOT / "docs" / "fin-509" / "phase5-replay-results.json"))
    args = parser.parse_args()
    if args.prepare:
        return prepare()
    if args.check:
        return check()
    if args.run:
        from sowsprint.config import Settings
        from sowsprint.security.experiment import require_dry_run

        if not args.experiment:
            print("replay blocked: --experiment is required for a live replay")
            return 2
        require_dry_run(Settings(log_json=False, dry_run_integrations=True), experiment=True)
        inputs = json.loads(INPUTS_PATH.read_text(encoding="utf-8"))
        changed = changed_inputs(inputs)
        if changed:
            print("replay blocked: frozen inputs changed:", ", ".join(changed))
            return 1
        results = {"status": "ok", "inputs_sha256": inputs["sha256"], "arms": []}
        for arm in ARMS:
            results["arms"].append(run_arm(arm, inputs))
        total = round(sum(float(a.get("cost_usd") or 0.0) for a in results["arms"]), 6)
        results["total_cost_usd"] = total
        results["total_cap_usd"] = TOTAL_CAP
        if total > TOTAL_CAP + 1e-9:
            results["status"] = "invalid"
            results["reasons"] = [f"total cost {total:.6f} exceeds total cap {TOTAL_CAP:.2f}"]
        elif any(a.get("status") != "ok" for a in results["arms"]):
            results["status"] = "invalid"
        pathlib.Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(args.out).write_text(json.dumps(results, indent=2, default=str) + "\n", encoding="utf-8")
        print("replay results written to", args.out, "status:", results["status"])
        return 0 if results["status"] == "ok" else 1
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
