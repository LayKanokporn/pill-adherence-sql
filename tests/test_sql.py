import sqlite3
from datetime import datetime

import pytest

from app.doses import confirm, connect, create_schema, mark_dispensed, run_query, sweep_missed
from app.seed import seed

RANGE = {"from_ts": "2026-06-01T00:00:00", "to_ts": "2026-06-08T00:00:00"}


@pytest.fixture
def db():
    d = connect()
    create_schema(d)
    d.executescript("""
        INSERT INTO patients VALUES (1,'P1','c1@example.com'), (2,'P2',NULL), (3,'P3','c3@example.com');
        INSERT INTO medications VALUES (1,'M1'), (2,'M2');
        INSERT INTO prescriptions VALUES (1,1,1,10), (2,1,2,10), (3,2,1,10), (4,3,1,10);
    """)
    return d


def add(db, rx, at, status):
    confirmed = at if status == "confirmed" else None
    db.execute("INSERT INTO doses(prescription_id, scheduled_at, status, confirmed_at) "
               "VALUES(?,?,?,?)", (rx, at, status, confirmed))


def test_adherence_matches_hand_calculation(db):
    # P1: 3 confirmed + 1 missed across two prescriptions -> 75.0
    for at, st in [("2026-06-01T08:00:00", "confirmed"), ("2026-06-02T08:00:00", "confirmed"),
                   ("2026-06-03T08:00:00", "missed")]:
        add(db, 1, at, st)
    add(db, 2, "2026-06-01T20:00:00", "confirmed")
    # P2: 1 confirmed, 2 missed -> 33.3
    add(db, 3, "2026-06-01T08:00:00", "confirmed")
    add(db, 3, "2026-06-02T08:00:00", "missed")
    add(db, 3, "2026-06-03T08:00:00", "missed")
    rows = {r["patient_id"]: r for r in run_query(db, "adherence_by_patient", **RANGE)}
    assert rows[1]["adherence_pct"] == 75.0 and rows[1]["confirmed"] == 3 and rows[1]["missed"] == 1
    assert rows[2]["adherence_pct"] == 33.3


def test_adherence_lists_worst_first(db):
    add(db, 1, "2026-06-01T08:00:00", "confirmed")
    add(db, 3, "2026-06-01T08:00:00", "missed")
    rows = run_query(db, "adherence_by_patient", **RANGE)
    assert [r["patient_id"] for r in rows] == [2, 1]    # P2 owns prescription 3
    assert rows[0]["adherence_pct"] == 0.0


def test_undecided_doses_are_not_counted(db):
    add(db, 1, "2026-06-01T08:00:00", "confirmed")
    add(db, 1, "2026-06-02T08:00:00", "pending")
    add(db, 1, "2026-06-03T08:00:00", "dispensed")
    (row,) = run_query(db, "adherence_by_patient", **RANGE)
    assert row["adherence_pct"] == 100.0 and row["confirmed"] == 1 and row["missed"] == 0


def test_patient_with_only_undecided_doses_gets_null_not_a_crash(db):
    add(db, 1, "2026-06-01T08:00:00", "pending")
    (row,) = run_query(db, "adherence_by_patient", **RANGE)
    assert row["adherence_pct"] is None


def test_date_range_is_half_open(db):
    add(db, 1, "2026-06-01T00:00:00", "confirmed")   # included
    add(db, 1, "2026-06-08T00:00:00", "missed")      # excluded (end is exclusive)
    (row,) = run_query(db, "adherence_by_patient", **RANGE)
    assert row["confirmed"] == 1 and row["missed"] == 0


def test_missed_by_day_groups_by_day_and_medication(db):
    add(db, 1, "2026-06-01T08:00:00", "missed")      # M1
    add(db, 3, "2026-06-01T09:00:00", "missed")      # M1 again, same day
    add(db, 2, "2026-06-01T20:00:00", "missed")      # M2
    add(db, 1, "2026-06-02T08:00:00", "confirmed")   # not missed
    rows = run_query(db, "missed_by_day", **RANGE)
    assert [(r["day"], r["medication"], r["missed"]) for r in rows] == [
        ("2026-06-01", "M1", 2), ("2026-06-01", "M2", 1)]


def test_caregiver_alert_threshold_and_missing_contact(db):
    for d in (1, 2, 3):
        add(db, 1, f"2026-06-0{d}T08:00:00", "missed")   # P1, has contact
        add(db, 3, f"2026-06-0{d}T08:00:00", "missed")   # P2, no contact -> never alerted
    add(db, 4, "2026-06-01T08:00:00", "missed")          # P3, only 1
    rows = run_query(db, "caregiver_alerts", since_ts="2026-06-01T00:00:00", min_missed=3)
    assert [(r["patient_id"], r["missed"]) for r in rows] == [(1, 3)]


def test_sql_injection_attempt_is_treated_as_data(db):
    rows = run_query(db, "adherence_by_patient", from_ts="x' OR '1'='1", to_ts="y")
    assert rows == []
    assert db.execute("SELECT COUNT(*) FROM patients").fetchone()[0] == 3


# --- state transitions

