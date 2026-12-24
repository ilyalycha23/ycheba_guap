-- Only coursework reference/demo data. No Auth, profiles, roles or legacy records.
-- Stable IDs and DO NOTHING preserve existing published snapshots and bookings.
BEGIN;
SET LOCAL search_path = coursework, pg_catalog;
SET LOCAL TIME ZONE 'Europe/Moscow';
SELECT pg_advisory_xact_lock(hashtext('coursework:seed:v1'));

INSERT INTO coursework.stations(id,code,name)
SELECT md5('cw-seed:station:'||code)::uuid,code,name FROM (VALUES
 ('SPB','Санкт-Петербург — Московский'),('TVER','Тверь'),
 ('MSK','Москва — Ленинградский'),('VLAD','Владимир'),('NN','Нижний Новгород')) s(code,name)
ON CONFLICT DO NOTHING;

INSERT INTO coursework.routes(id,name) VALUES
 (md5('cw-seed:route:north')::uuid,'Санкт-Петербург — Тверь — Москва'),
 (md5('cw-seed:route:east')::uuid,'Москва — Владимир — Нижний Новгород')
ON CONFLICT DO NOTHING;
INSERT INTO coursework.route_stops(route_id,position,station_id)
SELECT md5('cw-seed:route:'||r)::uuid,p,s.id FROM (VALUES
 ('north',1,'SPB'),('north',2,'TVER'),('north',3,'MSK'),
 ('east',1,'MSK'),('east',2,'VLAD'),('east',3,'NN')) v(r,p,code)
JOIN coursework.stations s USING(code)
ON CONFLICT DO NOTHING;

INSERT INTO coursework.schemes(id,name)
VALUES(md5('cw-seed:scheme:24')::uuid,'Учебный состав: 2 вагона × 12 мест')
ON CONFLICT DO NOTHING;
INSERT INTO coursework.scheme_seats(id,scheme_id,carriage,number,class)
SELECT md5('cw-seed:scheme-seat:'||c||':'||n)::uuid,md5('cw-seed:scheme:24')::uuid,c,n::text,
 CASE WHEN c=1 THEN 'standard' ELSE 'comfort' END
FROM generate_series(1,2) c CROSS JOIN generate_series(1,12) n
ON CONFLICT DO NOTHING;

-- At least 30 future departures of the SAME train number, distinct dates.
-- Extra route and a cancelled trip provide meaningful search/negative examples.
WITH schedule AS (
 SELECT 'north' AS route, '001А' AS train, d, 9 AS hour, 4 AS hours, 2900 AS fare, 'published' AS status
 FROM generate_series(1,30) d
 UNION ALL
 SELECT 'east','730Г',d,14,4,1850,'published' FROM generate_series(1,10) d
 UNION ALL SELECT 'north','003А',2,18,4,3100,'cancelled'
), departures AS (
 SELECT *, ((current_date+d)+make_time(hour,0,0)) AT TIME ZONE 'Europe/Moscow' AS departure FROM schedule
), snapshots AS (
 SELECT d.*,r.id AS route_id,jsonb_agg(jsonb_build_object('station_id',s.id,'code',s.code,'name',s.name,'position',rs.position) ORDER BY rs.position) AS stops,
 (array_agg(s.id ORDER BY rs.position))[1] AS origin,(array_agg(s.id ORDER BY rs.position DESC))[1] AS destination
 FROM departures d JOIN coursework.routes r ON r.id=md5('cw-seed:route:'||d.route)::uuid
 JOIN coursework.route_stops rs ON rs.route_id=r.id JOIN coursework.stations s ON s.id=rs.station_id
 GROUP BY d.route,d.train,d.d,d.hour,d.hours,d.fare,d.status,d.departure,r.id
)
INSERT INTO coursework.trips(id,route_id,scheme_id,train_number,departure_at,arrival_at,departure_station_id,arrival_station_id,stops,status,price,cancellation_reason)
SELECT md5('cw-seed:trip:'||train||':'||departure::text)::uuid,route_id,md5('cw-seed:scheme:24')::uuid,
 train,departure,departure+make_interval(hours=>hours),origin,destination,stops,status,fare,
 CASE WHEN status='cancelled' THEN 'Учебный пример отмены рейса' END
FROM snapshots ON CONFLICT DO NOTHING;

INSERT INTO coursework.seats(id,trip_id,carriage,number,class)
SELECT md5('cw-seed:seat:'||t.id||':'||ss.carriage||':'||ss.number)::uuid,t.id,ss.carriage,ss.number,ss.class
FROM coursework.trips t JOIN coursework.scheme_seats ss ON ss.scheme_id=t.scheme_id
WHERE t.scheme_id=md5('cw-seed:scheme:24')::uuid
 AND t.id=md5('cw-seed:trip:'||t.train_number||':'||t.departure_at::text)::uuid
ON CONFLICT DO NOTHING;

INSERT INTO coursework.assets(id,station_id,code,name,quantity)
SELECT md5('cw-seed:asset:'||s.code||':'||a.code)::uuid,s.id,a.code,a.name,a.quantity
FROM coursework.stations s CROSS JOIN (VALUES
 ('TERMINAL','Терминал кассы',4),('BENCH','Скамья зала ожидания',12),('BOARD','Информационное табло',2)) a(code,name,quantity)
WHERE s.code IN ('SPB','TVER','MSK','VLAD','NN')
ON CONFLICT DO NOTHING;

SELECT train_number,status,count(*) AS trips,min(departure_at) AS first_departure,max(departure_at) AS last_departure
FROM coursework.trips WHERE scheme_id=md5('cw-seed:scheme:24')::uuid GROUP BY train_number,status ORDER BY train_number;
COMMIT;
