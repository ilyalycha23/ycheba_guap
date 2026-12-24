-- Coursework private schema. Run explicitly as the application DDL owner.
-- Does not change public, auth, database roles or schema ownership.
BEGIN;
DO $$ BEGIN
 IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname='coursework') THEN
  EXECUTE 'CREATE SCHEMA coursework';
 END IF;
END $$;
SET LOCAL search_path = coursework, pg_catalog;

CREATE TABLE IF NOT EXISTS profiles (
 id uuid PRIMARY KEY, email text NOT NULL DEFAULT '', name text NOT NULL DEFAULT '', created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS user_roles (
 user_id uuid REFERENCES profiles(id), role text CHECK(role IN ('passenger','dispatcher','cashier','controller','catalog','station','repair','inventory','superuser')),
 assigned_by uuid REFERENCES profiles(id), assigned_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(user_id,role)
);
CREATE TABLE IF NOT EXISTS stations (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), code text NOT NULL UNIQUE CHECK(code ~ '^[A-Z0-9_-]{2,16}$'), name text NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 160)
);
CREATE TABLE IF NOT EXISTS routes (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), name text NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 160), created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS route_stops (
 route_id uuid REFERENCES routes(id), position integer CHECK(position>0), station_id uuid NOT NULL REFERENCES stations(id), PRIMARY KEY(route_id,position), UNIQUE(route_id,station_id)
);
CREATE TABLE IF NOT EXISTS schemes (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), name text NOT NULL UNIQUE CHECK(length(trim(name)) BETWEEN 1 AND 160)
);
CREATE TABLE IF NOT EXISTS scheme_seats (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), scheme_id uuid NOT NULL REFERENCES schemes(id), carriage integer NOT NULL CHECK(carriage BETWEEN 1 AND 100), number text NOT NULL CHECK(length(trim(number)) BETWEEN 1 AND 12), class text NOT NULL DEFAULT 'standard', UNIQUE(scheme_id,carriage,number)
);
CREATE TABLE IF NOT EXISTS trips (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), route_id uuid NOT NULL REFERENCES routes(id), scheme_id uuid NOT NULL REFERENCES schemes(id), train_number text NOT NULL CHECK(length(trim(train_number)) BETWEEN 1 AND 20),
 departure_at timestamptz NOT NULL, arrival_at timestamptz NOT NULL CHECK(arrival_at>departure_at), departure_station_id uuid NOT NULL REFERENCES stations(id), arrival_station_id uuid NOT NULL REFERENCES stations(id),
 stops jsonb NOT NULL CHECK(jsonb_typeof(stops)='array' AND jsonb_array_length(stops)>=2), status text NOT NULL DEFAULT 'published' CHECK(status IN ('published','cancelled')),
 price numeric(12,2) NOT NULL CHECK(price>0), cancellation_reason text, created_by uuid REFERENCES profiles(id), created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(train_number,departure_at)
);
CREATE TABLE IF NOT EXISTS seats (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), trip_id uuid NOT NULL REFERENCES trips(id), carriage integer NOT NULL CHECK(carriage BETWEEN 1 AND 100), number text NOT NULL, class text NOT NULL,
 UNIQUE(trip_id,carriage,number), UNIQUE(id,trip_id)
);
CREATE TABLE IF NOT EXISTS service_days (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), station_id uuid NOT NULL REFERENCES stations(id), service_date date NOT NULL DEFAULT (now() AT TIME ZONE 'Europe/Moscow')::date,
 checklist jsonb NOT NULL, notes text NOT NULL DEFAULT '', opened_by uuid NOT NULL REFERENCES profiles(id), opened_at timestamptz NOT NULL DEFAULT now(), closed_at timestamptz,
 CHECK(checklist @> '{"cash_desks":true,"platforms":true,"hall":true,"passages":true}'), UNIQUE(station_id,service_date)
);
CREATE TABLE IF NOT EXISTS shifts (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), user_id uuid NOT NULL REFERENCES profiles(id), role text NOT NULL CHECK(role IN ('cashier','controller')), station_id uuid NOT NULL REFERENCES stations(id),
 service_day_id uuid NOT NULL REFERENCES service_days(id), opened_at timestamptz NOT NULL DEFAULT now(), closed_at timestamptz
);
CREATE UNIQUE INDEX IF NOT EXISTS shifts_one_active_user ON shifts(user_id) WHERE closed_at IS NULL;
CREATE TABLE IF NOT EXISTS drafts (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), shift_id uuid NOT NULL REFERENCES shifts(id), user_id uuid NOT NULL REFERENCES profiles(id), content jsonb NOT NULL DEFAULT '{}', status text NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','completed','discarded')), created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS bookings (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), trip_id uuid NOT NULL REFERENCES trips(id), seat_id uuid NOT NULL, owner_id uuid NOT NULL REFERENCES profiles(id), passenger_name text NOT NULL CHECK(length(trim(passenger_name)) BETWEEN 2 AND 160),
 price numeric(12,2) NOT NULL CHECK(price>0), channel text NOT NULL CHECK(channel IN ('online','cashier')), status text NOT NULL DEFAULT 'confirmed' CHECK(status IN ('confirmed','cancelled','boarded','trip_cancelled')),
 shift_id uuid REFERENCES shifts(id), created_by uuid NOT NULL REFERENCES profiles(id), created_at timestamptz NOT NULL DEFAULT now(), cancelled_at timestamptz, boarded_at timestamptz, boarded_by uuid REFERENCES profiles(id),
 FOREIGN KEY(seat_id,trip_id) REFERENCES seats(id,trip_id), CHECK((channel='cashier')=(shift_id IS NOT NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS bookings_active_seat ON bookings(trip_id,seat_id) WHERE status IN ('confirmed','boarded');
CREATE INDEX IF NOT EXISTS bookings_owner_created ON bookings(owner_id,created_at DESC);
CREATE INDEX IF NOT EXISTS trips_public_search ON trips(departure_station_id,arrival_station_id,departure_at) WHERE status='published';
CREATE TABLE IF NOT EXISTS assets (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), station_id uuid NOT NULL REFERENCES stations(id), code text NOT NULL, name text NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 160), quantity integer NOT NULL CHECK(quantity>=0), UNIQUE(station_id,code), UNIQUE(id,station_id)
);
CREATE TABLE IF NOT EXISTS repairs (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), asset_id uuid NOT NULL REFERENCES assets(id), station_id uuid NOT NULL REFERENCES stations(id), description text NOT NULL CHECK(length(trim(description)) BETWEEN 3 AND 4000), status text NOT NULL DEFAULT 'open' CHECK(status IN ('open','closed')),
 created_by uuid NOT NULL REFERENCES profiles(id), created_at timestamptz NOT NULL DEFAULT now(), closed_by uuid REFERENCES profiles(id), closed_at timestamptz, resolution text, FOREIGN KEY(asset_id,station_id) REFERENCES assets(id,station_id)
);
CREATE TABLE IF NOT EXISTS inventories (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), asset_id uuid NOT NULL REFERENCES assets(id), station_id uuid NOT NULL REFERENCES stations(id), inventory_date date NOT NULL, expected_quantity integer NOT NULL CHECK(expected_quantity>=0), actual_quantity integer NOT NULL CHECK(actual_quantity>=0),
 discrepancy integer GENERATED ALWAYS AS (actual_quantity-expected_quantity) STORED, notes text NOT NULL DEFAULT '', created_by uuid NOT NULL REFERENCES profiles(id), created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(station_id,asset_id,inventory_date), FOREIGN KEY(asset_id,station_id) REFERENCES assets(id,station_id)
);
CREATE TABLE IF NOT EXISTS audit (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, actor_id uuid, role text, action text NOT NULL, entity text NOT NULL, entity_id text, before_data jsonb, after_data jsonb, created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX IF NOT EXISTS audit_created ON audit(created_at DESC);

CREATE OR REPLACE FUNCTION coursework.audit_change() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,coursework AS $$
BEGIN
 INSERT INTO coursework.audit(actor_id,role,action,entity,entity_id,before_data,after_data)
 VALUES(nullif(current_setting('app.user_id',true),'')::uuid,nullif(current_setting('app.role',true),''),TG_OP,TG_TABLE_NAME,COALESCE(to_jsonb(NEW)->>'id',to_jsonb(OLD)->>'id',to_jsonb(NEW)->>'user_id',to_jsonb(OLD)->>'user_id'),CASE WHEN TG_OP<>'INSERT' THEN to_jsonb(OLD) END,CASE WHEN TG_OP<>'DELETE' THEN to_jsonb(NEW) END);
 RETURN COALESCE(NEW,OLD);
END $$;

-- Snapshots cannot be rewritten after publication, even by an accidental SQL UPDATE.
CREATE OR REPLACE FUNCTION coursework.protect_trip() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,coursework AS $$
BEGIN
 IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Published trip history cannot be deleted' USING ERRCODE='P0001'; END IF;
 IF (to_jsonb(NEW)-ARRAY['price','status','cancellation_reason']) IS DISTINCT FROM (to_jsonb(OLD)-ARRAY['price','status','cancellation_reason']) THEN
  RAISE EXCEPTION 'Published trip structure is immutable' USING ERRCODE='P0001';
 END IF;
 IF OLD.status='cancelled' AND NEW IS DISTINCT FROM OLD THEN RAISE EXCEPTION 'Cancelled trip is immutable' USING ERRCODE='P0001'; END IF;
 RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS immutable_trip ON trips;
CREATE TRIGGER immutable_trip BEFORE UPDATE OR DELETE ON trips FOR EACH ROW EXECUTE FUNCTION coursework.protect_trip();
CREATE OR REPLACE FUNCTION coursework.protect_seat() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'Published seat snapshot is immutable' USING ERRCODE='P0001'; END $$;
DROP TRIGGER IF EXISTS immutable_seat ON seats;
CREATE TRIGGER immutable_seat BEFORE UPDATE OR DELETE ON seats FOR EACH ROW EXECUTE FUNCTION coursework.protect_seat();

DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['stations','routes','route_stops','schemes','scheme_seats','trips','seats','bookings','service_days','shifts','drafts','assets','repairs','inventories','user_roles'] LOOP
  EXECUTE format('ALTER TABLE coursework.%I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('DROP TRIGGER IF EXISTS audit_row ON coursework.%I',t);
  EXECUTE format('CREATE TRIGGER audit_row AFTER INSERT OR UPDATE OR DELETE ON coursework.%I FOR EACH ROW EXECUTE FUNCTION coursework.audit_change()',t);
 END LOOP;
 ALTER TABLE coursework.profiles ENABLE ROW LEVEL SECURITY;
 ALTER TABLE coursework.audit ENABLE ROW LEVEL SECURITY;
END $$;

CREATE OR REPLACE FUNCTION coursework.assert_context(p_user uuid,p_role text) RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog,coursework AS $$
BEGIN
 IF p_user IS NULL OR NOT EXISTS(SELECT 1 FROM coursework.profiles WHERE id=p_user) THEN RAISE EXCEPTION 'Authentication required' USING ERRCODE='42501'; END IF;
 IF p_role NOT IN ('passenger','dispatcher','cashier','controller','catalog','station','repair','inventory','superuser') OR p_role IS NULL THEN RAISE EXCEPTION 'Unknown role' USING ERRCODE='42501'; END IF;
 IF p_role<>'passenger' AND NOT EXISTS(SELECT 1 FROM coursework.user_roles WHERE user_id=p_user AND role IN (p_role,'superuser')) THEN RAISE EXCEPTION 'Role is not assigned' USING ERRCODE='42501'; END IF;
 PERFORM set_config('app.user_id',p_user::text,true);
 PERFORM set_config('app.role',p_role,true);
END $$;

-- Service row always precedes shift row. Serializes shift open/service close.
CREATE OR REPLACE FUNCTION coursework.require_shift(p_user uuid,p_role text,p_station uuid) RETURNS uuid LANGUAGE plpgsql SET search_path=pg_catalog,coursework AS $$
DECLARE v_service coursework.service_days; v_shift coursework.shifts;
BEGIN
 SELECT * INTO v_service FROM coursework.service_days WHERE station_id=p_station AND service_date=(now() AT TIME ZONE 'Europe/Moscow')::date FOR UPDATE;
 IF NOT FOUND OR v_service.closed_at IS NOT NULL THEN RAISE EXCEPTION 'Station service is not open today' USING ERRCODE='P0001'; END IF;
 SELECT * INTO v_shift FROM coursework.shifts WHERE user_id=p_user AND role=p_role AND station_id=p_station AND service_day_id=v_service.id AND closed_at IS NULL FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'Your open shift at departure station is required' USING ERRCODE='P0001'; END IF;
 RETURN v_shift.id;
END $$;

-- All ticket operations: trip first, then seat, then booking. Never inverse order.
CREATE OR REPLACE FUNCTION coursework.book(p_user uuid,p_role text,p_trip uuid,p_seat uuid,p_name text,p_owner uuid DEFAULT NULL) RETURNS coursework.bookings LANGUAGE plpgsql SET search_path=pg_catalog,coursework AS $$
DECLARE t coursework.trips; b coursework.bookings; s uuid; owner_uuid uuid;
BEGIN
 PERFORM coursework.assert_context(p_user,p_role);
 IF p_role NOT IN ('passenger','cashier') THEN RAISE EXCEPTION 'Booking role required' USING ERRCODE='42501'; END IF;
 SELECT * INTO t FROM coursework.trips WHERE id=p_trip FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'Trip not found' USING ERRCODE='P0002'; END IF;
 IF t.status<>'published' OR t.departure_at<=now() THEN RAISE EXCEPTION 'Trip is unavailable for booking' USING ERRCODE='P0001'; END IF;
 PERFORM 1 FROM coursework.seats WHERE id=p_seat AND trip_id=p_trip FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'Seat does not belong to trip' USING ERRCODE='P0002'; END IF;
 IF EXISTS(SELECT 1 FROM coursework.bookings WHERE trip_id=p_trip AND seat_id=p_seat AND status IN ('confirmed','boarded')) THEN RAISE EXCEPTION 'Seat is already booked' USING ERRCODE='P0001'; END IF;
 IF p_role='cashier' THEN s:=coursework.require_shift(p_user,p_role,t.departure_station_id); owner_uuid:=coalesce(p_owner,p_user);
 ELSE
  IF p_owner IS NOT NULL AND p_owner<>p_user THEN RAISE EXCEPTION 'Cannot book for another owner' USING ERRCODE='42501'; END IF;
  owner_uuid:=p_user;
 END IF;
 INSERT INTO coursework.bookings(trip_id,seat_id,owner_id,passenger_name,price,channel,shift_id,created_by)
 VALUES(p_trip,p_seat,owner_uuid,trim(p_name),t.price,CASE WHEN p_role='cashier' THEN 'cashier' ELSE 'online' END,s,p_user) RETURNING * INTO b;
 RETURN b;
END $$;

CREATE OR REPLACE FUNCTION coursework.cancel_booking(p_user uuid,p_role text,p_id uuid) RETURNS coursework.bookings LANGUAGE plpgsql SET search_path=pg_catalog,coursework AS $$
DECLARE b coursework.bookings; t coursework.trips;
BEGIN
 PERFORM coursework.assert_context(p_user,p_role);
 IF p_role NOT IN ('passenger','cashier') THEN RAISE EXCEPTION 'Refund role required' USING ERRCODE='42501'; END IF;
 SELECT * INTO b FROM coursework.bookings WHERE id=p_id;
 IF NOT FOUND THEN RAISE EXCEPTION 'Booking not found' USING ERRCODE='P0002'; END IF;
 IF p_role='passenger' AND b.owner_id<>p_user THEN RAISE EXCEPTION 'This booking belongs to another passenger' USING ERRCODE='42501'; END IF;
 SELECT * INTO t FROM coursework.trips WHERE id=b.trip_id FOR UPDATE;
 PERFORM 1 FROM coursework.seats WHERE id=b.seat_id FOR UPDATE;
 SELECT * INTO b FROM coursework.bookings WHERE id=p_id FOR UPDATE;
 IF b.status<>'confirmed' OR t.status<>'published' OR t.departure_at<=now() THEN RAISE EXCEPTION 'Only confirmed future booking can be cancelled before boarding' USING ERRCODE='P0001'; END IF;
 IF p_role='cashier' THEN PERFORM coursework.require_shift(p_user,p_role,t.departure_station_id); END IF;
 UPDATE coursework.bookings SET status='cancelled',cancelled_at=now() WHERE id=p_id RETURNING * INTO b;
 RETURN b;
END $$;

CREATE OR REPLACE PROCEDURE coursework.cancel_trip(p_user uuid,p_role text,p_id uuid,p_reason text) LANGUAGE plpgsql SET search_path=pg_catalog,coursework AS $$
DECLARE t coursework.trips;
BEGIN
 PERFORM coursework.assert_context(p_user,p_role);
 IF p_role<>'dispatcher' THEN RAISE EXCEPTION 'Dispatcher context required' USING ERRCODE='42501'; END IF;
 SELECT * INTO t FROM coursework.trips WHERE id=p_id FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'Trip not found' USING ERRCODE='P0002'; END IF;
 IF t.status<>'published' OR t.departure_at<=now() THEN RAISE EXCEPTION 'Only future published trip can be cancelled' USING ERRCODE='P0001'; END IF;
 IF length(trim(coalesce(p_reason,'')))<3 THEN RAISE EXCEPTION 'Cancellation reason required' USING ERRCODE='22023'; END IF;
 PERFORM 1 FROM coursework.seats WHERE trip_id=p_id ORDER BY id FOR UPDATE;
 UPDATE coursework.trips SET status='cancelled',cancellation_reason=p_reason WHERE id=p_id;
 UPDATE coursework.bookings SET status='trip_cancelled',cancelled_at=now() WHERE trip_id=p_id AND status IN ('confirmed','boarded');
END $$;

-- Private schema: no default PUBLIC function access, no Supabase REST roles.
REVOKE ALL ON ALL TABLES IN SCHEMA coursework FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA coursework FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA coursework FROM PUBLIC;
REVOKE ALL ON ALL PROCEDURES IN SCHEMA coursework FROM PUBLIC;
ALTER DEFAULT PRIVILEGES IN SCHEMA coursework REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
COMMIT;
