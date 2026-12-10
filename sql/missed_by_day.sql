-- Missed doses per medication per day, for spotting a medication or time that is hard to follow.
SELECT SUBSTR(d.scheduled_at, 1, 10) AS day,
       m.name AS medication,
       COUNT(*) AS missed
FROM doses d
JOIN prescriptions rx ON rx.id = d.prescription_id
JOIN medications m    ON m.id = rx.medication_id
WHERE d.status = 'missed'
  AND d.scheduled_at >= :from_ts AND d.scheduled_at < :to_ts
GROUP BY SUBSTR(d.scheduled_at, 1, 10), m.name
ORDER BY day, m.name;
