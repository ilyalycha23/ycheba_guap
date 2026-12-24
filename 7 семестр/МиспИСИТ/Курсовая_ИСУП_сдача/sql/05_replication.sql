-- Логическая репликация справочников и демонстрация слияния лимита.
-- Издатель: база isup. Подписчик: база isup_replica на том же учебном кластере.

\connect postgres
SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'isup_replica' AND pid <> pg_backend_pid();
DROP DATABASE IF EXISTS isup_replica;
CREATE DATABASE isup_replica;

\connect isup
DROP PUBLICATION IF EXISTS isup_dict_pub;
CREATE PUBLICATION isup_dict_pub FOR TABLE isup.counterparty, isup.cashflow_item, isup.cfo;

-- Контур слияния: центр и узел ЦФО могут менять одну статью лимита.
DROP SCHEMA IF EXISTS office CASCADE;
DROP SCHEMA IF EXISTS node_fes CASCADE;
CREATE SCHEMA office;
CREATE SCHEMA node_fes;

CREATE TABLE office.approval_limit (
    id integer PRIMARY KEY,
    title text NOT NULL,
    limit_amount numeric(14, 2) NOT NULL,
    version integer NOT NULL
);
CREATE TABLE node_fes.approval_limit (
    id integer PRIMARY KEY,
    title text NOT NULL,
    limit_amount numeric(14, 2) NOT NULL,
    version integer NOT NULL
);

INSERT INTO office.approval_limit SELECT id, title, limit_amount, version FROM isup.approval_limit;
INSERT INTO node_fes.approval_limit SELECT * FROM office.approval_limit;

-- check_limit_conflict: сравнивает лимит id=7 в office и node_fes; при расхождении — EXCEPTION.
CREATE OR REPLACE FUNCTION office.check_limit_conflict()
RETURNS text
LANGUAGE plpgsql
AS $$
DECLARE
    a office.approval_limit%ROWTYPE;
    b node_fes.approval_limit%ROWTYPE;
BEGIN
    SELECT * INTO a FROM office.approval_limit WHERE id = 7;
    SELECT * INTO b FROM node_fes.approval_limit WHERE id = 7;
    IF a.title IS DISTINCT FROM b.title OR a.limit_amount IS DISTINCT FROM b.limit_amount THEN
        RAISE EXCEPTION 'Конфликт слияния лимита 7: центр «%» / %, узел «%» / %',
            a.title, a.limit_amount, b.title, b.limit_amount;
    END IF;
    RETURN 'Конфликта нет: версии лимита совпадают';
END;
$$;

-- resolve_limit_conflict: копирует лимит с «центра» (office) на «узел» (node_fes), затем check_limit_conflict.
CREATE OR REPLACE FUNCTION office.resolve_limit_conflict()
RETURNS text
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE node_fes.approval_limit n
       SET title = o.title,
           limit_amount = o.limit_amount,
           version = o.version
      FROM office.approval_limit o
     WHERE n.id = o.id AND o.id = 7;
    RETURN office.check_limit_conflict();
END;
$$;

\connect isup_replica
CREATE SCHEMA isup;
CREATE TABLE isup.counterparty (
    id integer PRIMARY KEY,
    inn varchar(12) NOT NULL UNIQUE,
    name text NOT NULL,
    bank_account varchar(20),
    bik varchar(9),
    is_active boolean NOT NULL DEFAULT true
);
CREATE TABLE isup.cashflow_item (
    id integer PRIMARY KEY,
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    direction text NOT NULL,
    is_active boolean NOT NULL DEFAULT true
);
CREATE TABLE isup.cfo (
    id integer PRIMARY KEY,
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    is_active boolean NOT NULL DEFAULT true
);

-- Слот создаётся отдельно: CREATE SUBSCRIPTION внутри той же транзакции может ждать собственный снимок.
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
