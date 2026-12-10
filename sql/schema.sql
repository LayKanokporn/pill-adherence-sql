-- Standard SQL that runs on PostgreSQL and SQLite. Timestamps are ISO-8601 text
-- ("2026-06-01T08:00:00") so they sort correctly and need no dialect-specific functions.

CREATE TABLE patients (
    id           INTEGER PRIMARY KEY,
    display_name TEXT NOT NULL,
    caregiver_contact TEXT
);

CREATE TABLE medications (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE prescriptions (
    id            INTEGER PRIMARY KEY,
    patient_id    INTEGER NOT NULL REFERENCES patients(id),
    medication_id INTEGER NOT NULL REFERENCES medications(id),
    pills_loaded  INTEGER NOT NULL DEFAULT 0 CHECK (pills_loaded >= 0)
);

-- Box temperature and humidity, posted by the device now and then.
CREATE TABLE sensor_readings (
    id          INTEGER PRIMARY KEY,
    patient_id  INTEGER NOT NULL REFERENCES patients(id),
    taken_at    TEXT NOT NULL,
    temperature_c REAL NOT NULL,
    humidity_pct  REAL NOT NULL CHECK (humidity_pct BETWEEN 0 AND 100)
);

-- One row per planned dose.
-- pending -> dispensed (machine released it) -> confirmed (patient pressed the button)
-- pending or dispensed -> missed (grace period ended). confirmed and missed are final.
CREATE TABLE doses (
    id              INTEGER PRIMARY KEY,
    prescription_id INTEGER NOT NULL REFERENCES prescriptions(id),
    scheduled_at    TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'dispensed', 'confirmed', 'missed')),
    dispensed_at    TEXT,
    confirmed_at    TEXT,
    CHECK (status <> 'confirmed' OR confirmed_at IS NOT NULL)
);

CREATE INDEX idx_doses_schedule ON doses(prescription_id, scheduled_at);
CREATE INDEX idx_doses_status ON doses(status, scheduled_at);
