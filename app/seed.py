"""Invented patients and a reproducible dose history."""
from __future__ import annotations

import random
import sqlite3
from datetime import datetime, timedelta

from .doses import confirm, mark_dispensed, sweep_missed

PATIENTS = [("Patient A", "contact-a@example.com"), ("Patient B", None),
            ("Patient C", "contact-c@example.com")]
MEDICATIONS = ["Med-1", "Med-2"]


def seed(db: sqlite3.Connection, start: datetime, days: int = 14, rng_seed: int = 7) -> None:
    rng = random.Random(rng_seed)
    for i, (name, contact) in enumerate(PATIENTS, start=1):
        db.execute("INSERT INTO patients VALUES(?,?,?)", (i, name, contact))
    for i, name in enumerate(MEDICATIONS, start=1):
        db.execute("INSERT INTO medications VALUES(?,?)", (i, name))
    # Each patient takes both medications; reliability differs per patient.
    reliability = {1: 0.95, 2: 0.60, 3: 0.85}
    rx_id = 0
    for patient in reliability:
        for med in (1, 2):
            rx_id += 1
            db.execute("INSERT INTO prescriptions VALUES(?,?,?,?)", (rx_id, patient, med, 40))
            for day in range(days):
                at = (start + timedelta(days=day, hours=8 + 12 * (med - 1))).isoformat(
                    timespec="seconds")
                db.execute("INSERT INTO doses(prescription_id, scheduled_at) VALUES(?,?)",
                           (rx_id, at))
    for dose_id, at in db.execute("SELECT d.id, d.scheduled_at FROM doses d").fetchall():
        patient = db.execute(
            "SELECT patient_id FROM prescriptions rx JOIN doses d ON d.prescription_id=rx.id "
            "WHERE d.id=?", (dose_id,)).fetchone()[0]
        if rng.random() < reliability[patient]:
            mark_dispensed(db, dose_id, at)
            confirm(db, dose_id, at)
    sweep_missed(db, start + timedelta(days=days + 1))
