"""State changes for doses. Each is safe to repeat."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"


def connect(path: str = ":memory:") -> sqlite3.Connection:
    db = sqlite3.connect(path, isolation_level=None)
    db.execute("PRAGMA foreign_keys = ON")
    return db


def create_schema(db: sqlite3.Connection) -> None:
    db.executescript((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))


def run_query(db: sqlite3.Connection, name: str, **params) -> list[dict]:
    sql = (SQL_DIR / f"{name}.sql").read_text(encoding="utf-8")
    cur = db.execute(sql, params)
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, row, strict=True)) for row in cur.fetchall()]


def mark_dispensed(db: sqlite3.Connection, dose_id: int, at: str) -> bool:
    """The machine released the dose. Only valid from 'pending'. Returns True if changed."""
    cur = db.execute(
        "UPDATE doses SET status='dispensed', dispensed_at=? WHERE id=? AND status='pending'",
        (at, dose_id))
    return cur.rowcount == 1


def confirm(db: sqlite3.Connection, dose_id: int, at: str) -> bool:
    """The patient pressed confirm. Only valid from 'dispensed'.

    A repeated press (already confirmed) and a press after the dose was marked
    missed both return False and change nothing.
    """
    cur = db.execute(
        "UPDATE doses SET status='confirmed', confirmed_at=? WHERE id=? AND status='dispensed'",
        (at, dose_id))
    return cur.rowcount == 1


def sweep_missed(db: sqlite3.Connection, now: datetime, grace_minutes: int = 60) -> int:
    """Mark unconfirmed doses whose grace period has ended. Returns how many were marked."""
    cutoff = (now - timedelta(minutes=grace_minutes)).isoformat(timespec="seconds")
    cur = db.execute(
        "UPDATE doses SET status='missed' "
        "WHERE status IN ('pending','dispensed') AND scheduled_at <= ?", (cutoff,))
    return cur.rowcount
