"""python -m app.demo"""
from datetime import datetime

from .doses import connect, create_schema, run_query
from .seed import seed

start = datetime(2026, 5, 1)
db = connect()
create_schema(db)
seed(db, start)
rng = {"from_ts": "2026-05-01T00:00:00", "to_ts": "2026-05-15T00:00:00"}
print("Adherence by patient (synthetic data):")
for r in run_query(db, "adherence_by_patient", **rng):
    print(f"  {r['display_name']}: {r['adherence_pct']}% "
          f"({r['confirmed']} taken, {r['missed']} missed)")
print("Caregiver alerts (>=3 missed since 2026-05-08):")
for r in run_query(db, "caregiver_alerts", since_ts="2026-05-08T00:00:00", min_missed=3):
    print(f"  patient {r['patient_id']} -> {r['caregiver_contact']} ({r['missed']} missed)")
