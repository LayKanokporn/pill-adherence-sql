# pill-adherence-sql

[![CI](https://github.com/LayKanokporn/pill-adherence-sql/actions/workflows/ci.yml/badge.svg)](https://github.com/LayKanokporn/pill-adherence-sql/actions/workflows/ci.yml) ![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab?logo=python&logoColor=white) ![SQL](https://img.shields.io/badge/SQL-SQLite_%2F_PostgreSQL_style-4479a1?logo=sqlite&logoColor=white) ![pytest](https://img.shields.io/badge/tested_with-pytest-0a9edc?logo=pytest&logoColor=white)

The data layer for a pill-dispenser system: which doses were taken, which were
missed, how many pills are left, and whether the box is stored safely. The SQL
does the reporting, and small functions guard the dose life cycle.

> **Clean-room project.** Written from scratch with invented patients, medicines
> and readings. The adherence numbers in the demo come from a random generator
> and mean nothing. They are not results from any real device or study.

## What is in it

| File | Purpose |
|---|---|
| `sql/schema.sql` | Tables, foreign keys, CHECK constraints (valid status, humidity 0-100, no confirm without a time) |
| `sql/adherence_by_patient.sql` | 4-table JOIN + GROUP BY: confirmed / (confirmed + missed), worst first |
| `sql/missed_by_day.sql` | Missed doses per day per medication |
| `sql/caregiver_alerts.sql` | GROUP BY + HAVING: who has N or more misses and a contact to notify |
| `sql/remaining_stock.sql` | LEFT JOIN + HAVING: pills left, low-stock filter |
| `sql/sensor_out_of_range.sql` | Unsafe temperature or humidity readings |
| `app/doses.py` | `mark_dispensed`, `confirm`, `sweep_missed`: only valid transitions, safe to repeat |

## Decisions

- Undecided doses (pending, dispensed) stay out of adherence. Counting them would
  make a patient look worse at 08:05 than at 09:05.
- A confirm after the dose was marked missed is refused. Otherwise reports would
  change after the fact.
- All queries use bound parameters. A test passes an injection string and checks nothing breaks.
- A patient with no decided doses gets `NULL` adherence, not a crash or a fake 0%.

## Run

```bash
pip install -r requirements-dev.txt
pytest -q
python -m app.demo
```

19 tests, with expected values worked out by hand. I broke the SQL on purpose
10 ways (wrong range end, wrong GROUP BY, inner instead of LEFT JOIN, and so on)
and each break made a test fail. One of them first slipped through, which exposed
a gap in the tests that I then closed.

## Limits

- **Tested on SQLite, not on PostgreSQL.** The SQL sticks to standard features
  (no date functions, ISO text timestamps), so it should run on PostgreSQL, but I
  have not run it there. Real PostgreSQL would use `timestamptz` and `date_trunc`.
- No API or device code. Only the data layer.
- The sweep job needs to be scheduled by something outside this project.
