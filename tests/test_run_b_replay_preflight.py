"""Run B replay checks for SOWSprint.ai a0087b4, without live providers.

Place this file next to tests/test_phase5_replay_controls.py and run
    python -m pytest -q -s tests/test_run_b_replay_preflight.py

The printed grounding diagnostic describes the text-only edit operation.
It does not predict the quality of the models or require an audit PASS.
Simulated ledger entries are not provider charges. A failure to stop after
a simulated overrun is a second line of defence. The runner must also have
an independent pre-call cost check for each request, including retries.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from sowsprint.models import CritiqueReport, SOWDocument, compute_grounding, score_from_findings
from sowsprint.review.conformance import check_blueprint_conformance
from sowsprint.review.repair import RepairEdit, apply_proposal

spec = importlib.util.spec_from_file_location(
    "phase5_fixtures", Path(__file__).with_name("test_phase5_replay_controls.py")
)
assert spec and spec.loader
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)


def frozen():
    return json.loads(fixtures.runner.INPUTS_PATH.read_text(encoding="utf-8"))


class ReplayPreflight(unittest.TestCase):
    def run_simulation(self, variant):
        # Use the existing fixture's temporary files and fake ScopingSession.
        case = fixtures.ReplayControls()
        self.addCleanup(case.doCleanups)
        case.setUp()
        original = fixtures.FakeSession.cost_report

        def cost_report(session):
            result = original(session)
            if variant == "missing_critic":
                result.models_by_node.pop("critic", None)
                result.providers_by_node.pop("critic", None)
            if variant == "missing_legal_provider":
                result.providers_by_node.pop("legal", None)
            if variant == "overrun" and session is case.sessions[0]:
                result.cost_usd = session.settings.session_budget_usd + 0.01
            return result

        with patch.object(fixtures.FakeSession, "cost_report", cost_report):
            code = case.invoke()
        return code, case.sessions

    def test_control_complete_provenance(self):
        code, sessions = self.run_simulation("normal")
        self.assertEqual(code, 0)
        self.assertEqual(len(sessions), 2)

    def test_missing_critic_record_invalidates_comparison(self):
        code, _ = self.run_simulation("missing_critic")
        self.assertNotEqual(code, 0)

    def test_missing_legal_provider_invalidates_comparison(self):
        code, _ = self.run_simulation("missing_legal_provider")
        self.assertNotEqual(code, 0)

    def test_no_second_paid_arm_after_first_arm_overrun(self):
        code, sessions = self.run_simulation("overrun")
        self.assertNotEqual(code, 0)
        self.assertFalse(any(s.messages or s.audited for s in sessions[1:]))

    def test_text_edit_diagnostic(self):
        data = frozen()
        draft = data["initial_document"]
        before = compute_grounding(SOWDocument.model_validate(draft))
        edits = [
            RepairEdit(str(i), c["number"], c["body"], "Local diagnostic",
                       "[offline] " + c["body"], "In-memory test")
            for i, c in enumerate(draft["clauses"]) if not c.get("locked")
        ]
        outcome = apply_proposal(copy.deepcopy(draft), edits)
        self.assertEqual(len(outcome.applied), len(edits))
        after = compute_grounding(SOWDocument.model_validate(outcome.candidate))
        report = CritiqueReport(passed=False, quality_score=1.0, findings=[], grounding_ratio=after.ratio)
        print("Run B diagnostic:", len(after.grounded), "/", len(after.considered),
              "grounded. Before and after:", before.ratio, after.ratio,
              "score with zero findings:", score_from_findings(report))
        print("Historical M5 findings:", [f["location"] for f in data["critique"]["findings"]
              if "M5" in f["description"]], "current deterministic findings:",
              [f["location"] for f in check_blueprint_conformance(draft, data["blueprint"])])
        self.assertEqual(draft, frozen()["initial_document"])


class MilestoneNegation(unittest.TestCase):
    def flags_m5(self, text):
        doc = {"clauses": [{"number": "2", "heading": "Delivery", "body": text}]}
        findings = check_blueprint_conformance(doc, frozen()["blueprint"])
        return any("M5" in f["description"] and f["severity"] in ("high", "critical") for f in findings)

    def test_control_explicit_exclusion(self):
        self.assertFalse(self.flags_m5("There is no M5."))

    def test_control_real_obligation(self):
        self.assertTrue(self.flags_m5("Delivery ends at M5."))

    def test_condition_is_not_an_exclusion(self):
        self.assertTrue(self.flags_m5("No payment is due until M5 is accepted."))

    def test_deadline_is_not_an_exclusion(self):
        self.assertTrue(self.flags_m5("The supplier must not start M5 before acceptance of M4."))


if __name__ == "__main__":
    unittest.main()
