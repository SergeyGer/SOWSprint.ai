"""Bounded reconciliation and the publication gate.

RAG-103C. Three properties carry the acceptance criteria:

* a **contradiction blocks live provisioning**, and the reason names it rather than "not approved";
* a **human override is recorded as an override** and never converts a machine result into
  Supported;
* **an approval binds to a snapshot**, so a re-run of verification invalidates it.

The reconciliation loop itself is tested for what it must *not* do: change a locked clause, run
forever, or report success when it ran out of budget.
"""

from __future__ import annotations

import pytest

from sowsprint.policy import BlockCode, PublicationMode, evaluate_publication
from sowsprint.rag.claims import Claim, EvidenceClass, Modality
from sowsprint.rag.verification import ClaimStatus, ClaimVerdict, VerificationReport
from sowsprint.reconciliation import (
    DEFAULT_MAX_ATTEMPTS,
    ReconciliationResult,
    Revision,
    digest,
    flagged_clause_ids,
    reconcile,
)
from sowsprint.review import (
    OVERRIDE_PREFIX,
    Decision,
    DecisionRequest,
    ReviewError,
    describe_decision,
    is_override,
    record_decision,
    verification_snapshot_of,
)
from sowsprint.storage.store import (
    DecisionKind,
    DecisionRecord,
    RevisionRecord,
    RunRecord,
    RunStore,
)


def _claim(clause_id: str, text: str = "") -> Claim:
    return Claim(
        claim_id=f"{clause_id}-1",
        chunk_id=clause_id,
        actor="Supplier",
        action="pay",
        obj=text or "within 30 days",
        modality=Modality.MANDATORY,
        evidence_class=EvidenceClass.STATED,
        source_text=text or "The Supplier shall pay within 30 days.",
        start=0,
        end=10,
    )


def _report(statuses: dict[str, ClaimStatus]) -> VerificationReport:
    return VerificationReport(
        verdicts=[ClaimVerdict(claim=_claim(clause_id), status=status) for clause_id, status in statuses.items()]
    )


class TestBoundedReconciliation:
    def test_a_flagged_clause_is_rewritten(self) -> None:
        result = reconcile(
            [Revision("c1", "broken")],
            verify=lambda revs: _report({"c1": ClaimStatus.CONTRADICTED}),
            rewrite=lambda revision, verdicts: "fixed",
        )
        assert result.rewritten == ["c1"]

    def test_the_loop_stops_when_verification_is_clean(self) -> None:
        state = {"calls": 0}

        def verify(revs):
            state["calls"] += 1
            status = ClaimStatus.SUPPORTED if any(r.text == "fixed" for r in revs) else ClaimStatus.CONTRADICTED
            return _report({"c1": status})

        result = reconcile(
            [Revision("c1", "broken")],
            verify=verify,
            rewrite=lambda revision, verdicts: "fixed",
        )
        assert result.attempts == 1
        assert not result.blocking

    def test_the_budget_is_bounded(self) -> None:
        """An unbounded repair loop is how a drafting step becomes a cost incident."""
        result = reconcile(
            [Revision("c1", "broken")],
            verify=lambda revs: _report({"c1": ClaimStatus.CONTRADICTED}),
            rewrite=lambda revision, verdicts: f"{revision.text} more",
        )
        assert result.attempts <= DEFAULT_MAX_ATTEMPTS

    def test_running_out_of_budget_is_reported_not_hidden(self) -> None:
        result = reconcile(
            [Revision("c1", "broken")],
            verify=lambda revs: _report({"c1": ClaimStatus.CONTRADICTED}),
            rewrite=lambda revision, verdicts: f"{revision.text} more",
        )
        assert result.exhausted
        assert result.blocking

    def test_a_rewrite_that_changes_nothing_ends_the_loop(self) -> None:
        """Another attempt would produce the same nothing, so the loop stops after one."""
        result = reconcile(
            [Revision("c1", "broken")],
            verify=lambda revs: _report({"c1": ClaimStatus.CONTRADICTED}),
            rewrite=lambda revision, verdicts: revision.text,
        )
        assert result.attempts == 1
        assert result.rewritten == []


