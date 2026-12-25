"""Tests for clause-level revision.

The property under test is a guarantee, not a preference: a clause the parties locked
comes back byte-identical, whatever the model returns. Asking a model to leave agreed
text alone works most of the time; restoring it in code works every time, and a
silently altered liability clause is not a defect anyone forgives.
"""

from __future__ import annotations

from sowsprint.llm.offline import enforce_lock, legal_revision_offline
from sowsprint.models import SOWClause, SOWDocument, diff_sow


def make_document(*, revision: int = 0) -> SOWDocument:
    return SOWDocument(
        title="Statement of Work — Test",
        client_name="Client",
        vendor_name="Vendor",
        revision=revision,
        clauses=[
            SOWClause(number="1", heading="Definitions", body="Defined terms are as follows."),
            SOWClause(
                number="2",
                heading="Limitation of Liability",
                body="Liability is capped at the fees paid in the preceding twelve months.",
                locked=True,
            ),
            SOWClause(number="3", heading="Termination", body="Termination on sixty days notice."),
        ],
    )


class TestLockEnforcement:
    def test_a_tampered_locked_clause_is_restored_verbatim(self) -> None:
        previous = make_document()
        tampered = previous.model_copy(deep=True)
        tampered.clauses[1].body = "Liability is unlimited."

        fixed, restored = enforce_lock(previous, tampered)

        assert restored == ["2"]
        assert fixed.clauses[1].body == previous.clauses[1].body
        assert fixed.clauses[1].locked is True

    def test_an_unlocked_clause_is_left_alone(self) -> None:
        previous = make_document()
        edited = previous.model_copy(deep=True)
        edited.clauses[2].body = "Termination on thirty days notice, mutual."

        fixed, restored = enforce_lock(previous, edited)

        assert restored == []
        assert fixed.clauses[2].body == "Termination on thirty days notice, mutual."

    def test_a_deleted_locked_clause_comes_back(self) -> None:
        previous = make_document()
        dropped = previous.model_copy(deep=True)
        dropped.clauses = [c for c in dropped.clauses if c.number != "2"]

        fixed, restored = enforce_lock(previous, dropped)

        assert restored == ["2"]
        assert any(c.number == "2" for c in fixed.clauses)

    def test_a_renamed_locked_heading_is_restored(self) -> None:
        previous = make_document()
        renamed = previous.model_copy(deep=True)
        renamed.clauses[1].heading = "Liability (unlimited)"

        fixed, restored = enforce_lock(previous, renamed)

        assert restored == ["2"]
        assert fixed.clauses[1].heading == "Limitation of Liability"

    def test_no_locks_is_a_no_op(self) -> None:
        previous = make_document()
        for clause in previous.clauses:
            clause.locked = False
        edited = previous.model_copy(deep=True)
        edited.clauses[1].body = "Anything."

        fixed, restored = enforce_lock(previous, edited)

        assert restored == []
        assert fixed.clauses[1].body == "Anything."


class TestDiff:
    def test_classifies_every_kind_of_change(self) -> None:
        previous = make_document()
        current = make_document(revision=1)
        current.clauses[2].body = "Termination on thirty days notice, mutual."
        current.clauses.append(SOWClause(number="4", heading="Force Majeure", body="Neither party is liable for events beyond its control."))

        diff = diff_sow(previous, current)
        by_number = {c.number: c.change for c in diff.changes}

        assert by_number["1"] == "unchanged"
        assert by_number["2"] == "locked"
        assert by_number["3"] == "modified"
        assert by_number["4"] == "added"

    def test_detects_removals(self) -> None:
        previous = make_document()
        current = make_document(revision=1)
        current.clauses = [c for c in current.clauses if c.number != "3"]

        diff = diff_sow(previous, current)
        assert any(c.change == "removed" and c.number == "3" for c in diff.changes)

    def test_matches_by_heading_when_numbering_shifts(self) -> None:
        """A renumbered clause is an edit, not a delete plus an add."""
        previous = make_document()
        current = make_document(revision=1)
        current.clauses[2].number = "4"
        current.clauses[2].body = "Changed text."

        diff = diff_sow(previous, current)
        changed = [c for c in diff.changes if c.heading == "Termination"]
        assert len(changed) == 1
        assert changed[0].change == "modified"

    def test_summary_counts_are_reported(self) -> None:
        previous = make_document()
        current = make_document(revision=1)
        current.clauses[2].body = "Changed."
        summary = diff_sow(previous, current).summary()
        assert "modified" in summary
        assert "locked" in summary

    def test_edited_excludes_unchanged_and_locked(self) -> None:
        previous = make_document()
        current = make_document(revision=1)
        current.clauses[2].body = "Changed."
        diff = diff_sow(previous, current)
        assert {c.number for c in diff.edited} == {"3"}
        assert {c.number for c in diff.preserved} == {"2"}


