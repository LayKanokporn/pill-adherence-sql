-- Readings outside the safe storage range, newest first.
SELECT s.patient_id, s.taken_at, s.temperature_c, s.humidity_pct
FROM sensor_readings s
WHERE s.taken_at >= :since_ts
  AND (s.temperature_c NOT BETWEEN :min_temp AND :max_temp
       OR s.humidity_pct > :max_humidity)
ORDER BY s.taken_at DESC, s.patient_id;
