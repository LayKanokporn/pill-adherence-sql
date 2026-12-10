-- Patients with at least :min_missed missed doses since :since_ts, for a caregiver message.
SELECT p.id AS patient_id, p.caregiver_contact, COUNT(*) AS missed
FROM patients p
JOIN prescriptions rx ON rx.patient_id = p.id
JOIN doses d          ON d.prescription_id = rx.id
WHERE d.status = 'missed' AND d.scheduled_at >= :since_ts
  AND p.caregiver_contact IS NOT NULL
GROUP BY p.id, p.caregiver_contact
HAVING COUNT(*) >= :min_missed
ORDER BY missed DESC, p.id;
