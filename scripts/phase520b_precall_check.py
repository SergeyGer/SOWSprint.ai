"""Offline pre-call reconstruction check for Phase 5.20B (no network, no paid call)."""

from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import phase520b_common as common  # noqa: E402
import phase520b_run as runner  # noqa: E402

import sowsprint.agents.nodes as nodes_module  # noqa: E402
from sowsprint.models import CritiqueReport  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402

EXPECTED = "1d455c9ea375cb29e8760bcbe48ae8a16cfe51466f2d4252e7bec949cbd7870e"


def main() -> int:
    assert "CritiqueReport" in vars(runner)
    preflight, _stored, context = runner._preflight_context()
    frozen = preflight["critic_prompt"]["request_sha256"]
    assert frozen == EXPECTED, frozen
    sessions = {}
    for ordinal in (1, 2, 3):
        session_id = common.CRITIC_SESSION_IDS[ordinal]
        state = common.build_state(
            context["deep_inputs"],
            context["deep_candidate"],
            context["evidence_block"],
            session_id=session_id,
        )
        with sbl.scenario_b_prompt_patches(context["deep_inputs"]):
            messages = nodes_module.build_critic_messages(
                state.get("draft_sow") or {},
                state.get("evidence") or "",
                str(state.get("jurisdiction") or "EU"),
                blueprint=state.get("blueprint"),
                attempt=int(state.get("critique_attempts", 0)),
                required_clauses=nodes_module._required_clause_headings(
                    str(state.get("jurisdiction") or "EU")
                ),
            )
            prepared = sbl.prepare_with_schema(messages, CritiqueReport)
            request = common.critic_request(prepared)
        digest = common.canonical(request)
        sessions[str(ordinal)] = {"session_id": session_id, "request_sha256": digest}
    result = {
        "phase": "5.20B",
        "purpose": "offline pre-call reconstruction regression; no provider call, no network",
        "expected_request_sha256": EXPECTED,
        "all_match": all(item["request_sha256"] == EXPECTED for item in sessions.values()),
        "sessions": sessions,
        "paid_calls": 0,
        "network_calls": 0,
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["all_match"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
