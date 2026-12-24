-- SQL-G: read-only observation, run on publisher and subscriber separately.
-- Actual initial synchronization and INSERT/UPDATE/DELETE are executed by
-- app/tests/replication.mjs, maintained by the main implementation.
-- Do not infer cloud replication from this local stand.
BEGIN READ ONLY;
SELECT current_database(),inet_server_addr(),inet_server_port(),version();
SELECT pubname,schemaname,tablename FROM pg_publication_tables WHERE schemaname='coursework';
SELECT subname,subenabled FROM pg_subscription;
SELECT srrelid::regclass AS relation,srsubstate AS sync_state FROM pg_subscription_rel;
SELECT slot_name,slot_type,active,restart_lsn,confirmed_flush_lsn
FROM pg_replication_slots WHERE slot_name LIKE 'cw%';
SELECT application_name,state,sent_lsn,write_lsn,flush_lsn,replay_lsn
FROM pg_stat_replication WHERE application_name LIKE 'cw%';
SELECT code,name FROM coursework.stations WHERE code='RPTEST';
ROLLBACK;
