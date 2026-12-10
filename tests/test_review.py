"""Reviewer decisions and the inspection that has to come before one.

A decision button with nothing behind it is a signature on an unseen document. The rules tested here
are the ones that make a decision mean something later:

* it names the revision and snapshot it was taken against;
* every finding shown before it resolved to a span that exists in that revision;
* approval is refused when a blocking finding cannot be inspected, and refused by the **same**
  publication policy that gates provisioning — one rule, not two that can disagree.
"""

from __future__ import annotations

import pytest

from sowsprint.rag.resolve import Citation, Resolution, ResolutionStatus
from sowsprint.review import (
    Decision,
    DecisionRequest,
    InspectionResult,
    ReviewError,
    approval_available,
    describe_decision,
    record_decision,
)
from sowsprint.storage.store import (
    DecisionKind,
    DecisionRecord,
    RevisionRecord,
    RunRecord,
    RunStore,
)


@pytest.fixture
def store(tmp_path) -> RunStore:
    return RunStore.sqlite(str(tmp_path / "review.db"))


@pytest.fixture
def run(store: RunStore) -> RunRecord:
    record = RunRecord(run_id="run-1", title="Contract", owner_id="owner", reviewer_id="rev-1")
    store.save_run(record)
    return record


def _revision(*, passed: bool | None = True, mode: str = "dry_run", number: int = 1) -> RevisionRecord:
    return RevisionRecord(
        run_id="run-1",
        number=number,
        snapshot_hash=f"snapshot-{number}-abcdef",
        audit_passed=passed,
        mode=mode,
        audit_report={"audit_id": "audit-1", "findings": []},
    )


def _inspectable() -> InspectionResult:
    good = Resolution(Citation("c1", "1"), ResolutionStatus.EXACT, text="quote", payload={"citation": "Clause 1"})
    return InspectionResult("c1", "detail", "high", "supported", supporting=[(Citation("c1", "1"), good)])


def _unresolved() -> InspectionResult:
    return InspectionResult("c2", "detail", "high", "missing_evidence")


class TestDecisionsAreBoundToARevision:
    def test_an_acceptance_records_the_revision_and_snapshot(self, store, run) -> None:
        revision = _revision(number=3)
        record = record_decision(
            store, run, revision, DecisionRequest(Decision.ACCEPT, "anna"), inspection=[_inspectable()]
        )
        assert record.revision == 3
        assert record.snapshot_hash == revision.snapshot_hash
        assert record.actor_id == "anna"
        assert record.decision == DecisionKind.APPROVE.value

    def test_it_is_persisted(self, store, run) -> None:
        revision = _revision(number=2)
        record_decision(store, run, revision, DecisionRequest(Decision.ACCEPT, "anna"), inspection=[_inspectable()])
        assert store.get_decision("run-1", 2) is not None

    def test_a_later_revision_does_not_inherit_the_decision(self, store, run) -> None:
        record_decision(store, run, _revision(number=1), DecisionRequest(Decision.ACCEPT, "anna"), inspection=[_inspectable()])
        assert store.get_decision("run-1", 2) is None

    def test_an_anonymous_decision_is_refused(self, store, run) -> None:
        with pytest.raises(ReviewError, match="reviewer"):
            record_decision(store, run, _revision(), DecisionRequest(Decision.ACCEPT, ""), inspection=[])


class TestApprovalIsBlockedWhenItShouldBe:
    def test_a_blocking_unresolved_finding_blocks_acceptance(self, store, run) -> None:
        """Approving evidence nobody can inspect is not an approval."""
        with pytest.raises(ReviewError, match="source span"):
            record_decision(
                store, run, _revision(), DecisionRequest(Decision.ACCEPT, "anna"), inspection=[_unresolved()]
            )

    def test_a_failed_audit_blocks_acceptance(self, store, run) -> None:
        with pytest.raises(ReviewError):
            record_decision(
                store, run, _revision(passed=False), DecisionRequest(Decision.ACCEPT, "anna"), inspection=[]
            )

    def test_a_flag_is_still_recorded_when_evidence_is_broken(self, store, run) -> None:
        """Blocking an approval is not blocking the reviewer from saying something is wrong."""
        record = record_decision(
            store, run, _revision(), DecisionRequest(Decision.FLAG, "anna", "needs work"), inspection=[_unresolved()]
        )
        assert record.decision == DecisionKind.REJECT.value

    def test_a_requested_revision_is_a_rejection_not_an_approval(self, store, run) -> None:
        record = record_decision(
            store, run, _revision(), DecisionRequest(Decision.REQUEST_REVISION, "anna", "clause 4"), inspection=[]
        )
        assert record.decision != DecisionKind.APPROVE.value


class TestTheSameRuleAsPublication:
    def test_approval_availability_matches_the_service(self, store, run) -> None:
        """Two places computing the same rule is how a button ends up enabled for a refused action."""
        revision = _revision(passed=False)
        available, reason = approval_available(revision=revision, inspection=[])
        assert not available
        assert reason
        with pytest.raises(ReviewError):
            record_decision(store, run, revision, DecisionRequest(Decision.ACCEPT, "anna"), inspection=[])

    def test_a_clean_revision_offers_approval(self) -> None:
        available, reason = approval_available(revision=_revision(), inspection=[_inspectable()])
        assert available
        assert reason == ""

    def test_an_uninspectable_finding_makes_approval_unavailable(self) -> None:
        available, reason = approval_available(revision=_revision(), inspection=[_unresolved()])
        assert not available
        assert "resolve" in reason


class TestDescribingADecision:
    def test_the_description_names_who_what_and_which_revision(self) -> None:
        record = DecisionRecord("run-1", 4, "snap-abcdef123456", "dry_run", "anna", "approve", note="ok")
        described = describe_decision(record)
        assert "anna" in described
        assert "revision 4" in described
        assert "approved" in described

    def test_a_rejection_is_described_as_one(self) -> None:
        record = DecisionRecord("run-1", 2, "snap", "live", "bob", "reject")
        assert "rejected" in describe_decision(record)


class TestLabelsAreWording:
    def test_only_acceptance_blocks_approval(self) -> None:
        assert Decision.ACCEPT.blocks_approval
        assert not Decision.FLAG.blocks_approval
        assert not Decision.REQUEST_REVISION.blocks_approval

    def test_every_decision_has_a_reader_facing_label(self) -> None:
        for decision in (Decision.ACCEPT, Decision.FLAG, Decision.REQUEST_REVISION):
            assert decision.label[0].isupper()
            assert "_" not in decision.label
