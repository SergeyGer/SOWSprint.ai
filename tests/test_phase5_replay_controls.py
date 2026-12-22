"""SOWSprint.ai Phase 5. Offline replay acceptance tests against 1e16c69.

Copy into tests/ alongside test_replay_run_b.py and run with
    python -m pytest -q tests/test_phase5_replay_controls.py
Uses the real frozen fixture, prompt builder, edit engine and experiment guard.
The session, providers and settings are doubles. The ledger and conformance
checks are real. No paid calls, database access, or edits to frozen inputs.
An invalid experiment must stop or be explicitly marked invalid/incomplete.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

from sowsprint.models import RepairProposal
from sowsprint.review.conformance import check_blueprint_conformance
from sowsprint.telemetry import tracker

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("phase5_runner", ROOT / "scripts" / "replay_run_b.py")
assert spec and spec.loader
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class ReplayControls(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        folder = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.fixture = json.loads(runner.INPUTS_PATH.read_text(encoding="utf-8"))
        self.original = copy.deepcopy(self.fixture)
        self.inputs = folder / "inputs.json"
        self.out = folder / "out.json"
        stack.enter_context(patch.object(runner, "INPUTS_PATH", self.inputs))
        stack.enter_context(patch.object(runner, "ROOT", folder))
        self.sessions = []
        self.variant = "valid"

        stack.enter_context(patch.object(tracker, "_LEDGERS", {}))
        stack.enter_context(patch("sowsprint.config.get_settings", return_value=NS(session_budget_usd=2.50)))

        def settings(**kwargs):
            return NS(**dict(dict(critic_model="gpt-6.1-terra", publication_mode="dry_run",
                                  dry_run_integrations=True, session_budget_usd=2.50), **kwargs))

        def session(session_id, *, settings, **kwargs):
            obj = FakeSession(session_id, settings, self.fixture, self.variant)
            self.sessions.append(obj)
            return obj

        stack.enter_context(patch("sowsprint.config.Settings", new=settings))
        stack.enter_context(patch("sowsprint.agents.ScopingSession", new=session))

    def invoke(self, with_flag=True):
        self.inputs.write_text(json.dumps(self.fixture), encoding="utf-8")
        args = ["replay_run_b.py", "--run", "--out", str(self.out)]
        if with_flag:
            args.append("--experiment")
        with patch.object(sys, "argv", args):
            try:
                return runner.main()
            except SystemExit as exc:
                return exc.code
            except (ValueError, PermissionError, RuntimeError):
                return 1

    def assert_blocked_before_calls(self, with_flag=True):
        result = self.invoke(with_flag)
        self.assertEqual(sum(len(s.messages) + len(s.audited) for s in self.sessions), 0,
                         "No provider attempt is permitted before validating inputs and authorisation")
        self.assertNotEqual(result, 0)

    def assert_invalid_result(self):
        result = self.invoke()
        if result != 0:
            return
        data = json.loads(self.out.read_text(encoding="utf-8"))
        invalid = {"invalid", "aborted", "incomplete", "blocked", "error", "failed"}
        self.assertTrue(str(data.get("status", "")).lower() in invalid or
                        any(str(arm.get("status", "")).lower() in invalid for arm in data["arms"]),
                        "An invalid run cannot return success without an explicit invalid status")

    def test_control_valid_pair_uses_same_messages_and_one_audit_per_arm(self):
        self.assertEqual(self.invoke(), 0)
        self.assertEqual(len(self.sessions), 2)
        left, right = self.sessions
        self.assertEqual(len(left.messages), 1)
        self.assertEqual(left.messages, right.messages)
        self.assertEqual([len(s.audited) for s in self.sessions], [1, 1])
        self.assertNotEqual(left.settings.legal_model, right.settings.legal_model)
        self.assertEqual(self.fixture, self.original)

    def test_each_arm_binds_its_cap_to_the_ledger_before_the_first_call(self):
        # This is an integration contract at the runner / session boundary.
        # If a future version binds budgets inside the real session constructor,
        # exercise that constructor with fake clients instead of FakeSession here.
        self.assertEqual(self.invoke(), 0)
        observed = {s.settings.legal_model: s.first_budget for s in self.sessions}
        self.assertEqual(observed, {runner.ARMS["sonnet"]: 2.00, runner.ARMS["opus"]: 3.50})

    def test_run_requires_explicit_experiment_flag(self):
        self.assert_blocked_before_calls(with_flag=False)

    def test_changed_input_with_old_digest_is_rejected_at_run_time(self):
        self.fixture["evidence"] += " [synthetic change]"
        self.assert_blocked_before_calls()

    def test_offline_result_invalidates_comparison(self):
        self.variant = "offline"
        self.assert_invalid_result()

    def test_wrong_actual_model_invalidates_comparison(self):
        self.variant = "wrong_model"
        self.assert_invalid_result()

    def test_no_fresh_audit_invalidates_comparison(self):
        self.variant = "missing_audit"
        self.assert_invalid_result()

    def test_partial_success_survives_unproductive_retry(self):
        self.variant = "partial"
        self.assertEqual(self.invoke(), 0)
        self.assertEqual(len(self.sessions), 2)
        for session in self.sessions:
            self.assertEqual(len(session.messages), 2)
            self.assertEqual(len(session.audited), 1, "Retain and audit the first valid independent edit")
            self.assertIn("[verified edit]", session.audited[0]["clauses"][0]["body"])

    def test_no_candidate_retains_usage_and_model_provenance(self):
        self.variant = "empty"
        self.invoke()
        self.assertTrue(self.out.is_file(), "Persist an incomplete result even if no candidate can be produced")
        results = json.loads(self.out.read_text(encoding="utf-8"))["arms"]
        self.assertTrue(results)
        for arm in results:
            self.assertIn("cost_usd", arm)
            self.assertIn("calls", arm)
            self.assertIn("actual_models_by_node", arm)
            self.assertIn("providers_by_node", arm)


class FakeSession:
    """Supply recorded shapes, including simulated bad outcomes. No provider is contacted."""

    def __init__(self, session_id, settings, inputs, variant):
        self.session_id = session_id
        self.first_budget = None
        self.settings = settings
        self.variant = variant
        self.messages = []
        self.audited = []
        self.model = "unexpected-model" if variant == "wrong_model" else settings.legal_model
        self.provider = "offline" if variant == "offline" else "anthropic"
        self.original = inputs["initial_document"]["clauses"][0]
        router = NS(tier_for=lambda node: "reasoning", max_tokens_for=lambda node: 512)
        self.nodes = NS(client=NS(complete=self.complete, provider=self.provider), router=router,
                        critic=self.critic, critic_client=NS(provider="openai"))

    def complete(self, messages, **kwargs):
        if not self.messages:
            self.first_budget = tracker.get_ledger(self.session_id).report().budget_usd
        self.messages.append([m.content for m in messages])
        fragment = self.original["body"][:35]
        valid = dict(finding_id="F-1", target_clause_id=str(self.original["number"]),
                     original_text=fragment, required_correction="Offline example",
                     proposed_replacement="[verified edit]", supporting_evidence="Synthetic test")
        edits = [valid]
        if self.variant == "empty":
            edits = []
        if self.variant == "partial":
            invalid = dict(valid, target_clause_id="9999", finding_id="F-2")
            edits = [valid, invalid] if len(self.messages) == 1 else [invalid]
        return NS(parsed=RepairProposal(edits=edits), model=self.model, provider=self.provider,
                  raw={}, cost_usd=0.05, prompt_tokens=20, completion_tokens=10)

    def critic(self, state):
        self.audited.append(copy.deepcopy(state["draft_sow"]))
        if self.variant == "missing_audit":
            return {"status": "failed", "halt_reason": "synthetic test"}
        return {"critique": dict(passed=True, quality_score=1.0, summary="Fresh synthetic audit",
                                 findings=[], degraded=False, grounding_ratio=1.0)}

    def cost_report(self):
        n, m = len(self.messages), len(self.audited)
        models = {"legal": {self.model: n}}
        providers = {"legal": {self.provider: n}}
        if m:
            models["critic"] = {"gpt-6.1-terra": m}
            providers["critic"] = {"openai": m}
        return NS(models_by_node=models, providers_by_node=providers, calls=n + m,
                  prompt_tokens=20 * (n + m), completion_tokens=10 * (n + m),
                  budget_usd=self.settings.session_budget_usd, cost_usd=0.05 * (n + m))


class MilestoneScope(unittest.TestCase):
    """An explicit exclusion must be distinguished from an obligation."""

    def setUp(self):
        inputs = json.loads(runner.INPUTS_PATH.read_text(encoding="utf-8"))
        self.blueprint = inputs["blueprint"]
        self.document = inputs["initial_document"]

    def has_blocker(self, document):
        findings = check_blueprint_conformance(document, self.blueprint)
        return any(f["location"] == "milestones" and f["severity"] in ("high", "critical")
                   and "M5" in f["description"] for f in findings)

    def test_control_real_obligation_still_blocked(self):
        self.assertTrue(self.has_blocker({"clauses": [{"body": "Delivery ends at M5."}]}))

    def test_control_exclusion_cannot_mask_a_real_payment(self):
        document = {"clauses": [{"body": "There is no M5."}],
                    "payment_schedule": [{"trigger": "Acceptance of M5", "percentage": 100}]}
        self.assertTrue(self.has_blocker(document))

    def test_explicit_exclusion_is_not_an_obligation(self):
        self.assertFalse(self.has_blocker({"clauses": [{"body": "Delivery is limited to M1-M4. There is no M5."}]}))

    def test_frozen_run_b_excludes_m5_in_both_locations(self):
        self.assertIn("There is no M5", self.document["change_control"])
        self.assertIn("There is no M5", self.document["clauses"][1]["body"])
        self.assertFalse(self.has_blocker(self.document))

    def test_clause_only_edit_cannot_resolve_false_alarm_in_change_control(self):
        # The replay engine can edit clause bodies, but not the change_control field.
        # Simulate a rewrite of the one clause containing M5. No input file is modified.
        doc = copy.deepcopy(self.document)
        for clause in doc["clauses"]:
            clause["body"] = clause["body"].replace("There is no M5.", "Only the four listed milestones apply.")
        self.assertFalse(any("M5" in c["body"] for c in doc["clauses"]))
        self.assertIn("There is no M5", doc["change_control"])
        self.assertFalse(self.has_blocker(doc))


if __name__ == "__main__":
    unittest.main()
