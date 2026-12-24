-- SQL-E. Expanded LOCAL-only benchmark. One connection, temporary data only.
-- Does not remove the production trips_public_search index.
BEGIN;
SET LOCAL TIME ZONE 'Europe/Moscow';
DO $$ BEGIN
 IF current_database()<>'coursework_test' OR inet_server_addr() NOT IN ('127.0.0.1'::inet,'::1'::inet) THEN
  RAISE EXCEPTION 'Index benchmark requires local coursework_test';
 END IF;
END $$;

CREATE TEMP TABLE trips_index_demo ON COMMIT DROP AS
SELECT n AS id,
 CASE WHEN n%100=0 THEN md5('cw-seed:station:SPB')::uuid ELSE md5('cw-seed:station:MSK')::uuid END AS departure_station_id,
 md5('cw-seed:station:NN')::uuid AS arrival_station_id,
 timestamptz '2030-01-01 09:00:00+03'+make_interval(days=>(n%365)::int) AS departure_at,
 CASE WHEN n%7=0 THEN 'cancelled' ELSE 'published' END::text AS status,
 2900::numeric(12,2) AS price
FROM generate_series(1,100000) AS g(n);
ANALYZE trips_index_demo;

-- BEFORE: same predicate/data as the next query, no index on this temp table.
EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
SELECT id,departure_at,price FROM trips_index_demo
WHERE status='published'
 AND departure_station_id=md5('cw-seed:station:SPB')::uuid
 AND arrival_station_id=md5('cw-seed:station:NN')::uuid
 AND departure_at>=timestamptz '2030-01-01 00:00:00+03'
 AND departure_at<timestamptz '2030-02-01 00:00:00+03'
ORDER BY departure_at;

CREATE INDEX trips_index_demo_search ON trips_index_demo(departure_station_id,arrival_station_id,departure_at) WHERE status='published';
ANALYZE trips_index_demo;

-- AFTER: composite partial index identical in shape to trips_public_search.
EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
SELECT id,departure_at,price FROM trips_index_demo
WHERE status='published'
 AND departure_station_id=md5('cw-seed:station:SPB')::uuid
 AND arrival_station_id=md5('cw-seed:station:NN')::uuid
 AND departure_at>=timestamptz '2030-01-01 00:00:00+03'
 AND departure_at<timestamptz '2030-02-01 00:00:00+03'
ORDER BY departure_at;
ROLLBACK;