class TestOfflineRevision:
    def test_records_the_request_without_fabricating_edits(self) -> None:
        """The offline engine cannot reason about an instruction, so it must not pretend to."""
        previous = make_document()
        revised = legal_revision_offline(
            previous.model_dump(mode="json"),
            "Make the liability cap mutual",
            {},
            "",
            "EU",
        )
        diff = diff_sow(previous, revised)

        assert revised.revision == previous.revision + 1
        assert {c.number for c in diff.preserved} == {"2"}
        # Nothing that existed was altered or dropped.
        assert not any(c.change in ("modified", "removed") for c in diff.changes)
        annex = revised.clauses[-1]
        assert "Make the liability cap mutual" in annex.body

    def test_appends_rather_than_renumbering(self) -> None:
        previous = make_document()
        revised = legal_revision_offline(previous.model_dump(mode="json"), "x", {}, "", "EU")
        assert revised.clauses[-1].number == "4"
        assert [c.number for c in revised.clauses[:3]] == ["1", "2", "3"]

    def test_handles_decimal_numbering(self) -> None:
        previous = make_document()
        previous.clauses.append(SOWClause(number="3.2", heading="Notice", body="Notice text."))
        revised = legal_revision_offline(previous.model_dump(mode="json"), "x", {}, "", "EU")
        assert revised.clauses[-1].number == "4"

    def test_records_the_revision_in_the_notes(self) -> None:
        previous = make_document()
        revised = legal_revision_offline(
            previous.model_dump(mode="json"), "Reduce payment milestones to three", {}, "", "EU"
        )
        assert any("Reduce payment milestones" in note for note in revised.compliance_notes)


class TestRevisionRendering:
    def test_diff_markdown_shows_before_and_after(self) -> None:
        from sowsprint.export.sow_markdown import render_sow_diff

        previous = make_document()
        current = make_document(revision=1)
        current.clauses[2].body = "Mutual termination on thirty days notice."
        rendered = render_sow_diff(diff_sow(previous, current))

        assert "Revision 0 → 1" in rendered
        assert "**Before**" in rendered
        assert "**After**" in rendered
        assert "Mutual termination" in rendered
        assert "Locked clauses preserved" in rendered

    def test_diff_artefact_is_written(self) -> None:
        import shutil

        from sowsprint.export.bundle import render_deliverables

        previous = make_document()
        current = make_document(revision=1)
        current.clauses[2].body = "Changed body text for the revision artefact."
        run_id = "pytest-revision-artefact"
        try:
            refs = render_deliverables(
                session_id="pytest",
                run_id=run_id,
                scope=None,
                blueprint=None,
                sow=current.model_dump(mode="json"),
                critique=None,
                integrations=None,
                cost=None,
                diff=diff_sow(previous, current),
            )
            kinds = {ref["kind"] for ref in refs}
            assert "revision_markdown" in kinds
        finally:
            from sowsprint.config import ARTIFACT_DIR

            shutil.rmtree(ARTIFACT_DIR / run_id, ignore_errors=True)


