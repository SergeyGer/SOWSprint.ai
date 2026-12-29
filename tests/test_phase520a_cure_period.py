"""Phase 5.20A OD-3 deterministic Clause 15.1 cure-period boundary tests."""

from __future__ import annotations

from datetime import datetime

from sowsprint.review import scenario_b_rules as rules


def _berlin(value: str) -> datetime:
    return datetime.fromisoformat(value)


def test_receipt_and_send_on_different_days_use_documented_receipt() -> None:
    schedule = rules.cure_period_schedule(
        "2026-01-10", send_at="2026-01-01"
    )
    assert schedule["started"] is True
    assert schedule["cure_start_date"] == "2026-01-11"
    assert schedule["day_30_date"] == "2026-02-09"
    assert schedule["expiry_at"] == "2026-02-10T00:00:00+01:00"
    # The send date would have produced a different period, so it is not the trigger.
    assert schedule["send_at"] == "2026-01-01"
    assert schedule["reason"] == "cure period starts on the calendar day following documented receipt"


def test_no_confirmed_receipt_does_not_start_or_allow_termination() -> None:
    for kwargs in (
        {"receipt_at": None},
        {"receipt_at": "2026-01-10", "receipt_documented": False},
    ):
        receipt_at = kwargs.pop("receipt_at")
        result = rules.cure_period_schedule(receipt_at, **kwargs)
        assert result["started"] is False
        assert result["expiry_at"] is None
        assert "no documented receipt" in result["reason"]
        eligibility = rules.cure_termination_eligibility(receipt_at, **kwargs)
        assert eligibility["termination_allowed"] is False
        assert eligibility["automatic_termination"] is False


def test_thirtieth_day_expiry_is_midnight_after_day_30() -> None:
    schedule = rules.cure_period_schedule("2026-01-01")
    assert schedule["cure_start_date"] == "2026-01-02"
    assert schedule["day_30_date"] == "2026-01-31"
    assert schedule["expiry_at"] == "2026-02-01T00:00:00+01:00"
    assert schedule["expiry_utc"] == "2026-01-31T23:00:00+00:00"
    assert schedule["calendar_days"] == 30
    # At exactly expiry the breach is no longer curable within the period.
    at_expiry = rules.cure_termination_eligibility(
        "2026-01-01",
        cured_at="2026-02-01T00:00:00+01:00",
        termination_notice_at="2026-02-01T00:00:01+01:00",
    )
    assert at_expiry["timely_cure"] is False
    assert at_expiry["termination_allowed"] is True


def test_weekends_are_counted_as_calendar_days_not_moved() -> None:
    # Day 30 (2026-01-31) is a Saturday and expiry falls at Sunday 00:00.
    schedule = rules.cure_period_schedule("2026-01-01")
    expiry = _berlin(schedule["expiry_at"])
    assert schedule["day_30_date"] == "2026-01-31"
    assert expiry.strftime("%A") == "Sunday"
    assert expiry.isoformat() == "2026-02-01T00:00:00+01:00"
    assert schedule["weekend_or_holiday_adjustment"] is False


def test_dst_change_keeps_local_midnight_deadline() -> None:
    spring = rules.cure_period_schedule("2026-03-01")
    assert spring["day_30_date"] == "2026-03-31"
    assert spring["expiry_at"] == "2026-04-01T00:00:00+02:00"
    assert spring["expiry_utc"] == "2026-03-31T22:00:00+00:00"
    autumn = rules.cure_period_schedule("2026-10-01")
    assert autumn["day_30_date"] == "2026-10-31"
    assert autumn["expiry_at"] == "2026-11-01T00:00:00+01:00"
    assert autumn["expiry_utc"] == "2026-10-31T23:00:00+00:00"


def test_timely_cure_prevents_material_breach_termination() -> None:
    eligible = rules.cure_termination_eligibility(
        "2026-01-01",
        cured_at="2026-01-31T23:59:59+01:00",
        termination_notice_at="2026-02-01T00:00:01+01:00",
    )
    assert eligible["timely_cure"] is True
    assert eligible["breach_uncured_at_expiry"] is False
    assert eligible["termination_allowed"] is False
    assert "cured before" in eligible["reason"]


def test_expiry_does_not_automatically_terminate_and_notice_must_be_separate() -> None:
    expiry_only = rules.cure_termination_eligibility("2026-01-01")
    assert expiry_only["breach_uncured_at_expiry"] is True
    assert expiry_only["automatic_termination"] is False
    assert expiry_only["separate_written_notice_required"] is True
    assert expiry_only["termination_allowed"] is False
    assert "separate written termination notice required" in expiry_only["reason"]
    early_notice = rules.cure_termination_eligibility(
        "2026-01-01", termination_notice_at="2026-01-31T23:59:59+01:00"
    )
    assert early_notice["termination_allowed"] is False
    assert "before the cure period expired" in early_notice["reason"]
    after_expiry = rules.cure_termination_eligibility(
        "2026-01-01", termination_notice_at="2026-02-01T00:00:00+01:00"
    )
    assert after_expiry["termination_allowed"] is True
    assert after_expiry["automatic_termination"] is False
    assert after_expiry["separate_written_notice_required"] is True
