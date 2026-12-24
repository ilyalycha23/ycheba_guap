-- =============================================================================
-- 01_schema.sql — таблицы БД isup (схема isup). Бизнес-правила в 02_routines.sql.
-- install_db.ps1 выполняет этот файл первым: пересоздаёт БД isup на порту 55441.
-- =============================================================================
-- ИСУП: физическая схема. Вариант предметной области — учёт платежей (РиАТ, вариант 9).
DROP DATABASE IF EXISTS isup_replica;
DROP DATABASE IF EXISTS isup;

CREATE DATABASE isup;
\connect isup

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE SCHEMA isup;
SET search_path TO isup, public;

-- === Пользователи и роли (вход через authenticate в 02_routines.sql) ===
-- role: код роли (accountant, approver, …) для проверок user_has_role
CREATE TABLE role (
    code        text PRIMARY KEY,
    name        text NOT NULL UNIQUE
);

-- app_user: логин, ФИО, password_hash (crypt); is_active — запрет входа
CREATE TABLE app_user (
    id              integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    login           text NOT NULL UNIQUE,
    full_name       text NOT NULL,
    password_hash   text NOT NULL,
    is_active       boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now()
);

-- user_role: связь многие-ко-многим пользователь ↔ роли
CREATE TABLE user_role (
    user_id     integer NOT NULL REFERENCES app_user (id),
    role_code   text NOT NULL REFERENCES role (code),
    assigned_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, role_code)
);

-- === Справочники (UC-6) ===
-- counterparty: ИНН, реквизиты; CHECK на длину счёта/БИК; реплицируется в isup_replica
CREATE TABLE counterparty (
    id            integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    inn           varchar(12) NOT NULL UNIQUE
                  CHECK (inn ~ '^[0-9]{10}([0-9]{2})?$'),
    name          text NOT NULL CHECK (length(btrim(name)) > 0),
    bank_account  varchar(20) CHECK (bank_account IS NULL OR bank_account ~ '^[0-9]{20}$'),
    bik           varchar(9) CHECK (bik IS NULL OR bik ~ '^[0-9]{9}$'),
    is_active     boolean NOT NULL DEFAULT true
);

-- contract: договор с контрагентом (опционально в платеже)
CREATE TABLE contract (
    id               integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    counterparty_id  integer NOT NULL REFERENCES counterparty (id),
    number           text NOT NULL,
    signed_on        date NOT NULL,
    UNIQUE (counterparty_id, number)
);

-- cashflow_item: статья отчёта ДДС (код DDS-..), direction in/out
CREATE TABLE cashflow_item (
    id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code       text NOT NULL UNIQUE,
    name       text NOT NULL,
    direction  text NOT NULL CHECK (direction IN ('in', 'out')),
    is_active  boolean NOT NULL DEFAULT true
);

-- cfo: центр финансовой ответственности (ЦФО)
CREATE TABLE cfo (
    id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code       text NOT NULL UNIQUE,
    name       text NOT NULL,
    is_active  boolean NOT NULL DEFAULT true
);

-- === Маршрут и уровни согласования (UC-2) ===
-- approval_route: маршрут по диапазону суммы min_amount…max_amount
CREATE TABLE approval_route (
    id          integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        text NOT NULL UNIQUE,
    min_amount  numeric(14, 2) NOT NULL DEFAULT 0 CHECK (min_amount >= 0),
    max_amount  numeric(14, 2) CHECK (max_amount IS NULL OR max_amount > min_amount),
    is_active   boolean NOT NULL DEFAULT true
);

-- approval_level: уровень маршрута — role_code согласующего и limit_amount
CREATE TABLE approval_level (
    id            integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    route_id      integer NOT NULL REFERENCES approval_route (id),
    level_no      integer NOT NULL CHECK (level_no > 0),
    role_code     text NOT NULL REFERENCES role (code),
    limit_amount  numeric(14, 2) NOT NULL CHECK (limit_amount > 0),
    UNIQUE (route_id, level_no)
);

-- === Платёжный документ (UC-1…UC-3) ===
-- payment.status: draft→approval→to_pay→sent→executed или rejected; basis+amount уникальны пока не rejected
CREATE TABLE payment (
    id                 integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    number             text NOT NULL UNIQUE,
    direction          text NOT NULL CHECK (direction IN ('in', 'out')),
    counterparty_id    integer NOT NULL REFERENCES counterparty (id),
    contract_id        integer REFERENCES contract (id),
    basis              text NOT NULL CHECK (length(btrim(basis)) > 0),
    amount             numeric(14, 2) NOT NULL CHECK (amount > 0),
    currency           char(3) NOT NULL DEFAULT 'RUB' CHECK (currency = 'RUB'),
    cashflow_item_id   integer NOT NULL REFERENCES cashflow_item (id),
    cfo_id             integer NOT NULL REFERENCES cfo (id),
    due_date           date NOT NULL,
    status             text NOT NULL CHECK (status IN (
                           'draft', 'approval', 'to_pay', 'sent', 'executed', 'rejected'
                       )),
    created_by         integer NOT NULL REFERENCES app_user (id),
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now()
);

-- Один действующий платёж на пару «основание + сумма». Отклонённый документ пару освобождает.
CREATE UNIQUE INDEX payment_basis_amount_active
    ON payment (basis, amount)
    WHERE status <> 'rejected';