class TestLockedClausesAreUntouched:
    def test_a_locked_clause_is_never_rewritten(self) -> None:
        result = reconcile(
            [Revision("c1", "broken"), Revision("c2", "agreed", locked=True)],
            verify=lambda revs: _report({"c1": ClaimStatus.CONTRADICTED, "c2": ClaimStatus.CONTRADICTED}),
            rewrite=lambda revision, verdicts: "rewritten",
            locked_ids={"c2"},
        )
        assert "c2" not in result.rewritten
        assert [r.text for r in result.revisions if r.clause_id == "c2"] == ["agreed"]

    def test_the_text_is_byte_for_byte_identical(self) -> None:
        """Not "meaning-preserved": a reformat of an agreed clause is a change nobody approved."""
        before = "  The Supplier shall pay within 30 days.  "
        result = reconcile(
            [Revision("c1", "broken"), Revision("c2", before, locked=True)],
            verify=lambda revs: _report({"c1": ClaimStatus.CONTRADICTED}),
            rewrite=lambda revision, verdicts: "rewritten",
            locked_ids={"c2"},
        )
        assert next(r for r in result.revisions if r.clause_id == "c2").digest == digest(before)

    def test_a_changed_locked_clause_is_detectable(self) -> None:
        """The loop raises if it ever happens; this pins the check that would notice."""
        result = ReconciliationResult(
            revisions=[Revision("c1", "changed", locked=True)],
            attempts=1,
            original_digests={"c1": digest("agreed")},
        )
        assert result.preserved({"c1"}) == ["c1"]

    def test_an_unchanged_locked_clause_reports_nothing(self) -> None:
        result = ReconciliationResult(
            revisions=[Revision("c1", "agreed", locked=True)],
            attempts=1,
            original_digests={"c1": digest("agreed")},
        )
        assert result.preserved({"c1"}) == []

    def test_only_contradictions_are_flagged_for_rewriting(self) -> None:
        """Rewriting cannot produce evidence; churning the document would not improve the verdict."""
        report = _report(
            {
                "c1": ClaimStatus.CONTRADICTED,
                "c2": ClaimStatus.MISSING_EVIDENCE,
                "c3": ClaimStatus.UNSUPPORTED,
            }
        )
        assert flagged_clause_ids(report) == ["c1"]


class TestTheGate:
    def test_a_contradiction_blocks_live_publication(self) -> None:
        decision = evaluate_publication(review_outstanding=0,
            mode=PublicationMode.LIVE, audit_passed=True, approved=True, verification_contradicted=1
        )
        assert not decision.allowed
        assert decision.code is BlockCode.VERIFICATION_CONTRADICTED

    def test_the_reason_names_verification_not_approval(self) -> None:
        decision = evaluate_publication(review_outstanding=0,
            mode=PublicationMode.LIVE, audit_passed=True, approved=True, verification_contradicted=1
        )
        assert "contradict" in decision.reason.lower()

    def test_incomplete_verification_blocks(self) -> None:
        """\"Nothing was contradicted\" is a statement about a check that did not run."""
        decision = evaluate_publication(review_outstanding=0,
            mode=PublicationMode.LIVE,
            audit_passed=True,
            approved=True,
            verification_complete=False,
        )
        assert not decision.allowed
        assert decision.code is BlockCode.VERIFICATION_INCOMPLETE

    def test_a_clean_verification_does_not_block(self) -> None:
        assert evaluate_publication(review_outstanding=0,
            mode=PublicationMode.LIVE, audit_passed=True, approved=True
        ).allowed

    def test_dry_run_is_never_blocked(self) -> None:
        """It writes nothing, and refusing to validate a plan removes the safe operation."""
        assert evaluate_publication(review_outstanding=0,
            mode=PublicationMode.DRY_RUN,
            audit_passed=True,
            approved=True,
            verification_contradicted=5,
        ).allowed


