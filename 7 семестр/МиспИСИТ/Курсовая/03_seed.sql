-- =============================================================================
-- 03_seed.sql — начальные данные для демонстрации UC на защите.
-- Выполняется install_db.ps1 после 01_schema и 02_routines.
-- Пароли учёток: см. Справка_для_защиты.txt (в БД — crypt/bcrypt через pgcrypto).
-- =============================================================================

\connect isup
SET search_path TO isup, public;

-- Справочник ролей (код → подпись в интерфейсе app.js ROLE_NAME)
INSERT INTO role (code, name) VALUES
    ('accountant', 'Бухгалтер по расчётам'),
    ('approver', 'Согласующий руководитель'),
    ('treasurer', 'Казначей'),
    ('chief', 'Главный бухгалтер'),
    ('financier', 'Финансист'),
    ('admin', 'Администратор');

-- Учётные записи; роли назначаются в user_role ниже
INSERT INTO app_user (login, full_name, password_hash) VALUES
    ('i.lavreshin', 'Лаврешин И.А.', crypt('buh', gen_salt('bf'))),
    ('a.approver', 'Согласующий руководитель', crypt('approve', gen_salt('bf'))),
    ('t.treasurer', 'Казначей пилота', crypt('treas', gen_salt('bf'))),
    ('g.chief', 'Главный бухгалтер', crypt('chief', gen_salt('bf'))),
    ('f.finance', 'Финансист', crypt('fin', gen_salt('bf'))),
    ('admin', 'Администратор ИСУП', crypt('admin', gen_salt('bf')));

INSERT INTO user_role (user_id, role_code)
SELECT u.id, r.role_code
FROM app_user u
JOIN (VALUES
    ('i.lavreshin', 'accountant'),
    ('a.approver', 'approver'),
    ('t.treasurer', 'treasurer'),
    ('g.chief', 'chief'),
    ('f.finance', 'financier'),
    ('admin', 'admin')
) AS r(login, role_code) ON r.login = u.login;

-- Контрагенты, договоры, статьи ДДС, ЦФО, маршруты согласования
INSERT INTO counterparty (inn, name, bank_account, bik) VALUES
    ('7815123456', 'ООО «Север»', '40702810100000000001', '044030001'),
    ('7815223456', 'ООО «Вектор»', '40702810100000000002', '044030001'),
    ('7816123456', 'ООО «БалтТранс»', '40702810100000000003', '044030001'),
    ('7701234567', 'АО «НеваСвязь»', '40702810100000000004', '044030001'),
    ('7801987654', 'ООО «КанцОпт»', '40702810100000000005', '044030001');

INSERT INTO contract (counterparty_id, number, signed_on)
SELECT id, 'Д-' || inn, DATE '2026-01-15' FROM counterparty;

INSERT INTO cashflow_item (code, name, direction) VALUES
    ('DDS-01', 'Услуги связи', 'out'),
    ('DDS-02', 'Аренда', 'out'),
    ('DDS-03', 'Закупка материалов', 'out'),
    ('DDS-04', 'Поступления от заказчиков', 'in'),
    ('DDS-05', 'Командировочные расходы', 'out');

INSERT INTO cfo (code, name) VALUES
    ('FES-1', 'Финэкономслужба'),
    ('IT-1', 'Отдел ИТ'),
    ('ADM-1', 'Администрация');

INSERT INTO approval_route (name, min_amount, max_amount) VALUES
    ('Базовый до 100 000', 0, 100000),
    ('Расширенный свыше 100 000', 100000.01, NULL);

INSERT INTO approval_level (route_id, level_no, role_code, limit_amount)
SELECT r.id, 1, 'approver', 100000 FROM approval_route r WHERE r.name = 'Базовый до 100 000';

INSERT INTO approval_level (route_id, level_no, role_code, limit_amount)
SELECT r.id, 1, 'approver', 100000 FROM approval_route r WHERE r.name = 'Расширенный свыше 100 000';

INSERT INTO approval_level (route_id, level_no, role_code, limit_amount)
SELECT r.id, 2, 'approver', 1000000 FROM approval_route r WHERE r.name = 'Расширенный свыше 100 000';

INSERT INTO approval_limit (id, cfo_id, title, limit_amount, version)
SELECT 7, id, 'Лимит согласования ФЭС', 100000, 1 FROM cfo WHERE code = 'FES-1';

INSERT INTO doc_counter (kind, last_no) VALUES ('payment', 246), ('registry', 10);

-- PL-245: статус «к оплате» (сценарий UC-3).
INSERT INTO payment (
    number, direction, counterparty_id, contract_id, basis, amount,
    cashflow_item_id, cfo_id, due_date, status, created_by
)
SELECT 'PL-245', 'out', c.id, ct.id, 'Счёт-099', 56000,
       i.id, f.id, DATE '2026-12-24', 'to_pay', u.id
FROM counterparty c
JOIN contract ct ON ct.counterparty_id = c.id
JOIN cashflow_item i ON i.code = 'DDS-05'
JOIN cfo f ON f.code = 'IT-1'
JOIN app_user u ON u.login = 'i.lavreshin'
WHERE c.inn = '7801987654';

INSERT INTO attachment (payment_id, file_name, doc_type, uploaded_by)
SELECT p.id, 'schet-099.pdf', 'invoice', p.created_by FROM payment p WHERE p.number = 'PL-245';