class TestRevisionThroughTheSession:
    def test_revise_enforces_locks_end_to_end(
        self, settings, mini_pipeline, tmp_path
    ) -> None:
        """The whole path: a locked clause survives an instruction aimed at it (unified tracking, Phase 5)."""
        from sowsprint.agents import ScopingSession
        from sowsprint.models import SOWDocument
        from sowsprint.telemetry import tracker

        tracker.drop_ledger("pytest-revision")
        offline = settings.model_copy(update={"llm_provider": "mock"})
        session = ScopingSession("pytest-revision", settings=offline, pipeline=mini_pipeline)

        session.start(
            """# Test Platform
Build a React dashboard for 200 warehouse staff.
Our goal is faster monthly reporting for operations.
Delivery in 8 weeks. Integrate with SAP for shipment events.
Success means 20 percent faster reporting. Budget: EUR 50k.""",
            jurisdiction="EU",
        )
        assert session.last_outcome and session.last_outcome.sow is not None
        first = session.last_outcome.sow

        locked_number = first.clauses[0].number
        assert session.set_locks([locked_number], locked=True) == [locked_number]
        original_body = first.clauses[0].body

        for _event in session.revise("Rewrite the entire contract from scratch."):
            pass

        # Under unified tracking the mock candidate only rewords/rescores defects, so it is rejected and kept in
        # history while the parent remains the current working revision; the lock guarantee is checked on the candidate.
        store = session.settings.run_store
        candidate_no = store.latest_revision_number(session.run_id)
        stored = store.get_revision(session.run_id, candidate_no)
        assert stored is not None
        candidate = SOWDocument.model_validate(stored.document)
        assert candidate.revision == first.revision + 1
        restored = next(c for c in candidate.clauses if c.number == locked_number)
        assert restored.body == original_body
        assert restored.locked is True
        assert stored.status == "rejected" and "no specific defect" in stored.reason
        current = session.last_outcome.sow
        assert current is not None and current.revision == first.revision, "a rejected candidate does not become current"

    def test_a_revised_candidate_is_persisted_and_a_failed_reaudit_inherits_nothing(
        self, settings, mini_pipeline, monkeypatch
    ) -> None:
        """AI-REPAIR-01 C + revision persistence; unified tracking rejects a reworded-only candidate (Phase 5)."""
        from sowsprint.agents import ScopingSession
        from sowsprint.models import SOWDocument
        from sowsprint.telemetry import tracker

        tracker.drop_ledger("pytest-revision-c")
        offline = settings.model_copy(update={"llm_provider": "mock"})
        session = ScopingSession("pytest-revision-c", settings=offline, pipeline=mini_pipeline)
        session.start(
            """# Test Platform
Build a React dashboard for 200 warehouse staff.
Our goal is faster monthly reporting for operations.
Delivery in 8 weeks. Integrate with SAP for shipment events.
Success means 20 percent faster reporting. Budget: EUR 50k.""",
            jurisdiction="EU",
        )
        first = session.last_outcome.sow
        assert first is not None
        store = session.settings.run_store
        for _event in session.revise("Clarify the reporting goal in clause 1."):
            pass
        revised = session.last_outcome.sow
        assert revised is not None and revised.revision == first.revision, "the parent stays current"
        candidate_no = store.latest_revision_number(session.run_id)
        stored = store.get_revision(session.run_id, candidate_no)
        assert stored is not None, "the revised candidate was not saved as a revision"
        candidate = SOWDocument.model_validate(stored.document)
        assert candidate.revision == first.revision + 1
        assert stored.snapshot_hash
        assert stored.audit_passed is not None
        assert stored.audit_report.get("findings") is not None
        assert stored.status == "rejected" and "no specific defect" in stored.reason
        assert stored.document and stored.parent_digest, "the revision keeps its document and parent digest"

        # The re-audit of the next revision is unavailable: it must start unverified, with no inherited pass.
        def unavailable(_state):
            raise RuntimeError("critic unavailable")

        monkeypatch.setattr(session.nodes, "critic", unavailable)
        for _event in session.revise("Clarify the delivery milestone dates."):
            pass
        third_no = store.latest_revision_number(session.run_id)
        assert third_no > candidate_no
        stored_third = store.get_revision(session.run_id, third_no)
        assert stored_third is not None, "the unverified candidate must be kept in history"
        assert stored_third.audit_passed is None
        assert stored_third.audit_report["audit_status"] == "ERROR"
        assert stored_third.audit_report["findings"] is None
        assert stored_third.audit_report["findings_complete"] is False
        assert stored_third.status == "rejected" and "fresh audit" in stored_third.reason
        parent_row = store.get_revision(session.run_id, int(revised.revision) + 1)
        assert parent_row is not None
        assert stored_third.parent_digest == parent_row.snapshot_hash
        current = session.last_outcome.sow
        assert current is not None and current.revision == revised.revision
        assert session.last_outcome.critique is not None, "the parent keeps its own critique"
        assert "revision_rejected_reason" in dict(session.state)
        kept = store.get_revision(session.run_id, candidate_no)
        assert kept is not None and kept.snapshot_hash == stored.snapshot_hash

    def test_set_locks_reports_only_real_changes(
        self, settings, mini_pipeline
    ) -> None:
        from sowsprint.agents import ScopingSession
        from sowsprint.telemetry import tracker

        tracker.drop_ledger("pytest-locks")
        offline = settings.model_copy(update={"llm_provider": "mock"})
        session = ScopingSession("pytest-locks", settings=offline, pipeline=mini_pipeline)
        session.start(
            """# Test Platform
Build a React dashboard for 200 warehouse staff.
Our goal is faster monthly reporting for operations.
Delivery in 8 weeks. Integrate with SAP for shipment events.
Success means 20 percent faster reporting. Budget: EUR 50k.""",
            jurisdiction="EU",
        )
        number = session.last_outcome.sow.clauses[0].number

        assert session.set_locks([number], locked=True) == [number]
        # Locking an already-locked clause is not a change.
        assert session.set_locks([number], locked=True) == []
        assert session.set_locks(["999"], locked=True) == []
        assert session.set_locks([number], locked=False) == [number]