-- attachment: метаданные файла-основания (имя файла, тип); UC-1 требует при submit
CREATE TABLE attachment (
    id           integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payment_id   integer NOT NULL REFERENCES payment (id) ON DELETE CASCADE,
    file_name    text NOT NULL CHECK (length(btrim(file_name)) > 0),
    doc_type     text NOT NULL CHECK (doc_type IN ('invoice', 'contract', 'request', 'other')),
    uploaded_by  integer NOT NULL REFERENCES app_user (id),
    uploaded_at  timestamptz NOT NULL DEFAULT now()
);

-- approval_task: экземпляр согласования на уровне; status pending/approved/rejected/escalated
CREATE TABLE approval_task (
    id          integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payment_id  integer NOT NULL REFERENCES payment (id),
    level_id    integer NOT NULL REFERENCES approval_level (id),
    status      text NOT NULL CHECK (status IN ('pending', 'approved', 'rejected', 'escalated')),
    decided_by  integer REFERENCES app_user (id),
    comment     text,
    decided_at  timestamptz,
    UNIQUE (payment_id, level_id),
    CHECK (
        (status = 'pending' AND decided_by IS NULL AND decided_at IS NULL)
        OR (status <> 'pending' AND decided_by IS NOT NULL AND decided_at IS NOT NULL)
    ),
    CHECK (status <> 'rejected' OR (comment IS NOT NULL AND length(btrim(comment)) > 0))
);

-- === Реестр на оплату в банк (UC-3) ===
-- registry: пакет платежей, переданный в банк (номер RG-, sent_at)
CREATE TABLE registry (
    id             integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    number         text NOT NULL UNIQUE,
    registry_date  date NOT NULL,
    status         text NOT NULL CHECK (status IN ('draft', 'sent')),
    created_by     integer NOT NULL REFERENCES app_user (id),
    created_at     timestamptz NOT NULL DEFAULT now(),
    sent_at        timestamptz,
    CHECK ((status = 'draft' AND sent_at IS NULL) OR (status = 'sent' AND sent_at IS NOT NULL))
);

-- registry_line: состав реестра; один payment только в одном реестре (UNIQUE payment_id)
CREATE TABLE registry_line (
    registry_id  integer NOT NULL REFERENCES registry (id),
    payment_id   integer NOT NULL REFERENCES payment (id),
    amount       numeric(14, 2) NOT NULL CHECK (amount > 0),
    PRIMARY KEY (registry_id, payment_id),
    UNIQUE (payment_id)
);

-- === Банковская выписка и сверка (UC-4) ===
-- bank_statement: заголовок выписки за период (в seed одна выписка на декабрь)
CREATE TABLE bank_statement (
    id           integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    period_from  date NOT NULL,
    period_to    date NOT NULL,
    source       text NOT NULL,
    loaded_by    integer NOT NULL REFERENCES app_user (id),
    loaded_at    timestamptz NOT NULL DEFAULT now(),
    CHECK (period_to >= period_from)
);

-- statement_line: операция из выписки (сумма, назначение, ИНН) — сверяется в UC-4
CREATE TABLE statement_line (
    id                 integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    statement_id       integer NOT NULL REFERENCES bank_statement (id),
    operation_date     date NOT NULL,
    amount             numeric(14, 2) NOT NULL CHECK (amount > 0),
    purpose            text NOT NULL,
    counterparty_inn   varchar(12)
);

-- matching: результат сверки строки выписки с платежом (1:1 по statement_line_id)
CREATE TABLE matching (
    id                 integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    statement_line_id  integer NOT NULL UNIQUE REFERENCES statement_line (id),
    payment_id         integer REFERENCES payment (id),
    status             text NOT NULL CHECK (status IN ('matched', 'mismatch', 'unmatched', 'accepted_diff')),
    difference         numeric(14, 2) NOT NULL DEFAULT 0,
    decided_by         integer REFERENCES app_user (id),
    comment            text,
    decided_at         timestamptz,
    CHECK (
        status <> 'accepted_diff'
        OR (comment IS NOT NULL AND length(btrim(comment)) > 0 AND decided_by IS NOT NULL)
    )
);

-- === Журнал событий (все UC, write_audit) ===
CREATE TABLE audit_log (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    occurred_at  timestamptz NOT NULL DEFAULT now(),
    user_id      integer REFERENCES app_user (id),
    event_code   text NOT NULL,
    entity_name  text NOT NULL,
    entity_id    text,
    details      jsonb NOT NULL DEFAULT '{}'::jsonb
);

-- Общий объект для демонстрации репликации слиянием: лимит согласующего по ЦФО.
-- approval_limit: демо-объект для темы репликации/слияния (не основной UC)
CREATE TABLE approval_limit (
    id            integer PRIMARY KEY,
    cfo_id        integer NOT NULL REFERENCES cfo (id),
    title         text NOT NULL,
    limit_amount  numeric(14, 2) NOT NULL CHECK (limit_amount > 0),
    version       integer NOT NULL DEFAULT 1 CHECK (version > 0)
);

-- doc_counter: последний номер для kind payment/registry (функция next_number)
CREATE TABLE doc_counter (
    kind    text PRIMARY KEY,
    last_no integer NOT NULL CHECK (last_no >= 0)
);