def test_dose_lifecycle_and_repeat_safety(db):
    add(db, 1, "2026-06-01T08:00:00", "pending")
    assert mark_dispensed(db, 1, "2026-06-01T08:00:05") is True
    assert mark_dispensed(db, 1, "2026-06-01T08:00:06") is False   # cannot dispense twice
    assert confirm(db, 1, "2026-06-01T08:10:00") is True
    assert confirm(db, 1, "2026-06-01T08:11:00") is False          # double press changes nothing
    assert db.execute("SELECT confirmed_at FROM doses WHERE id=1").fetchone()[0] == "2026-06-01T08:10:00"


def test_cannot_confirm_a_dose_that_was_never_dispensed(db):
    add(db, 1, "2026-06-01T08:00:00", "pending")
    assert confirm(db, 1, "2026-06-01T08:05:00") is False


def test_sweep_marks_only_overdue_unconfirmed_doses(db):
    add(db, 1, "2026-06-01T08:00:00", "pending")      # overdue -> missed
    add(db, 1, "2026-06-01T09:00:00", "dispensed")    # overdue -> missed
    add(db, 1, "2026-06-01T10:00:00", "confirmed")    # stays
    add(db, 1, "2026-06-01T11:30:00", "pending")      # inside grace -> stays
    n = sweep_missed(db, datetime(2026, 6, 1, 12, 0), grace_minutes=60)
    assert n == 2
    statuses = [r[0] for r in db.execute("SELECT status FROM doses ORDER BY id")]
    assert statuses == ["missed", "missed", "confirmed", "pending"]


def test_late_confirm_after_miss_is_refused(db):
    add(db, 1, "2026-06-01T08:00:00", "dispensed")
    sweep_missed(db, datetime(2026, 6, 1, 12, 0))
    assert confirm(db, 1, "2026-06-01T12:30:00") is False


def test_schema_blocks_bad_data(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO doses(prescription_id, scheduled_at, status) VALUES(1,'t','bogus')")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO doses(prescription_id, scheduled_at, status) VALUES(1,'t','confirmed')")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO prescriptions VALUES(99, 999, 1, 0)")      # unknown patient


def test_seed_is_reproducible_and_ordered_by_reliability():
    def run():
        d = connect()
        create_schema(d)
        seed(d, datetime(2026, 5, 1))
        return run_query(d, "adherence_by_patient",
                         from_ts="2026-05-01T00:00:00", to_ts="2026-05-15T00:00:00")
    a, b = run(), run()
    assert a == b
    assert [r["patient_id"] for r in a][0] == 2     # least reliable first


def test_missed_by_day_splits_days_and_medications(db):
    add(db, 1, "2026-06-01T08:00:00", "missed")      # M1 day 1
    add(db, 1, "2026-06-02T08:00:00", "missed")      # M1 day 2
    add(db, 2, "2026-06-02T20:00:00", "missed")      # M2 day 2
    rows = run_query(db, "missed_by_day", **RANGE)
    assert [(r["day"], r["medication"], r["missed"]) for r in rows] == [
        ("2026-06-01", "M1", 1), ("2026-06-02", "M1", 1), ("2026-06-02", "M2", 1)]


def test_remaining_stock_counts_released_pills_and_keeps_untouched_prescriptions(db):
    add(db, 1, "2026-06-01T08:00:00", "confirmed")
    add(db, 1, "2026-06-02T08:00:00", "dispensed")
    add(db, 1, "2026-06-03T08:00:00", "missed")       # never released, so still in the box
    add(db, 1, "2026-06-04T08:00:00", "pending")
    rows = {(r["patient_id"], r["medication"]): r["remaining"]
            for r in run_query(db, "remaining_stock", low_threshold=100)}
    assert rows[(1, "M1")] == 8                       # 10 loaded - 2 released
    assert rows[(1, "M2")] == 10                      # no doses at all, still listed


def test_remaining_stock_low_threshold_filters_and_sorts(db):
    for i in range(1, 9):
        add(db, 1, f"2026-06-0{i}T08:00:00", "confirmed")    # 8 released -> 2 left
    rows = run_query(db, "remaining_stock", low_threshold=5)
    assert [(r["patient_id"], r["medication"], r["remaining"]) for r in rows] == [(1, "M1", 2)]


def test_sensor_alerts_only_for_unsafe_readings(db):
    db.executemany(
        "INSERT INTO sensor_readings(patient_id, taken_at, temperature_c, humidity_pct) "
        "VALUES(?,?,?,?)",
        [(1, "2026-06-01T10:00:00", 24.0, 50.0),    # fine
         (1, "2026-06-01T11:00:00", 38.5, 50.0),    # too hot
         (2, "2026-06-01T12:00:00", 24.0, 85.0),    # too humid
         (2, "2026-05-01T12:00:00", 40.0, 90.0)])   # unsafe but too old
    rows = run_query(db, "sensor_out_of_range", since_ts="2026-06-01T00:00:00",
                     min_temp=15.0, max_temp=30.0, max_humidity=70.0)
    assert [(r["patient_id"], r["taken_at"]) for r in rows] == [
        (2, "2026-06-01T12:00:00"), (1, "2026-06-01T11:00:00")]


def test_sensor_humidity_must_be_a_percentage(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO sensor_readings(patient_id, taken_at, temperature_c, humidity_pct) "
                   "VALUES(1,'t',20,150)")