class TestFailedReauditCannotInheritAPass:
    def _session(self, settings, mini_pipeline, session_id="pytest-revision-ar11"):
        from sowsprint.agents import ScopingSession
        from sowsprint.telemetry import tracker

        tracker.drop_ledger(session_id)
        offline = settings.model_copy(update={"llm_provider": "mock"})
        session = ScopingSession(session_id, settings=offline, pipeline=mini_pipeline)
        session.start(
            """# Test Platform
Build a React dashboard for 200 warehouse staff.
Our goal is faster monthly reporting for operations.
Delivery in 8 weeks. Integrate with SAP for shipment events.
Success means 20 percent faster reporting. Budget: EUR 50k.""",
            jurisdiction="EU",
        )
        return session

    def test_an_invalid_or_missing_audit_report_does_not_keep_the_old_pass(self, settings, mini_pipeline, monkeypatch) -> None:
        session = self._session(settings, mini_pipeline)
        # an audit update without a critique (invalid response / halted critic) must not fall back to the old report
        monkeypatch.setattr(session.nodes, "critic", lambda _state: {"events": []})
        for _event in session.revise("Clarify the reporting goal."):
            pass
        current = session.last_outcome.sow
        assert current is not None
        assert session.last_outcome.critique is not None, "the parent keeps its own critique, not the candidate's"
        candidate = session.settings.run_store.get_revision(session.run_id, int(current.revision) + 2)
        assert candidate is not None and candidate.audit_passed is None, "the new candidate is unverified"
        assert "revision_rejected_reason" in dict(session.state), "the candidate was rejected, the parent stays current"

    def test_a_degraded_audit_leaves_the_new_revision_unverified(self, settings, mini_pipeline, monkeypatch) -> None:
        session = self._session(settings, mini_pipeline, "pytest-revision-ar11-degraded")
        monkeypatch.setattr(session.nodes, "critic", lambda _state: {
            "critique": {"passed": True, "degraded": True, "findings": [], "quality_score": 1.0,
                         "summary": "offline fallback", "attempt": 0},
            "events": [],
        })
        for _event in session.revise("Clarify the reporting goal."):
            pass
        current = session.last_outcome.sow
        assert current is not None
        candidate = session.settings.run_store.get_revision(session.run_id, int(current.revision) + 2)
        assert candidate is not None and candidate.audit_passed is None, "a degraded audit cannot verify the candidate"
        assert "revision_rejected_reason" in dict(session.state)

    def test_an_empty_or_summaryless_report_cannot_verify_the_revision(self, settings, mini_pipeline, monkeypatch) -> None:
        session = self._session(settings, mini_pipeline, "pytest-revision-ar11-empty")
        monkeypatch.setattr(session.nodes, "critic", lambda _state: {
            "critique": {"passed": True, "findings": [], "summary": ""}, "events": [],
        })
        for _event in session.revise("Clarify the reporting goal."):
            pass
        current = session.last_outcome.sow
        assert current is not None
        candidate = session.settings.run_store.get_revision(session.run_id, int(current.revision) + 2)
        assert candidate is not None and candidate.audit_passed is None, "an empty report cannot verify the candidate"
        assert "revision_rejected_reason" in dict(session.state)


