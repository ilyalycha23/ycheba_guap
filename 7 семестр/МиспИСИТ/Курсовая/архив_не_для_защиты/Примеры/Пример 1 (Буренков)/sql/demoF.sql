-- SQL-F: diagnostic block. Real concurrent orchestration lives in
-- app/tests/backend.integration.test.js (10 pairs + both ordered cancellation races).
-- One query.js process is ONE connection and cannot demonstrate two sessions.
-- Interactive two-session example; substitute IDs of an expendable TEST trip:
-- Session 1: BEGIN;
-- SELECT * FROM coursework.book('PASSENGER_UUID','passenger','TRIP_UUID','SEAT_UUID','Демонстрация');
-- Session 2: BEGIN;
-- CALL coursework.cancel_trip('DISPATCHER_UUID','dispatcher','TRIP_UUID','Отмена на защите');
-- Session 2 now waits. Run diagnostic below in a third connection.
-- Session 1: COMMIT; Session 2: COMMIT;
-- Result: cancelled trip, trip_cancelled booking, zero active bookings.
-- Repeat on ANOTHER test trip in reverse order: session 1 CALL + hold;
-- session 2 book + wait; session 1 COMMIT; session 2 gets P0001, then ROLLBACK.
-- Cleanup: cancellation already retains history; never delete seat/trip snapshots.
BEGIN READ ONLY;
SELECT a.pid,a.state,a.wait_event_type,a.wait_event,pg_blocking_pids(a.pid) AS blocked_by
FROM pg_stat_activity a WHERE a.datname=current_database() AND a.pid<>pg_backend_pid()
 AND cardinality(pg_blocking_pids(a.pid))>0;
SELECT trip_id,seat_id,count(*) AS active_duplicates FROM coursework.bookings
WHERE status IN ('confirmed','boarded') GROUP BY trip_id,seat_id HAVING count(*)>1;
SELECT t.id,count(b.id) AS active_on_cancelled FROM coursework.trips t
JOIN coursework.bookings b ON b.trip_id=t.id AND b.status IN ('confirmed','boarded')
WHERE t.status='cancelled' GROUP BY t.id;
ROLLBACK;
