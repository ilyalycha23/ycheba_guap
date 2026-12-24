-- SQL-A: actual CHECK, FK and partial UNIQUE rejections. --param passenger=UUID
-- Every expected failure uses a PL/pgSQL subtransaction; outer ROLLBACK cleans up.
BEGIN;
SET LOCAL search_path=coursework,pg_catalog;
DO $$
DECLARE u uuid:=current_setting('demo.passenger')::uuid; t uuid; s uuid; ticket coursework.bookings;
BEGIN
 BEGIN
  INSERT INTO coursework.stations(code,name) VALUES('lowercase','Неверный код');
  RAISE EXCEPTION 'Expected CHECK violation was absent';
 EXCEPTION WHEN check_violation THEN RAISE NOTICE 'CHECK rejected invalid code: SQLSTATE %',SQLSTATE; END;
 BEGIN
  INSERT INTO coursework.route_stops(route_id,position,station_id)
  SELECT gen_random_uuid(),1,id FROM coursework.stations ORDER BY code LIMIT 1;
  RAISE EXCEPTION 'Expected FK violation was absent';
 EXCEPTION WHEN foreign_key_violation THEN RAISE NOTICE 'FK rejected missing route: SQLSTATE %',SQLSTATE; END;
 SELECT trip.id,seat.id INTO STRICT t,s FROM coursework.trips trip JOIN coursework.seats seat ON seat.trip_id=trip.id
 WHERE trip.train_number='001А' AND trip.status='published' AND trip.departure_at>now()
 AND NOT EXISTS(SELECT 1 FROM coursework.bookings b WHERE b.seat_id=seat.id AND b.status IN ('confirmed','boarded'))
 ORDER BY trip.departure_at,seat.id LIMIT 1;
 SELECT * INTO ticket FROM coursework.book(u,'passenger',t,s,'Учебный пассажир SQL-A');
 BEGIN
  INSERT INTO coursework.bookings(trip_id,seat_id,owner_id,passenger_name,price,channel,created_by)
  VALUES(t,s,u,'Попытка повторной продажи',ticket.price,'online',u);
  RAISE EXCEPTION 'Expected active-seat UNIQUE violation was absent';
 EXCEPTION WHEN unique_violation THEN RAISE NOTICE 'Active-seat UNIQUE rejected duplicate: SQLSTATE %',SQLSTATE; END;
 RAISE NOTICE 'First booking succeeded, duplicate failed; outer transaction will roll back';
END $$;
ROLLBACK;