class TestRestartAfterACorrection:
    """AR-15: a restored session continues from the corrected revision; replay does not duplicate revisions."""

    def test_a_restored_session_continues_from_the_corrected_revision(self, settings, mini_pipeline) -> None:
        """After a restart the session continues from the last accepted working revision (Phase 5)."""
        from sowsprint.agents import ScopingSession
        from sowsprint.models import SOWDocument
        from sowsprint.telemetry import tracker

        session_id = "pytest-revision-restart"
        tracker.drop_ledger(session_id)
        offline = settings.model_copy(update={"llm_provider": "mock"})
        session = ScopingSession(session_id, settings=offline, pipeline=mini_pipeline)
        session.start(
            """# Test Platform
Build a React dashboard for 200 warehouse staff.
Our goal is faster monthly reporting for operations.
Delivery in 8 weeks. Integrate with SAP for shipment events.
Success means 20 percent faster reporting. Budget: EUR 50k.""",
            jurisdiction="EU",
        )
        store = session.settings.run_store
        initial_revision = int(session.last_outcome.sow.revision)
        for _event in session.revise("Clarify the reporting goal in clause 1."):
            pass
        corrected = session.last_outcome.sow
        assert corrected is not None and int(corrected.revision) == initial_revision, "parent stays current"

        # a new process reads the run by its id and continues from the last accepted revision
        restored = ScopingSession.restore(session.run_id, settings=offline, pipeline=mini_pipeline,
                                          session_id=session_id)
        state = dict(restored.state)
        assert int(state["draft_sow"]["revision"]) == int(corrected.revision)
        assert state.get("critique") is not None

        latest_before = store.latest_revision_number(session.run_id)
        for _event in restored.revise("Clarify the delivery milestone dates."):
            pass
        later_no = store.latest_revision_number(session.run_id)
        assert later_no > latest_before, "the next candidate must not overwrite the earlier one"
        later = store.get_revision(session.run_id, later_no)
        assert later is not None
        later_doc = SOWDocument.model_validate(later.document)
        expected_revision = max(int(corrected.revision), latest_before - 1) + 1
        assert int(later_doc.revision) == expected_revision, "the next candidate continues above existing history"
        assert int(later_doc.revision) > int(corrected.revision)
        earlier = store.get_revision(session.run_id, int(corrected.revision) + 1)
        assert earlier is not None
        assert earlier.snapshot_hash != later.snapshot_hash, "the next revision must not overwrite the earlier one"

class TestCumulativeCostAcrossRestore:
    """The run's recorded cost includes spend from a previous process and is not reset (#311)."""

    def test_restored_session_continues_the_recorded_cost(self, settings, mini_pipeline) -> None:
        from sowsprint.agents import ScopingSession
        from sowsprint.telemetry import tracker

        session_id = "pytest-cost-restore"
        tracker.drop_ledger(session_id)
        offline = settings.model_copy(update={"llm_provider": "mock"})
        session = ScopingSession(session_id, settings=offline, pipeline=mini_pipeline)
        session.start(
            """# Test Platform
Build a React dashboard for 200 warehouse staff.
Our goal is faster monthly reporting for operations.
Delivery in 8 weeks. Integrate with SAP for shipment events.
Success means 20 percent faster reporting. Budget: EUR 50k.""",
            jurisdiction="EU",
        )
        store = session.settings.run_store
        record = store.get_run(session.run_id, scope=getattr(session, "customer_scope", None))
        assert record is not None, "the run record is saved after start"
        record.cost_usd = 1.25
        store.save_run(record)

        restored = ScopingSession.restore(session.run_id, settings=offline, pipeline=mini_pipeline,
                                          session_id=session_id)
        assert restored._cost_baseline == 1.25, "the recorded spend is loaded as the baseline"
        restored._persist_run(restored.snapshot())
        after = store.get_run(session.run_id, scope=getattr(session, "customer_scope", None))
        assert after is not None and after.cost_usd >= 1.25, "the restored process keeps the earlier spend"


    def test_the_exported_report_includes_the_persisted_cost(self, settings, mini_pipeline) -> None:
        import json
        import shutil

        from sowsprint.agents import ScopingSession
        from sowsprint.config import ARTIFACT_DIR
        from sowsprint.telemetry import tracker

        session_id = "pytest-cost-export"
        tracker.drop_ledger(session_id)
        offline = settings.model_copy(update={"llm_provider": "mock"})
        session = ScopingSession(session_id, settings=offline, pipeline=mini_pipeline)
        session.start(
            """# Test Platform
Build a React dashboard for 200 warehouse staff.
Our goal is faster monthly reporting for operations.
Delivery in 8 weeks. Integrate with SAP for shipment events.
Success means 20 percent faster reporting. Budget: EUR 50k.""",
            jurisdiction="EU",
        )
        store = session.settings.run_store
        record = store.get_run(session.run_id, scope=getattr(session, "customer_scope", None))
        assert record is not None
        record.cost_usd = 2.0
        store.save_run(record)
        restored = ScopingSession.restore(session.run_id, settings=offline, pipeline=mini_pipeline,
                                          session_id=session_id)
        try:
            restored._render_artifacts(dict(restored.state))
            report = json.loads((ARTIFACT_DIR / restored.run_id / "run_report.json").read_text())
            assert float((report.get("cost") or {}).get("cost_usd") or 0.0) >= 2.0, (
                "the exported report must include the persisted spend"
            )
        finally:
            shutil.rmtree(ARTIFACT_DIR / restored.run_id, ignore_errors=True)
