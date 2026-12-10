-- Adherence = confirmed / (confirmed + missed). Pending and dispensed doses are
-- undecided, so they stay out of both sides. NULLIF avoids dividing by zero.
SELECT p.id AS patient_id,
       p.display_name,
       SUM(CASE WHEN d.status = 'confirmed' THEN 1 ELSE 0 END) AS confirmed,
       SUM(CASE WHEN d.status = 'missed'    THEN 1 ELSE 0 END) AS missed,
       ROUND(100.0 * SUM(CASE WHEN d.status = 'confirmed' THEN 1 ELSE 0 END)
             / NULLIF(SUM(CASE WHEN d.status IN ('confirmed', 'missed') THEN 1 ELSE 0 END), 0),
             1) AS adherence_pct
FROM patients p
JOIN prescriptions rx ON rx.patient_id = p.id
JOIN doses d          ON d.prescription_id = rx.id
WHERE d.scheduled_at >= :from_ts AND d.scheduled_at < :to_ts
GROUP BY p.id, p.display_name
ORDER BY adherence_pct ASC, p.id;