INSERT INTO approval_task (payment_id, level_id, status, decided_by, decided_at)
SELECT p.id, l.id, 'approved', u.id, now() - interval '2 hours'
FROM payment p
JOIN approval_route r ON r.name = 'Базовый до 100 000'
JOIN approval_level l ON l.route_id = r.id AND l.level_no = 1
JOIN app_user u ON u.login = 'a.approver'
WHERE p.number = 'PL-245';

-- PL-237: отправлен — расхождение с выпиской 119 500 по «Счёт-118» (UC-4).
INSERT INTO payment (
    number, direction, counterparty_id, contract_id, basis, amount,
    cashflow_item_id, cfo_id, due_date, status, created_by
)
SELECT 'PL-237', 'out', c.id, ct.id, 'Счёт-118', 120000,
       i.id, f.id, DATE '2026-12-21', 'sent', u.id
FROM counterparty c
JOIN contract ct ON ct.counterparty_id = c.id
JOIN cashflow_item i ON i.code = 'DDS-03'
JOIN cfo f ON f.code = 'IT-1'
JOIN app_user u ON u.login = 'i.lavreshin'
WHERE c.inn = '7816123456';

-- PL-238: отправлен (сверка по строке выписки «Счёт-117», UC-4).
INSERT INTO payment (
    number, direction, counterparty_id, contract_id, basis, amount,
    cashflow_item_id, cfo_id, due_date, status, created_by
)
SELECT 'PL-238', 'out', c.id, ct.id, 'П/п по счёту 117', 85000,
       i.id, f.id, DATE '2026-12-18', 'sent', u.id
FROM counterparty c
JOIN contract ct ON ct.counterparty_id = c.id
JOIN cashflow_item i ON i.code = 'DDS-01'
JOIN cfo f ON f.code = 'FES-1'
JOIN app_user u ON u.login = 'i.lavreshin'
WHERE c.inn = '7815123456';

INSERT INTO attachment (payment_id, file_name, doc_type, uploaded_by)
SELECT p.id, 'schet-117-sent.pdf', 'invoice', p.created_by FROM payment p WHERE p.number = 'PL-238';

-- PL-246: на согласовании (сценарий UC-2).
INSERT INTO payment (
    number, direction, counterparty_id, contract_id, basis, amount,
    cashflow_item_id, cfo_id, due_date, status, created_by
)
SELECT 'PL-246', 'out', c.id, ct.id, 'Счёт-117', 85000,
       i.id, f.id, DATE '2026-12-20', 'approval', u.id
FROM counterparty c
JOIN contract ct ON ct.counterparty_id = c.id
JOIN cashflow_item i ON i.code = 'DDS-01'
JOIN cfo f ON f.code = 'FES-1'
JOIN app_user u ON u.login = 'i.lavreshin'
WHERE c.inn = '7815123456';

INSERT INTO attachment (payment_id, file_name, doc_type, uploaded_by)
SELECT p.id, 'schet-117.pdf', 'invoice', p.created_by FROM payment p WHERE p.number = 'PL-246';

INSERT INTO approval_task (payment_id, level_id, status)
SELECT p.id, l.id, 'pending'
FROM payment p
JOIN approval_route r ON r.name = 'Базовый до 100 000'
JOIN approval_level l ON l.route_id = r.id AND l.level_no = 1
WHERE p.number = 'PL-246';

-- Исполненный платёж для отчёта ДДС и сверки.
INSERT INTO payment (
    number, direction, counterparty_id, contract_id, basis, amount,
    cashflow_item_id, cfo_id, due_date, status, created_by
)
SELECT 'PL-240', 'out', c.id, ct.id, 'Счёт-110', 42000,
       i.id, f.id, DATE '2026-12-05', 'executed', u.id
FROM counterparty c
JOIN contract ct ON ct.counterparty_id = c.id
JOIN cashflow_item i ON i.code = 'DDS-02'
JOIN cfo f ON f.code = 'ADM-1'
JOIN app_user u ON u.login = 'i.lavreshin'
WHERE c.inn = '7815223456';

INSERT INTO payment (
    number, direction, counterparty_id, contract_id, basis, amount,
    cashflow_item_id, cfo_id, due_date, status, created_by
)
SELECT 'PL-241', 'in', c.id, ct.id, 'Акт-12', 150000,
       i.id, f.id, DATE '2026-12-08', 'executed', u.id
FROM counterparty c
JOIN contract ct ON ct.counterparty_id = c.id
JOIN cashflow_item i ON i.code = 'DDS-04'
JOIN cfo f ON f.code = 'FES-1'
JOIN app_user u ON u.login = 'i.lavreshin'
WHERE c.inn = '7701234567';

-- Банковская выписка (три строки под демо UC-4: точное совпадение, расхождение 119500 vs 120000)
INSERT INTO bank_statement (period_from, period_to, source, loaded_by)
SELECT DATE '2026-12-01', DATE '2026-12-31', 'Выписка банка пилота', id
FROM app_user WHERE login = 'i.lavreshin';

INSERT INTO statement_line (statement_id, operation_date, amount, purpose, counterparty_inn)
SELECT s.id, DATE '2026-12-06', 42000, 'Оплата по счёту 110', '7815223456'
FROM bank_statement s;

INSERT INTO statement_line (statement_id, operation_date, amount, purpose, counterparty_inn)
SELECT s.id, DATE '2026-12-18', 85000, 'Оплата по счёту 117', '7815123456'
FROM bank_statement s;

INSERT INTO statement_line (statement_id, operation_date, amount, purpose, counterparty_inn)
SELECT s.id, DATE '2026-12-21', 119500, 'Оплата по счёту 118', '7816123456'
FROM bank_statement s;
