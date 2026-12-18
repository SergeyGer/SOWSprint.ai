"""Approval alone is not a provisioning confirmation; the confirmation is bound to the revision (#298)."""

from __future__ import annotations

import pytest

from sowsprint.provisioning import ProvisioningLedger
from sowsprint.review.workflow import ApprovalLedger


def test_approval_alone_does_not_authorise_provisioning(tmp_path) -> None:
    approvals = ApprovalLedger(tmp_path / "approvals.db")
    confirmations = ProvisioningLedger(tmp_path / "provisioning.db")
    approvals.record(review_id="run-1", revision="snap-1", reviewer="Maya Chen")
    assert not confirmations.confirmed("run-1", "snap-1")


def test_confirmation_is_explicit_named_bound_to_the_revision_and_survives_a_restart(tmp_path) -> None:
    ledger = ProvisioningLedger(tmp_path / "provisioning.db")
    with pytest.raises(ValueError):
        ledger.confirm(run_id="run-1", revision="snap-1", reviewer="  ", destinations=["jira"])
    with pytest.raises(ValueError):
        ledger.confirm(run_id="run-1", revision="snap-1", reviewer="Maya Chen", destinations=[])
    record = ledger.confirm(run_id="run-1", revision="snap-1", reviewer="Maya Chen",
                            destinations=["jira", "notion"])
    assert record.reviewer == "Maya Chen" and record.destinations == ("jira", "notion")
    # a fresh instance on the same file still sees it
    assert ProvisioningLedger(tmp_path / "provisioning.db").confirmed("run-1", "snap-1")
    # a different revision is not covered
    assert not ledger.confirmed("run-1", "snap-2")


def test_a_changed_revision_makes_the_confirmation_stale(tmp_path) -> None:
    ledger = ProvisioningLedger(tmp_path / "provisioning.db")
    ledger.confirm(run_id="run-1", revision="snap-1", reviewer="Maya Chen", destinations=["jira"])
    assert ledger.confirmed("run-1", "snap-1")
    assert not ledger.confirmed("run-1", "snap-2")
    assert ledger.latest("run-1", "snap-2") is None
    assert ledger.latest("run-1").revision == "snap-1"


def test_repeating_a_confirmation_does_not_overwrite_the_first(tmp_path) -> None:
    ledger = ProvisioningLedger(tmp_path / "provisioning.db")
    first = ledger.confirm(run_id="run-1", revision="snap-1", reviewer="Maya Chen", destinations=["jira"])
    second = ledger.confirm(run_id="run-1", revision="snap-1", reviewer="Someone Else", destinations=["notion"])
    assert second.reviewer == first.reviewer == "Maya Chen"
    assert second.destinations == ("jira",)
