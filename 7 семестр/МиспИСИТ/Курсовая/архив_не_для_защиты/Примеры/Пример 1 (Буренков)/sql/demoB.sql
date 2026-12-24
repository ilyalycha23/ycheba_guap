-- SQL-B: JOIN + NOT EXISTS, occupancy aggregation, CTE + window, daily roles.
BEGIN READ ONLY;
SET LOCAL TIME ZONE 'Europe/Moscow';
SELECT t.id,t.train_number,dep.name AS departure,arr.name AS arrival,t.departure_at,t.price
FROM coursework.trips t
JOIN coursework.stations dep ON dep.id=t.departure_station_id
JOIN coursework.stations arr ON arr.id=t.arrival_station_id
WHERE t.status='published' AND t.departure_at>now() AND dep.code='SPB' AND arr.code='MSK'
 AND EXISTS(SELECT 1 FROM coursework.seats s WHERE s.trip_id=t.id
 AND NOT EXISTS(SELECT 1 FROM coursework.bookings b WHERE b.seat_id=s.id AND b.status IN ('confirmed','boarded')))
ORDER BY t.departure_at LIMIT 5;

WITH occupancy AS (
 SELECT t.id,t.train_number,t.departure_at,count(s.id)::int AS total,
 count(b.id)::int AS occupied
 FROM coursework.trips t LEFT JOIN coursework.seats s ON s.trip_id=t.id
 LEFT JOIN coursework.bookings b ON b.seat_id=s.id AND b.status IN ('confirmed','boarded')
 WHERE t.status='published' AND t.departure_at>now() GROUP BY t.id
)
SELECT *,total-occupied AS free,round(100.0*occupied/nullif(total,0),1) AS occupied_percent,
 row_number() OVER(PARTITION BY train_number ORDER BY departure_at) AS departure_sequence
FROM occupancy ORDER BY departure_at LIMIT 10;

SELECT (b.created_at AT TIME ZONE 'Europe/Moscow')::date AS day,b.channel,
 count(*) AS issued,count(*) FILTER(WHERE b.status='cancelled') AS returned,
 sum(b.price) FILTER(WHERE b.status IN ('confirmed','boarded')) AS active_amount
FROM coursework.bookings b GROUP BY 1,2 ORDER BY 1 DESC,2 LIMIT 10;
SELECT (created_at AT TIME ZONE 'Europe/Moscow')::date AS day,role,action,count(*) AS events
FROM coursework.audit GROUP BY 1,2,3 ORDER BY 1 DESC,2,3 LIMIT 10;
ROLLBACK;
