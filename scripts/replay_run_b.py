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
from typing import Any

try:  # snapshot the real class before tests patch sowsprint.config.Settings
    from sowsprint.config import Settings as _RealSettings
except Exception:  # pragma: no cover
    _RealSettings = None  # type: ignore[assignment]

ROOT = pathlib.Path(__file__).resolve().parent.parent
# Conservative per-million prices for pre-call worst-case estimates (request max_tokens + estimated prompt tokens).
_MODEL_PRICES = {
    "claude-sonnet-5-5": {"in": 3.0, "out": 15.0},
    "claude-opus-5-5": {"in": 15.0, "out": 75.0},
    "gpt-6.1-terra": {"in": 2.5, "out": 12.0},
}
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
HASH_KEYS = ("instruction", "initial_document", "critique", "blueprint", "scope", "evidence", "jurisdiction",
             "derived_critique", "derived_diff")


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
    historical = dict(audit_report)
    findings = list(historical.get("findings") or [])
    removed = [
        f for f in findings
        if str(f.get("location") or "") == "milestones"
        and "approved blueprint defines" in str(f.get("description") or "")
        and "M5" in str(f.get("description") or "")
        and "do not exist in the blueprint" in str(f.get("description") or "")
    ]
    derived = {**historical, "findings": [f for f in findings if f not in removed]}
    inputs["derived_critique"] = derived
    inputs["derived_diff"] = {
        "removed_count": len(removed),
        "removed_findings": removed,
        "reason": "deterministic conformance M5 false positive on an explicit exclusion (fixed in Phase 5.1; the "
                  "historical finding is preserved in critique and is not counted as an LLM achievement)",
        "historical_critique_sha256": _sha(historical),
        "derived_critique_sha256": _sha(derived),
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
    if not legal_providers:
        reasons.append("no Legal provider was recorded")
    if any(name != EXPECTED_LEGAL_PROVIDER for name in legal_providers):
        reasons.append(f"Legal provider was not {EXPECTED_LEGAL_PROVIDER}: {sorted(legal_providers)}")
    for node, node_providers in providers.items():
        if any(name in ("offline", "mock") for name in node_providers):
            reasons.append(f"offline/mock fallback on node {node}: {sorted(node_providers)}")
    critic_models = models.get("critic") or {}
    critic_providers = providers.get("critic") or {}
    if audit_ok:
        if not critic_models:
            reasons.append("no Critic model call was recorded")
        if not critic_providers:
            reasons.append("no Critic provider was recorded")
        if any(name != EXPECTED_CRITIC_MODEL for name in critic_models):
            reasons.append(f"unexpected Critic model: {sorted(critic_models)} (expected {EXPECTED_CRITIC_MODEL})")
        if any(name != EXPECTED_CRITIC_PROVIDER for name in critic_providers):
            reasons.append(f"Critic provider was not {EXPECTED_CRITIC_PROVIDER}: {sorted(critic_providers)}")
    return reasons


def _worst_case_cost(model: str, messages: list, max_tokens: int) -> float:
    """Worst-case cost of one request: estimated prompt tokens + the full max_tokens output budget."""
    prices = _MODEL_PRICES.get(model, {"in": 15.0, "out": 75.0})
    prompt_chars = sum(len(str(getattr(m, "content", getattr(m, "get", lambda *_: "")("content", "")))) for m in messages)
    prompt_tokens = max(1, prompt_chars // 4)
    return round((prompt_tokens * prices["in"] + int(max_tokens) * prices["out"]) / 1_000_000, 6)


def _budget_allows(session, cap: float, model: str, messages: list, max_tokens: int) -> tuple[bool, float, float]:
    """Pre-call guard: current spend + worst-case request cost must fit inside the arm cap."""
    spent = float(getattr(session.cost_report(), "cost_usd", 0.0) or 0.0)
    worst = _worst_case_cost(model, messages, max_tokens)
    return spent + worst <= cap + 1e-9, spent, worst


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

    critique_for_repair = inputs.get("derived_critique") or inputs["critique"]
    messages = build_repair_messages(
        inputs["scope"], inputs["blueprint"], inputs["evidence"], inputs["jurisdiction"],
        critique_for_repair, inputs["initial_document"],
    )
    legal_max_tokens = session.nodes.router.max_tokens_for("legal")

    def call(msgs, *, max_tokens=None):
        return session.nodes.client.complete(
            msgs, schema=RepairProposal, node="legal",
            tier=session.nodes.router.tier_for("legal"),
            max_tokens=max_tokens or legal_max_tokens,
        )

    candidate = None
    reasons: list[str] = []
    fatal: list[str] = []
    try:
        allowed, spent, worst = _budget_allows(session, cap, ARMS[arm], messages, legal_max_tokens)
        if not allowed:
            fatal.append(f"budget precheck blocked the first Legal call: spent {spent:.6f} + worst {worst:.6f} > cap {cap:.2f}")
            raise RuntimeError("budget precheck")
        response = call(messages)
        proposal = response.parsed
        edits, malformed = parse_proposal_edits([e.model_dump() for e in getattr(proposal, "edits", [])])
        outcome = apply_proposal(inputs["initial_document"], edits)
        candidate = outcome.candidate if outcome.applied else None
        if malformed or outcome.rejected:
            rejected = [*outcome.rejected, *malformed]
            reasons.append(f"rejected edits on first proposal: {len(rejected)}")
            try:
                retry_messages = build_repair_retry_messages(messages, rejected)
                allowed, spent, worst = _budget_allows(session, cap, ARMS[arm], retry_messages, legal_max_tokens)
                if not allowed:
                    fatal.append(f"budget precheck blocked the retry call: spent {spent:.6f} + worst {worst:.6f} > cap {cap:.2f}")
                    raise RuntimeError("budget precheck")
                retry = call(retry_messages)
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

    citation_info: dict[str, Any] = {"applied": 0, "rejected": 0, "grounding_before": None, "grounding_after": None}
    if candidate is not None and _RealSettings is not None and isinstance(settings, _RealSettings):
        try:
            from sowsprint.agents.prompts import build_citation_messages
            from sowsprint.models import CitationProposal, SOWDocument, compute_grounding
            from sowsprint.review.citations import (
                apply_citation_edits,
                parse_evidence,
                ungrounded_clauses,
            )

            available_ids = list(dict.fromkeys([
                *(candidate.get("retrieved_evidence_ids") or []), *parse_evidence(inputs["evidence"]),
            ]))
            draft_with_sources = {**candidate, "retrieved_evidence_ids": available_ids}
            gaps = ungrounded_clauses(draft_with_sources)
            before_ratio = float(compute_grounding(SOWDocument.model_validate(candidate)).ratio)
            citation_info["grounding_before"] = before_ratio
            if gaps:
                by_number = {str(c.get("number")): c for c in draft_with_sources.get("clauses") or []}
                gap_payload = [{"number": n, "heading": (by_number.get(n) or {}).get("heading", ""),
                                "body": (by_number.get(n) or {}).get("body", "")} for n in gaps]
                cit_messages = build_citation_messages(draft_with_sources, gap_payload, inputs["evidence"])
                allowed, spent, worst = _budget_allows(session, cap, ARMS[arm], cit_messages, 8_000)
                if allowed:
                    cit_response = session.nodes.client.complete(
                        cit_messages, schema=CitationProposal, node="legal",
                        tier=session.nodes.router.tier_for("legal"), max_tokens=8_000,
                    )
                    parsed = getattr(cit_response, "parsed", None)
                    if isinstance(parsed, CitationProposal):
                        from sowsprint.review.citations import CitationEdit

                        cit_edits = [
                            CitationEdit(edit.finding_id, edit.target_clause_id, edit.claim_text,
                                         tuple(edit.source_ids), edit.support_text, edit.required_correction)
                            for edit in parsed.edits
                        ]
                        application = apply_citation_edits(draft_with_sources, cit_edits, inputs["evidence"])
                        citation_info.update({
                            "applied": len(application.applied), "rejected": len(application.rejected),
                            "remaining_gaps": list(application.remaining_gaps),
                        })
                        if application.applied:
                            candidate = application.candidate
                            after_ratio = float(compute_grounding(SOWDocument.model_validate(candidate)).ratio)
                            citation_info["grounding_after"] = after_ratio
                else:
                    citation_info["budget_precheck_blocked"] = True
                    fatal.append(f"budget precheck blocked the citation call: spent {spent:.6f} + worst {worst:.6f} > cap {cap:.2f}")
            else:
                citation_info["grounding_after"] = before_ratio
        except Exception as exc:
            citation_info["error"] = f"{type(exc).__name__}: {exc}"
            fatal.append("citation repair failed: " + citation_info["error"])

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
        "citation_repair": citation_info,
        "derived_critique": inputs.get("derived_diff"),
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
        results = {"status": "ok", "inputs_sha256": inputs["sha256"], "arms": [],
                   "derived_diff": inputs.get("derived_diff")}
        for arm in ARMS:
            arm_result = run_arm(arm, inputs)
            results["arms"].append(arm_result)
            spent = float(arm_result.get("cost_usd") or 0.0)
            if arm_result.get("status") != "ok" or spent > ARM_CAPS[arm] + 1e-9 or not arm_result.get("within_budget", False):
                # Stop the experiment before the next paid arm after an invalid/overrun arm.
                results["status"] = "invalid"
                results.setdefault("reasons", []).append(
                    f"arm {arm} stopped the experiment (status={arm_result.get('status')}, spend={spent:.6f}, "
                    f"cap={ARM_CAPS[arm]:.2f}); later arms were not run"
                )
                break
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
