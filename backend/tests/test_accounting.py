from datetime import datetime, timedelta

import pytest
from hypothesis import given, settings, strategies as st

from app.services.accounting import (TWO32, AccountingService, UnknownSession,
                                     full_counter, period_bounds)
from conftest import T0


@pytest.fixture
def acc(db, student):
    a = AccountingService(db)
    a.start_session(student.id, "SES-1", "10.77.1.5", T0)
    return a


def t(n):
    return T0 + timedelta(seconds=n)


def test_first_update_counts_from_zero(acc):
    r = acc.record_update("SES-1", 100, 1000, t(10))
    assert (r.outcome, r.delta_in, r.delta_out) == ("first", 100, 1000)


def test_normal_update_is_difference(acc):
    acc.record_update("SES-1", 100, 1000, t(10))
    r = acc.record_update("SES-1", 250, 1800, t(20))
    assert (r.outcome, r.delta_in, r.delta_out) == ("normal", 150, 800)


def test_duplicate_update_adds_nothing(acc):
    acc.record_update("SES-1", 100, 1000, t(10))
    r = acc.record_update("SES-1", 100, 1000, t(20))
    assert r.outcome == "duplicate" and r.delta_in == r.delta_out == 0


def test_out_of_order_ignored(acc):
    acc.record_update("SES-1", 500, 500, t(20))
    r = acc.record_update("SES-1", 100, 100, t(10))
    assert r.outcome == "out_of_order"


def test_counter_reset_starts_new_baseline(acc, student):
    acc.record_update("SES-1", 1000, 5000, t(10))
    r = acc.record_update("SES-1", 40, 90, t(20))       # counter dropped
    assert (r.outcome, r.delta_in, r.delta_out) == ("reset", 40, 90)
    assert acc.usage_total(student.id, T0, t(100)) == 1000 + 5000 + 40 + 90


def test_gigawords_rollover():
    assert full_counter(5, 2) == 2 * TWO32 + 5
    with pytest.raises(ValueError):
        full_counter(-1)


def test_counter_crossing_4gib_is_counted_once(acc, student):
    acc.record_update("SES-1", TWO32 - 10, 0, t(10))                 # just under 4 GiB
    acc.record_update("SES-1", 20, 0, t(20), in_giga=1)              # wrapped, giga=1
    assert acc.usage_total(student.id, T0, t(100)) == TWO32 + 20


def test_unknown_session_raises(acc):
    with pytest.raises(UnknownSession):
        acc.record_update("NOPE", 1, 1, t(1))


def test_start_session_is_idempotent(acc, student):
    a = acc.start_session(student.id, "SES-1", "10.77.1.5", T0)
    b = acc.start_session(student.id, "SES-1", "10.77.1.5", T0)
    assert a.id == b.id


def test_totals_span_sessions_and_respect_direction(acc, student):
    acc.start_session(student.id, "SES-2", "10.77.1.6", t(50))
    acc.record_update("SES-1", 100, 1000, t(10))
    acc.record_update("SES-2", 10, 20, t(60))
    assert acc.usage_total(student.id, T0, t(100)) == 1130
    assert acc.usage_total(student.id, T0, t(100), count_upload=False) == 1020
    assert acc.usage_total(student.id, T0, t(100), count_download=False) == 110


def test_totals_respect_period_window(acc, student):
    acc.record_update("SES-1", 100, 0, t(10))
    acc.record_update("SES-1", 300, 0, t(5000))
    assert acc.usage_total(student.id, T0, t(100)) == 100
    assert acc.usage_total(student.id, t(100), t(9000)) == 200


@given(st.lists(st.tuples(st.integers(0, 10**6), st.integers(0, 10**6)), min_size=1, max_size=30))
@settings(max_examples=60, deadline=None)
def test_property_total_equals_final_counter(increments):
    """For any monotone counter stream (each update delivered twice), total == final counter."""
    from app.core.db import init_db, make_engine, make_session_factory
    from app.models.user import User
    engine = make_engine("sqlite://")
    init_db(engine)
    db = make_session_factory(engine)()
    u = User(institutional_id="P-1", name="p", role="student")
    db.add(u)
    db.flush()
    a = AccountingService(db)
    a.start_session(u.id, "S-1", None, T0)
    cin = cout = 0
    for i, (din, dout) in enumerate(increments):
        cin, cout = cin + din, cout + dout
        a.record_update("S-1", cin, cout, t(i + 1))
        a.record_update("S-1", cin, cout, t(i + 1))     # duplicate delivery
    assert a.usage_total(u.id, T0, t(10_000)) == cin + cout
    db.close()


# ---- period boundaries (Asia/Kolkata = UTC+05:30) ----
def test_monthly_bounds_use_local_midnight():
    start, end, key = period_bounds(datetime(2026, 12, 2, 10, 0), "monthly", "Asia/Kolkata")
    assert key == "2026-12"
    assert start == datetime(2026, 11, 30, 18, 30)      # 1 Dec 00:00 IST
    assert end == datetime(2026, 12, 31, 18, 30)        # 1 Jan 00:00 IST


def test_local_date_differs_from_utc_date():
    # 20:00 UTC on 31 Dec is already 1 Jan in India -> next month's period
    _, _, key = period_bounds(datetime(2026, 12, 31, 20, 0), "monthly", "Asia/Kolkata")
    assert key == "2027-01"


def test_daily_bounds_and_december_rollover():
    start, end, key = period_bounds(datetime(2026, 12, 2, 10, 0), "daily", "Asia/Kolkata")
    assert key == "2026-12-02" and end - start == timedelta(days=1)
    _, end_m, _ = period_bounds(datetime(2026, 12, 15, 0, 0), "monthly", "UTC")
    assert end_m == datetime(2027, 1, 1)