class TestHumanOverride:
    @pytest.fixture
    def store(self, tmp_path) -> RunStore:
        return RunStore.sqlite(str(tmp_path / "review.db"))

    @pytest.fixture
    def run(self, store: RunStore) -> RunRecord:
        record = RunRecord(run_id="run-1", title="Contract", owner_id="owner")
        store.save_run(record)
        return record

    def _revision(self, **kwargs) -> RevisionRecord:
        defaults = {
            "run_id": "run-1",
            "number": 1,
            "snapshot_hash": "snapshot-abcdef",
            "audit_passed": True,
            "mode": "live",
            "audit_report": {"audit_id": "audit-1", "findings": []},
        }
        defaults.update(kwargs)
        return RevisionRecord(**defaults)

    def test_a_blocked_acceptance_raises_without_an_override(self, store, run) -> None:
        revision = self._revision(audit_passed=False)
        with pytest.raises(ReviewError):
            record_decision(store, run, revision, DecisionRequest(Decision.ACCEPT, "anna"), inspection=[])

    def test_an_override_with_a_reason_is_recorded(self, store, run) -> None:
        revision = self._revision(audit_passed=False)
        record = record_decision(
            store,
            run,
            revision,
            DecisionRequest(
                Decision.ACCEPT,
                "anna",
                override=True,
                override_reason="accepted risk, tracked in LEGAL-42",
            ),
            inspection=[],
        )
        assert is_override(record)

    def test_an_override_without_a_reason_is_refused(self, store, run) -> None:
        """An override without a reason is an approval with extra steps."""
        revision = self._revision(audit_passed=False)
        with pytest.raises(ReviewError, match="reason"):
            record_decision(
                store, run, revision, DecisionRequest(Decision.ACCEPT, "anna", override=True), inspection=[]
            )

    def test_the_override_is_logged_as_its_own_event(self, store, run) -> None:
        """\"Logged separately\" — a reader can find overrides without parsing decision notes."""
        revision = self._revision(audit_passed=False)
        record_decision(
            store,
            run,
            revision,
            DecisionRequest(Decision.ACCEPT, "anna", override=True, override_reason="risk accepted"),
            inspection=[],
        )
        events = store.list_events("run-1")
        assert any(event.action == "verification_override" for event in events)

    def test_the_decision_is_still_a_rejection_of_the_machine_result(self, store, run) -> None:
        """An override never converts a machine result into Supported; it is a human decision."""
        revision = self._revision(audit_passed=False)
        record = record_decision(
            store,
            run,
            revision,
            DecisionRequest(Decision.ACCEPT, "anna", override=True, override_reason="risk accepted"),
            inspection=[],
        )
        assert record.decision == DecisionKind.APPROVE.value
        assert OVERRIDE_PREFIX in record.note

    def test_the_description_says_override(self, store, run) -> None:
        record = DecisionRecord("run-1", 1, "snap", "live", "anna", "approve", note=f"{OVERRIDE_PREFIX}: why")
        assert "OVERRIDE" in describe_decision(record)


class TestApprovalBindsToASnapshot:
    def test_the_snapshot_is_recorded_with_the_decision(self) -> None:
        request = DecisionRequest(Decision.ACCEPT, "anna", verification_snapshot="verify-123")
        assert request.verification_snapshot == "verify-123"

    def test_a_recorded_snapshot_is_readable_back(self) -> None:
        record = DecisionRecord(
            "run-1", 1, "snap", "live", "anna", "approve",
            note="accept: ok | verification_snapshot=verify-123",
        )
        assert verification_snapshot_of(record) == "verify-123"

    def test_an_ordinary_decision_has_no_snapshot(self) -> None:
        record = DecisionRecord("run-1", 1, "snap", "live", "anna", "approve", note="accept: ok")
        assert verification_snapshot_of(record) == ""
