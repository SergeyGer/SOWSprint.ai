"""Deterministic Schedule 1 generation and referenced-appendix completeness (Phase 5.3 P2)."""

from __future__ import annotations

import json
import pathlib

from sowsprint.review.completeness import (
    attach_generated_schedules,
    attached_schedule_ids,
    build_schedule_1,
    missing_schedules,
    referenced_schedules,
    schedule_completeness_findings,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent
INPUTS = json.loads((ROOT / "docs" / "fin-509" / "replay-run-b-inputs.json").read_text())


def test_schedule_1_is_built_verbatim_from_the_delivery_blueprint() -> None:
    schedule = build_schedule_1(INPUTS["blueprint"])
    assert schedule["id"] == "Schedule 1" and schedule["source"] == "approved_delivery_blueprint"
    assert [m["id"] for m in schedule["milestones"]] == ["M1", "M2", "M3", "M4"]
    assert schedule["milestones"][0]["epics"] == INPUTS["blueprint"]["milestones"][0]["epics"]
    assert schedule["estimated_total_points"] == INPUTS["blueprint"]["estimated_total_points"]


def test_schedule_1_is_attached_only_when_referenced_and_never_invented_twice() -> None:
    doc = {"clauses": [{"number": "7", "body": "Acceptance follows Schedule 1 and Schedule 2."}], "schedules": []}
    assert referenced_schedules(doc) == ["Schedule 1", "Schedule 2"]
    attached = attach_generated_schedules(doc, INPUTS["blueprint"])
    assert attached_schedule_ids(attached) == ["Schedule 1"]
    assert missing_schedules(attached) == ["Schedule 2"], "commercial Schedule 2 is not in the system and is not invented"
    again = attach_generated_schedules(attached, INPUTS["blueprint"])
    assert attached_schedule_ids(again) == ["Schedule 1"], "idempotent"
    findings = schedule_completeness_findings(attached)
    assert len(findings) == 1 and findings[0]["location"] == "Schedule 2" and "cannot be invented" in findings[0]["description"]


def test_a_document_without_schedule_references_gets_no_extra_schedule() -> None:
    doc = {"clauses": [{"number": "1", "body": "No appendix references here."}], "schedules": []}
    assert attach_generated_schedules(doc, INPUTS["blueprint"])["schedules"] == []
    assert missing_schedules(doc) == []
