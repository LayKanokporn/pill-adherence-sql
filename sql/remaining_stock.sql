-- Pills left per prescription = loaded minus pills already released (dispensed or confirmed).
-- LEFT JOIN keeps prescriptions that have not dispensed anything yet.
SELECT p.id AS patient_id, m.name AS medication,
       rx.pills_loaded - COUNT(d.id) AS remaining
FROM prescriptions rx
JOIN patients p    ON p.id = rx.patient_id
JOIN medications m ON m.id = rx.medication_id
LEFT JOIN doses d  ON d.prescription_id = rx.id AND d.status IN ('dispensed', 'confirmed')
GROUP BY p.id, m.name, rx.id, rx.pills_loaded
HAVING rx.pills_loaded - COUNT(d.id) <= :low_threshold
ORDER BY remaining, p.id, m.name;
