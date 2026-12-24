-- Повторное создание слота логической репликации и подписки isup_dict_sub (см. 05_replication.sql).
\connect isup
SELECT pg_drop_replication_slot(slot_name)
FROM pg_replication_slots
WHERE slot_name = 'isup_dict_sub';
SELECT pg_create_logical_replication_slot('isup_dict_sub', 'pgoutput');

\connect isup_replica
DROP SUBSCRIPTION IF EXISTS isup_dict_sub;
CREATE SUBSCRIPTION isup_dict_sub
    CONNECTION 'host=127.0.0.1 port=55441 user=postgres dbname=isup'
    PUBLICATION isup_dict_pub
    WITH (create_slot = false, slot_name = 'isup_dict_sub', copy_data = true);