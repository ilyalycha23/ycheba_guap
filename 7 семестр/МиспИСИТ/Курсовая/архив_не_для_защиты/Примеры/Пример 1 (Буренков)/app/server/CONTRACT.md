# Railway API — frontend contract

Base URL `/api`. JSON, snake_case fields, UUID identifiers, ISO timestamps, money in RUB (decimal strings from PostgreSQL). Dates and operational days use Europe/Moscow. Auth: `Authorization: Bearer <Supabase access_token>`. Supabase Auth manages registration/login/logout; the backend verifies each token using `auth.getUser(token)`. Invalid supplied token → 401, never guest fallback.

`GET /api/bootstrap` → `{stations, trips, roles: [], user: null}` for guests. Authenticated → same keys, `user: {id,email,name}`, `roles: string[]` of authorized contexts. Every verified user has passenger context; staff assignments come exclusively from `coursework.user_roles`. Superuser can select all contexts. No metadata/localStorage roles are trusted.

`GET /api/search?from=UUID&to=UUID&date=YYYY-MM-DD&number=...` is public and returns `{trips}` (same trip fields as bootstrap), ordered by departure then ID. All filters are optional; empty strings omit the filter. `from`/`to` are departure/arrival station UUIDs; `date` is a real calendar date selecting `[00:00, next 00:00)` in Europe/Moscow; `number` is a literal case-insensitive substring, trimmed, 1–20 characters. Repeated/non-string filters, invalid UUIDs/dates and overlong numbers return HTTP 400. Only future published trips are returned; no matches → `{trips:[]}`. SQL applies station equality and timestamp ranges directly to indexed columns using parameters.

`GET /api/state?role=passenger` requires auth, returns the data object directly: `{stations,routes,trips,seats,bookings,shifts,service_days,repairs,inventories,assets,schemes,summary,audit}`. All keys always exist; inaccessible collections are `[]`. Passenger sees only own bookings, no staff collections/audit, but all public trip seats with `available` boolean. Catalogs include routes `station_ids`, schemes `seats`. Trips include `stops` snapshot, departure/arrival station IDs, `price`, `total_seats`, `available_seats`. Bootstrap trips = future published only; staff state includes historical/cancelled trips. Booking includes trip/seat IDs, status, passenger_name, price, owner_id, created_at, boarded_at. No passenger names or owner IDs occur in public seats/trips. Staff booking access is limited to cashier/controller contexts; superuser selects those contexts for demonstrations.

`POST /api/action` body `{action,role,payload:{...}}` → `{ok:true,message,data?}`. Errors `{ok:false,message,code}` with HTTP 400 validation, 401 auth, 403 role/ownership, 404 missing, 409 business conflict, 503 database unavailable. Refresh state after success. No fake success on database error.

Staff visibility: cashier `bookings` contains only tickets whose `shift_id` belongs to that real user's cashier shifts, including closed shifts; online tickets are excluded. Controller `bookings` is empty without a current open controller shift and open current service. With that shift, only tickets for trips departing its station are returned, with fields `{id,trip_id,seat_id,passenger_name,status,boarded_at}`; the `board` result uses the same fields.

## Actions and exact payloads

