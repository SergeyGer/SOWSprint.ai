#!/usr/bin/env python3
"""Controlled replay of the saved Phase 3 Run B draft (Phase 5).

Frozen inputs come from the saved run: revision 1 document and audit findings (data/runs.db) plus blueprint, scope
and evidence from the run checkpoint. Both arms receive byte-identical inputs; one repair cycle and one fresh audit per
arm; dry-run only; no approval, publication or provisioning. `--prepare` freezes inputs without any model call;
`--run` is the live path and requires `--experiment` with confirmed dry-run settings.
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
INPUTS_PATH = ROOT / "docs" / "fin-509" / "replay-run-b-inputs.json"
INSTRUCTION = (
    "Repair the document using targeted clause edits that address the supplied audit findings. Keep every other "
    "clause untouched, do not edit locked clauses, and require a full regeneration only for a justified structural "
    "rework."
)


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
    inputs["sha256"] = {
        key: _sha(inputs[key])
        for key in ("instruction", "initial_document", "critique", "blueprint", "scope", "evidence", "jurisdiction")
    }
    return inputs


def prepare() -> int:
    inputs = freeze_inputs()
    INPUTS_PATH.write_text(json.dumps(inputs, indent=2, default=str) + "\n", encoding="utf-8")
    print("frozen replay inputs written to", INPUTS_PATH.relative_to(ROOT))
    for key, value in inputs["sha256"].items():
        print(f"  {key}: {value[:16]}")
    return 0


def check() -> int:
    inputs = json.loads(INPUTS_PATH.read_text(encoding="utf-8"))
    for key, expected in inputs["sha256"].items():
        actual = _sha(inputs[key])
        if actual != expected:
            print(f"FROZEN INPUT CHANGED: {key}")
            return 1
    print("frozen replay inputs verified; both arms will receive the same hashes")
    return 0


def run_arm(arm: str, inputs: dict) -> dict:
    """One repair cycle and one fresh audit for one arm. Requires confirmed dry-run and live providers."""
    from sowsprint.agents import ScopingSession
    from sowsprint.agents.prompts import build_repair_messages, build_repair_retry_messages
    from sowsprint.config import Settings
    from sowsprint.models import RepairProposal
    from sowsprint.review.repair import apply_proposal, parse_proposal_edits
    from sowsprint.security.experiment import require_dry_run

    settings = Settings(log_json=False, dry_run_integrations=True, legal_model=ARMS[arm],
                        state_store_url=f"sqlite:///{ROOT / 'data' / f'replay-{arm}.db'}",
                        session_budget_usd=2.0 if arm == "sonnet" else 3.5)
    require_dry_run(settings, experiment=True)
    session = ScopingSession(f"replay-{arm}", settings=settings)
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
    response = call(messages)
    proposal = response.parsed
    edits, malformed = parse_proposal_edits([e.model_dump() for e in getattr(proposal, "edits", [])])
    outcome = apply_proposal(inputs["initial_document"], edits)
    if malformed or outcome.rejected:
        rejected = [*outcome.rejected, *malformed]
        try:
            retry = call(build_repair_retry_messages(messages, rejected))
            r_edits, _ = parse_proposal_edits([e.model_dump() for e in getattr(retry.parsed, "edits", [])])
            r_outcome = apply_proposal(outcome.candidate, r_edits)
            if r_outcome.applied:
                candidate = r_outcome.candidate
            else:
                candidate = None
        except Exception:
            candidate = None
    else:
        candidate = outcome.candidate if outcome.applied else None
    if candidate is None:
        return {"arm": arm, "model": ARMS[arm], "candidate": None, "audit": None, "reason": "no valid repair candidate"}
    critic_state = {
        "run_id": f"replay-{arm}", "session_id": f"replay-{arm}", "draft_sow": candidate,
        "evidence": inputs["evidence"], "blueprint": inputs["blueprint"], "scope": inputs["scope"],
        "jurisdiction": inputs["jurisdiction"], "critique_attempts": 0, "repair_history": [],
    }
    audit = session.nodes.critic(critic_state)
    cost = session.cost_report()
    return {
        "arm": arm, "model": ARMS[arm], "candidate": candidate,
        "audit": audit.get("critique"), "cost_usd": cost.cost_usd, "calls": cost.calls,
        "actual_models_by_node": cost.models_by_node, "providers_by_node": cost.providers_by_node,
        "input_sha256": inputs["sha256"],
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

        require_dry_run(Settings(log_json=False, dry_run_integrations=True), experiment=args.experiment)
        inputs = json.loads(INPUTS_PATH.read_text(encoding="utf-8"))
        results = {"inputs_sha256": inputs["sha256"], "arms": []}
        for arm in ARMS:
            results["arms"].append(run_arm(arm, inputs))
        pathlib.Path(args.out).write_text(json.dumps(results, indent=2, default=str) + "\n", encoding="utf-8")
        print("replay results written to", args.out)
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
