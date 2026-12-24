-- SQL-C: real function + procedure, same transaction. Both UUIDs must have profiles;
-- dispatcher must have dispatcher/superuser assignment. No role grants here.
-- --param passenger=UUID --param dispatcher=UUID
BEGIN;
CREATE TEMP TABLE demo_ticket ON COMMIT DROP AS
SELECT booked.* FROM (
 SELECT t.id AS trip_id,s.id AS seat_id FROM coursework.trips t JOIN coursework.seats s ON s.trip_id=t.id
 WHERE t.train_number='001А' AND t.status='published' AND t.departure_at>now()
 AND NOT EXISTS(SELECT 1 FROM coursework.bookings b WHERE b.seat_id=s.id AND b.status IN ('confirmed','boarded'))
 ORDER BY t.departure_at,s.id LIMIT 1
) free CROSS JOIN LATERAL coursework.book(current_setting('demo.passenger')::uuid,'passenger',free.trip_id,free.seat_id,'Учебный пассажир SQL-C') booked;
DO $$ BEGIN IF NOT EXISTS(SELECT 1 FROM demo_ticket) THEN RAISE EXCEPTION 'No free demonstration seat'; END IF; END $$;
SELECT id,trip_id,seat_id,price,status FROM demo_ticket;
DO $$ DECLARE t uuid; BEGIN
 SELECT trip_id INTO STRICT t FROM demo_ticket;
 CALL coursework.cancel_trip(current_setting('demo.dispatcher')::uuid,'dispatcher',t,'Учебная отмена SQL-C');
END $$;
SELECT t.id AS trip_id,t.status,b.id AS booking_id,b.status AS booking_status
FROM coursework.trips t JOIN coursework.bookings b ON b.trip_id=t.id
WHERE b.id=(SELECT id FROM demo_ticket);
ROLLBACK;