- `book` (passenger/cashier): `{trip_id,seat_id,passenger_name}`. Cashier additionally `{owner_id?}` verified existing account UUID (default cashier own ID). Price is always server trip tariff. Cashier requires own active shift and current station service. Passenger never sends owner/price/status. Result `data` = booking.
- `cancel_booking` (passenger/cashier): `{id}`. Passenger own booking only; cashier active shift at departure station; only confirmed future booking, no refund after boarding. Result booking.
- `board` (controller): `{id,trip_id}`. Own active shift at departure station, current ready service, trip matches ticket, confirmed status; repeated boarding refused. Boarding permitted on departure calendar day through arrival time. Result booking.
- `station_upsert` (catalog): `{id?,code,name}`. Unique uppercase code. Existing published snapshots stay unchanged.
- `route_create` (dispatcher): `{name,station_ids:[uuid,uuid,...]}`. At least two distinct stations; no repeats.
- `schema_create` (catalog): `{name,seats:[{carriage:1,number:"1",class:"standard"},...]}`. Unique carriage/number, immutable definition after creation.
- `asset_create` (catalog): `{station_id,code,name,quantity}`. quantity nonnegative integer; station+code unique.
- `trip_publish` (dispatcher): `{route_id,scheme_id,train_number,departure_at,arrival_at,price}`. Future departure, arrival later, positive tariff; atomically creates immutable route/station/seat snapshot and seat fund. Unique train_number+departure_at. Result trip.
- `trip_cancel` (dispatcher): `{id,reason}`. Future published trip only; atomically cancels confirmed and boarded bookings as `trip_cancelled`, closes sales. Result trip.
- `fare_update` (catalog): `{trip_id,price}`. Future published trip, positive price. Existing booking prices unchanged.
- `service_open` (station): `{station_id,checklist:{cash_desks:true,platforms:true,hall:true,passages:true},notes?}`. Current Moscow day, unique station/day. All readiness flags mandatory true. Result service day.
- `service_close` (station): `{id,notes?}`. Own service record; no active shifts, closes atomically. Closed day cannot reopen.
- `shift_open` (cashier/controller): `{station_id}`. Current service ready; at most one active shift per real user across roles. Result shift.
- `shift_close` (cashier/controller): `{id}`. Own still-open shift in selected context, including a previous service date; unresolved persisted drafts prevent closing. Locks original service then shift. Sales/boarding still require current service and shift.
- `draft_save` (cashier/controller): `{shift_id,content:{...},id?}`. Own open shift; persisted unfinished work.
- `draft_discard` (cashier/controller): `{id}`. Own pending draft in a still-open shift, including a previous service date; marks discarded. Finalized book/board may include optional `draft_id`; successful operation marks it completed atomically.
- `repair_create` (repair): `{asset_id,description}`. Result repair with author, station and asset.
- `repair_close` (repair): `{id,resolution}`. Open repair only; resolution and closing author/time retained.
- `inventory_create` (inventory): `{asset_id,inventory_date:"YYYY-MM-DD",actual_quantity,notes?}`. Asset implies station; date+asset+station unique. expected_quantity snapshotted from asset, discrepancy computed by DB. Result inventory.
- `role_grant` / `role_revoke` (superuser): `{user_id,role}`. Target must be an existing verified profile; no modifications of own assignments; API cannot grant/revoke `superuser`. Initial superuser assigned by DBA out of band. Result assignment/revocation.

`summary` is an object containing SQL-computed occupancy and daily booking/return statistics (passenger statistics restricted to own bookings). `audit` is latest 100 meaningful events, only superuser context. Service/shift ownership always refers to actual authenticated user, including demonstrations by superuser. All business timestamps come from DB.

Public search uses `/api/search` with the filters above. Seats sold for the whole route only. Immediate confirmed educational booking without payment; UI text «Бронь подтверждена».

## Run / dependencies

Root app package maintained separately. Runtime dependency names: `express`, `pg`, `dotenv`, `@supabase/supabase-js`. Entrypoint `node server/index.js` from app, or `node app/server/index.js` from coursework root. ESM modules must be enabled by app package `"type":"module"`.

Environment: `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_ANON_KEY` (or `SUPABASE_PUBLISHABLE_KEY`), optional `PORT=4311`, `HOST=127.0.0.1`, `APP_ORIGIN=http://localhost:5173`, `PG_CA_FILE` PEM trusted CA. pg TLS always enabled with certificate verification. DB credentials must remain server-only. For isolated integration tests the runner uses a separate real local PostgreSQL database on loopback and never uses DATABASE_URL as its target.

SQL setup is explicit: `node app/scripts/query.js sql/schema.sql`, then `node app/scripts/query.js sql/seed.sql`. Nothing applies automatically on backend start. Use a private, unexposed `coursework` schema; no client SQL/RPC permissions. Database connection role must own schema or receive explicit privileges from DBA. See SQL README for demonstrations and bootstrap role assignment.
