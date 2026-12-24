-- SQL-D: real trigger audit with actual actor/context. --param passenger=UUID
BEGIN;
CREATE TEMP TABLE demo_ticket ON COMMIT DROP AS
SELECT booked.* FROM (
 SELECT t.id AS trip_id,s.id AS seat_id FROM coursework.trips t JOIN coursework.seats s ON s.trip_id=t.id
 WHERE t.train_number='001А' AND t.status='published' AND t.departure_at>now()
 AND NOT EXISTS(SELECT 1 FROM coursework.bookings b WHERE b.seat_id=s.id AND b.status IN ('confirmed','boarded'))
 ORDER BY t.departure_at,s.id LIMIT 1
) free CROSS JOIN LATERAL coursework.book(current_setting('demo.passenger')::uuid,'passenger',free.trip_id,free.seat_id,'Учебный пассажир SQL-D') booked;
DO $$ BEGIN IF NOT EXISTS(SELECT 1 FROM demo_ticket) THEN RAISE EXCEPTION 'No free demonstration seat'; END IF; END $$;
SELECT cancelled.id,cancelled.status FROM demo_ticket d
CROSS JOIN LATERAL coursework.cancel_booking(current_setting('demo.passenger')::uuid,'passenger',d.id) cancelled;
SELECT actor_id,role,action,entity,entity_id,created_at,
 before_data->>'status' AS old_status,after_data->>'status' AS new_status
FROM coursework.audit WHERE entity='bookings' AND entity_id=(SELECT id::text FROM demo_ticket) ORDER BY id;
ROLLBACK;
