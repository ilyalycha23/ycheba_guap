\connect isup
SET search_path TO isup, public;

-- =============================================================================
-- Бизнес-логика ИСУП в PostgreSQL.
-- Клиент (app.js) → server.js (маршрут /api/...) → SELECT isup.<функция>(...).
-- Ограничения данных также в 01_schema.sql (CHECK, UNIQUE) и в триггерах ниже.
-- =============================================================================

-- next_number: выдаёт следующий номер документа ('payment'→PL-247, 'registry'→RG-11).
-- Счётчик хранится в doc_counter; вызывается из register_payment и create_and_send_registry.
CREATE OR REPLACE FUNCTION next_number(p_kind text, p_prefix text)
RETURNS text
LANGUAGE plpgsql
AS $$
DECLARE
    n integer;
BEGIN
    INSERT INTO doc_counter (kind, last_no) VALUES (p_kind, 0)
    ON CONFLICT (kind) DO NOTHING;
    UPDATE doc_counter SET last_no = last_no + 1 WHERE kind = p_kind
    RETURNING last_no INTO n;
    RETURN p_prefix || n::text;
END;
$$;

-- write_audit: INSERT в audit_log (кто, событие, сущность, id, json с деталями).
-- Пишут все UC-функции и триггер trg_audit_counterparty.
CREATE OR REPLACE FUNCTION write_audit(
    p_user_id integer,
    p_event text,
    p_entity text,
    p_entity_id text,
    p_details jsonb DEFAULT '{}'::jsonb
) RETURNS void
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO audit_log (user_id, event_code, entity_name, entity_id, details)
    VALUES (p_user_id, p_event, p_entity, p_entity_id, COALESCE(p_details, '{}'::jsonb));
END;
$$;

-- user_has_role: true, если у пользователя есть role_code и учётка is_active.
CREATE OR REPLACE FUNCTION user_has_role(p_user_id integer, p_role text)
RETURNS boolean
LANGUAGE sql
STABLE
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM user_role ur
        JOIN app_user u ON u.id = ur.user_id
        WHERE ur.user_id = p_user_id
          AND ur.role_code = p_role
          AND u.is_active
    );
$$;

-- authenticate: проверка логина/пароля через crypt; server.js /api/login читает id и roles[].
CREATE OR REPLACE FUNCTION authenticate(p_login text, p_password text)
RETURNS TABLE (id integer, login text, full_name text, roles text[])
LANGUAGE sql
STABLE
AS $$
    SELECT u.id, u.login, u.full_name,
           COALESCE(array_agg(ur.role_code ORDER BY ur.role_code) FILTER (WHERE ur.role_code IS NOT NULL), '{}')
    FROM app_user u
    LEFT JOIN user_role ur ON ur.user_id = u.id
    WHERE u.login = p_login
      AND u.is_active
      AND u.password_hash = crypt(p_password, u.password_hash)
    GROUP BY u.id, u.login, u.full_name;
$$;

-- Выбор маршрута согласования по сумме платежа (min_amount…max_amount)
CREATE OR REPLACE FUNCTION pick_route(p_amount numeric)
RETURNS integer
LANGUAGE sql
STABLE
AS $$
    SELECT id
    FROM approval_route
    WHERE is_active
      AND p_amount >= min_amount
      AND (max_amount IS NULL OR p_amount <= max_amount)
    ORDER BY min_amount DESC
    LIMIT 1;
$$;

-- Триггер payment: updated_at; запрет отката sent/executed → draft
CREATE OR REPLACE FUNCTION trg_payment_touch()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := now();
    IF TG_OP = 'UPDATE' AND OLD.status IN ('sent', 'executed') AND NEW.status = 'draft' THEN
        RAISE EXCEPTION 'Отправленный или исполненный платёж нельзя вернуть в черновик';
    END IF;
    IF TG_OP = 'UPDATE' AND OLD.status = 'executed' AND NEW.status <> 'executed' THEN
        RAISE EXCEPTION 'Исполненный платёж нельзя перевести в другой статус обычной правкой';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER payment_touch
    BEFORE UPDATE ON payment
    FOR EACH ROW
    EXECUTE FUNCTION trg_payment_touch();

-- Триггер registry_line: только payment.status = to_pay и сумма строки = сумме платежа
CREATE OR REPLACE FUNCTION trg_registry_line_guard()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    st text;
    amt numeric(14, 2);
BEGIN
    SELECT status, amount INTO st, amt FROM payment WHERE id = NEW.payment_id FOR UPDATE;
    IF st IS DISTINCT FROM 'to_pay' THEN
        RAISE EXCEPTION 'В реестр включаются только платежи в статусе «к оплате»';
    END IF;
    IF amt IS DISTINCT FROM NEW.amount THEN
        RAISE EXCEPTION 'Сумма строки реестра должна совпадать с суммой платежа';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER registry_line_guard
    BEFORE INSERT OR UPDATE ON registry_line
    FOR EACH ROW
    EXECUTE FUNCTION trg_registry_line_guard();

-- Триггер counterparty: автозапись INSERT/UPDATE/DELETE в audit_log
CREATE OR REPLACE FUNCTION trg_audit_counterparty()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    PERFORM write_audit(
        NULL,
        TG_OP,
        'counterparty',
        COALESCE(NEW.id, OLD.id)::text,
        jsonb_build_object('inn', COALESCE(NEW.inn, OLD.inn), 'name', COALESCE(NEW.name, OLD.name))
    );
    RETURN COALESCE(NEW, OLD);
END;
$$;

CREATE TRIGGER audit_counterparty
    AFTER INSERT OR UPDATE OR DELETE ON counterparty
    FOR EACH ROW
    EXECUTE FUNCTION trg_audit_counterparty();

-- register_payment (UC-1):
-- 1) Проверка роли accountant и полноты реквизитов.
-- 2) Контрагент/ДДС/ЦФО активны; договор принадлежит контрагенту; нет дубля basis+amount.
-- 3) INSERT payment: status draft или approval; номер через next_number.
-- 4) INSERT attachment при указанном файле; при submit — pick_route + approval_task pending.
CREATE OR REPLACE FUNCTION register_payment(
    p_user_id integer,
    p_direction text,
    p_counterparty_id integer,
    p_contract_id integer,
    p_basis text,
    p_amount numeric,
    p_cashflow_item_id integer,
    p_cfo_id integer,
    p_due_date date,
    p_file_name text,
    p_doc_type text,
    p_submit boolean
) RETURNS integer
LANGUAGE plpgsql
AS $$
DECLARE
    v_id integer;
    v_number text;
    v_route integer;
    v_level integer;
    v_active boolean;
BEGIN
    IF NOT user_has_role(p_user_id, 'accountant') THEN
        RAISE EXCEPTION 'Регистрация платежа доступна бухгалтеру по расчётам';
    END IF;
    IF p_basis IS NULL OR btrim(p_basis) = '' OR p_amount IS NULL OR p_amount <= 0
       OR p_cashflow_item_id IS NULL OR p_cfo_id IS NULL OR p_counterparty_id IS NULL
       OR p_due_date IS NULL OR p_direction NOT IN ('in', 'out') THEN
        RAISE EXCEPTION 'Реквизиты неполные. Платёж не создан';
    END IF;

    SELECT is_active INTO v_active FROM counterparty WHERE id = p_counterparty_id;
    IF v_active IS DISTINCT FROM true THEN
        RAISE EXCEPTION 'Контрагент отсутствует или деактивирован';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM cashflow_item WHERE id = p_cashflow_item_id AND is_active) THEN
        RAISE EXCEPTION 'Статья ДДС не найдена в справочнике';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM cfo WHERE id = p_cfo_id AND is_active) THEN
        RAISE EXCEPTION 'ЦФО не найдено в справочнике';
    END IF;
    IF p_contract_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM contract WHERE id = p_contract_id AND counterparty_id = p_counterparty_id
    ) THEN
        RAISE EXCEPTION 'Договор не принадлежит выбранному контрагенту';
    END IF;
    IF EXISTS (
        SELECT 1 FROM payment
        WHERE basis = btrim(p_basis) AND amount = p_amount AND status <> 'rejected'
    ) THEN
        RAISE EXCEPTION 'Основание уже есть. Вторая запись не создана';
    END IF;
    IF p_submit AND (p_file_name IS NULL OR btrim(p_file_name) = '') THEN
        RAISE EXCEPTION 'Для перевода в согласование нужно вложение основания';
    END IF;

    v_number := next_number('payment', 'PL-');
    INSERT INTO payment (
        number, direction, counterparty_id, contract_id, basis, amount,
        cashflow_item_id, cfo_id, due_date, status, created_by
    ) VALUES (
        v_number, p_direction, p_counterparty_id, p_contract_id, btrim(p_basis), p_amount,
        p_cashflow_item_id, p_cfo_id, p_due_date,
        CASE WHEN p_submit THEN 'approval' ELSE 'draft' END,
        p_user_id
    ) RETURNING id INTO v_id;

    IF p_file_name IS NOT NULL AND btrim(p_file_name) <> '' THEN
        INSERT INTO attachment (payment_id, file_name, doc_type, uploaded_by)
        VALUES (v_id, btrim(p_file_name), COALESCE(p_doc_type, 'invoice'), p_user_id);
    END IF;

    IF p_submit THEN
        v_route := pick_route(p_amount);
        IF v_route IS NULL THEN
            RAISE EXCEPTION 'Нет действующего маршрута согласования для суммы платежа';
        END IF;
        SELECT id INTO v_level
        FROM approval_level
        WHERE route_id = v_route
        ORDER BY level_no
        LIMIT 1;
        INSERT INTO approval_task (payment_id, level_id, status)
        VALUES (v_id, v_level, 'pending');
    END IF;

    PERFORM write_audit(p_user_id, 'REGISTER', 'payment', v_id::text,
        jsonb_build_object('number', v_number, 'amount', p_amount, 'submit', p_submit));
    RETURN v_id;
END;
$$;

-- submit_payment (UC-1, запасной путь): draft + есть вложение → approval + первая задача.
-- В веб-интерфейсе чаще сразу submit при register_payment; функция для полноты модели.
CREATE OR REPLACE FUNCTION submit_payment(p_user_id integer, p_payment_id integer)
RETURNS void
LANGUAGE plpgsql
AS $$
DECLARE
    rec payment%ROWTYPE;
    v_route integer;
    v_level integer;
BEGIN
    IF NOT user_has_role(p_user_id, 'accountant') THEN
        RAISE EXCEPTION 'Перевод в согласование доступен бухгалтеру по расчётам';
    END IF;
    SELECT * INTO rec FROM payment WHERE id = p_payment_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Платёж не найден';
    END IF;
    IF rec.status <> 'draft' THEN
        RAISE EXCEPTION 'В согласование переводится только черновик';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM attachment WHERE payment_id = rec.id) THEN
        RAISE EXCEPTION 'Для перевода в согласование нужно вложение основания';
    END IF;
    v_route := pick_route(rec.amount);
    IF v_route IS NULL THEN
        RAISE EXCEPTION 'Нет действующего маршрута согласования для суммы платежа';
    END IF;
    SELECT id INTO v_level FROM approval_level WHERE route_id = v_route ORDER BY level_no LIMIT 1;
    UPDATE payment SET status = 'approval' WHERE id = rec.id;
    INSERT INTO approval_task (payment_id, level_id, status)
    VALUES (rec.id, v_level, 'pending');
    PERFORM write_audit(p_user_id, 'SUBMIT', 'payment', rec.id::text, '{}'::jsonb);
END;
$$;

-- decide_payment (UC-2):
-- Отклонение → task rejected, payment rejected (нужен комментарий).
-- Утверждение при amount > limit уровня → escalated + новая task на следующий level_no.
-- Утверждение в лимите: если уровней больше нет → to_pay; иначе новая pending на след. уровень.
CREATE OR REPLACE FUNCTION decide_payment(
    p_user_id integer,
    p_task_id integer,
    p_approve boolean,
    p_comment text
) RETURNS text
LANGUAGE plpgsql
AS $$
DECLARE
    t approval_task%ROWTYPE;
    lvl approval_level%ROWTYPE;
    pay payment%ROWTYPE;
    next_level integer;
BEGIN
    IF NOT user_has_role(p_user_id, 'approver') THEN
        RAISE EXCEPTION 'Согласование доступно согласующему руководителю';
    END IF;
    SELECT * INTO t FROM approval_task WHERE id = p_task_id FOR UPDATE;
    IF NOT FOUND OR t.status <> 'pending' THEN
        RAISE EXCEPTION 'Задача согласования не найдена или уже закрыта';
    END IF;
    SELECT * INTO lvl FROM approval_level WHERE id = t.level_id;
    SELECT * INTO pay FROM payment WHERE id = t.payment_id FOR UPDATE;
    IF pay.status <> 'approval' THEN
        RAISE EXCEPTION 'Платёж не находится на согласовании';
    END IF;

    IF NOT p_approve THEN
        IF p_comment IS NULL OR btrim(p_comment) = '' THEN
            RAISE EXCEPTION 'Отклонение без комментария не сохраняется';
        END IF;
        UPDATE approval_task
           SET status = 'rejected', decided_by = p_user_id, comment = btrim(p_comment), decided_at = now()
         WHERE id = t.id;
        UPDATE payment SET status = 'rejected' WHERE id = pay.id;
        PERFORM write_audit(p_user_id, 'REJECT', 'payment', pay.id::text, jsonb_build_object('comment', p_comment));
        RETURN 'rejected';
    END IF;

    IF pay.amount > lvl.limit_amount THEN
        SELECT id INTO next_level
        FROM approval_level
        WHERE route_id = lvl.route_id AND level_no > lvl.level_no
        ORDER BY level_no
        LIMIT 1;
        IF next_level IS NULL THEN
            RAISE EXCEPTION 'Сумма превышает лимит, следующего уровня маршрута нет';
        END IF;
        UPDATE approval_task
           SET status = 'escalated', decided_by = p_user_id, comment = COALESCE(p_comment, 'Эскалация по лимиту'), decided_at = now()
         WHERE id = t.id;
        INSERT INTO approval_task (payment_id, level_id, status)
        VALUES (pay.id, next_level, 'pending');
        PERFORM write_audit(p_user_id, 'ESCALATE', 'payment', pay.id::text, jsonb_build_object('amount', pay.amount));
        RETURN 'escalated';
    END IF;

    UPDATE approval_task
       SET status = 'approved', decided_by = p_user_id, comment = NULLIF(btrim(COALESCE(p_comment, '')), ''), decided_at = now()
     WHERE id = t.id;

    SELECT id INTO next_level
    FROM approval_level
    WHERE route_id = lvl.route_id AND level_no > lvl.level_no
    ORDER BY level_no
    LIMIT 1;

    IF next_level IS NULL THEN
        UPDATE payment SET status = 'to_pay' WHERE id = pay.id;
        PERFORM write_audit(p_user_id, 'APPROVE', 'payment', pay.id::text, '{}'::jsonb);
        RETURN 'to_pay';
    END IF;

    INSERT INTO approval_task (payment_id, level_id, status)
    VALUES (pay.id, next_level, 'pending');
    PERFORM write_audit(p_user_id, 'APPROVE_LEVEL', 'payment', pay.id::text, '{}'::jsonb);
    RETURN 'approval';
END;
$$;

-- create_and_send_registry (UC-3):
-- Казначей: registry draft → registry_line по каждому payment (только to_pay) → payment sent → registry sent.
CREATE OR REPLACE FUNCTION create_and_send_registry(
    p_user_id integer,
    p_payment_ids integer[]
) RETURNS integer
LANGUAGE plpgsql
AS $$
DECLARE
    v_id integer;
    v_number text;
    pid integer;
    rec payment%ROWTYPE;
BEGIN
    IF NOT user_has_role(p_user_id, 'treasurer') THEN
        RAISE EXCEPTION 'Реестр формирует казначей';
    END IF;
    IF p_payment_ids IS NULL OR array_length(p_payment_ids, 1) IS NULL THEN
        RAISE EXCEPTION 'Не выбран ни один платёж';
    END IF;

    v_number := next_number('registry', 'RG-');
    INSERT INTO registry (number, registry_date, status, created_by)
    VALUES (v_number, CURRENT_DATE, 'draft', p_user_id)
    RETURNING id INTO v_id;

    FOREACH pid IN ARRAY p_payment_ids LOOP
        SELECT * INTO rec FROM payment WHERE id = pid FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Платёж % не найден', pid;
        END IF;
        IF rec.status <> 'to_pay' THEN
            RAISE EXCEPTION 'Платёж % не в статусе «к оплате»', rec.number;
        END IF;
        INSERT INTO registry_line (registry_id, payment_id, amount)
        VALUES (v_id, rec.id, rec.amount);
        UPDATE payment SET status = 'sent' WHERE id = rec.id;
    END LOOP;

    UPDATE registry SET status = 'sent', sent_at = now() WHERE id = v_id;
    PERFORM write_audit(p_user_id, 'SEND_REGISTRY', 'registry', v_id::text,
        jsonb_build_object('number', v_number, 'payments', p_payment_ids));
    RETURN v_id;
END;
$$;

-- match_statement_line (UC-4):
-- payment_id NULL → unmatched. Иначе сверка sent/executed с statement_line.
-- diff=0 → matched и payment executed; diff≠0 и p_accept_diff + chief → accepted_diff; иначе mismatch.
CREATE OR REPLACE FUNCTION match_statement_line(
    p_user_id integer,
    p_line_id integer,
    p_payment_id integer,
    p_accept_diff boolean,
    p_comment text
) RETURNS text
LANGUAGE plpgsql
AS $$
DECLARE
    line statement_line%ROWTYPE;
    pay payment%ROWTYPE;
    diff numeric(14, 2);
    st text;
BEGIN
    IF NOT (user_has_role(p_user_id, 'accountant') OR user_has_role(p_user_id, 'chief')) THEN
        RAISE EXCEPTION 'Сверку выполняет бухгалтер по расчётам или главный бухгалтер';
    END IF;
    SELECT * INTO line FROM statement_line WHERE id = p_line_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Строка выписки не найдена';
    END IF;
    IF EXISTS (SELECT 1 FROM matching WHERE statement_line_id = p_line_id AND status IN ('matched', 'accepted_diff')) THEN
        RAISE EXCEPTION 'Строка выписки уже закрыта';
    END IF;

    IF p_payment_id IS NULL THEN
        INSERT INTO matching (statement_line_id, payment_id, status, difference, decided_by, decided_at)
        VALUES (p_line_id, NULL, 'unmatched', line.amount, p_user_id, now())
        ON CONFLICT (statement_line_id) DO UPDATE
            SET payment_id = NULL, status = 'unmatched', difference = EXCLUDED.difference,
                decided_by = p_user_id, decided_at = now(), comment = NULL;
        RETURN 'unmatched';
    END IF;

    SELECT * INTO pay FROM payment WHERE id = p_payment_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Платёж не найден';
    END IF;
    IF pay.status NOT IN ('sent', 'executed') THEN
        RAISE EXCEPTION 'Сверять можно платёж, отправленный в банк или уже исполненный';
    END IF;

    diff := line.amount - pay.amount;
    IF diff = 0 THEN
        st := 'matched';
        UPDATE payment SET status = 'executed' WHERE id = pay.id AND status = 'sent';
    ELSIF p_accept_diff THEN
        IF NOT user_has_role(p_user_id, 'chief') THEN
            RAISE EXCEPTION 'Расхождение суммы закрывает главный бухгалтер';
        END IF;
        IF p_comment IS NULL OR btrim(p_comment) = '' THEN
            RAISE EXCEPTION 'Сверка не закрывает строку при расхождении суммы без решения пользователя';
        END IF;
        st := 'accepted_diff';
    ELSE
        st := 'mismatch';
    END IF;

    INSERT INTO matching (statement_line_id, payment_id, status, difference, decided_by, comment, decided_at)
    VALUES (p_line_id, pay.id, st, diff, p_user_id,
            CASE WHEN st = 'accepted_diff' THEN btrim(p_comment) ELSE NULL END, now())
    ON CONFLICT (statement_line_id) DO UPDATE
        SET payment_id = EXCLUDED.payment_id,
            status = EXCLUDED.status,
            difference = EXCLUDED.difference,
            decided_by = EXCLUDED.decided_by,
            comment = EXCLUDED.comment,
            decided_at = now();

    PERFORM write_audit(p_user_id, 'MATCH', 'statement_line', p_line_id::text,
        jsonb_build_object('payment_id', pay.id, 'status', st, 'difference', diff));
    RETURN st;
END;
$$;

-- dds_report (UC-5): GROUP BY статья ДДС + ЦФО; only payment sent/executed в периоде due_date.
CREATE OR REPLACE FUNCTION dds_report(p_from date, p_to date)
RETURNS TABLE (
    cashflow_code text,
    cashflow_name text,
    cfo_code text,
    direction text,
    payments_count bigint,
    total_amount numeric
)
LANGUAGE sql
STABLE
AS $$
    SELECT i.code, i.name, c.code, p.direction, COUNT(*)::bigint, SUM(p.amount)
    FROM payment p
    JOIN cashflow_item i ON i.id = p.cashflow_item_id
    JOIN cfo c ON c.id = p.cfo_id
    WHERE p.status IN ('sent', 'executed')
      AND p.due_date BETWEEN p_from AND p_to
    GROUP BY i.code, i.name, c.code, p.direction
    ORDER BY i.code, c.code;
$$;

-- deactivate_counterparty (UC-6): is_active=false; платежи на контрагента не удаляются.
CREATE OR REPLACE FUNCTION deactivate_counterparty(p_user_id integer, p_id integer)
RETURNS void
LANGUAGE plpgsql
AS $$
BEGIN
    IF NOT user_has_role(p_user_id, 'admin') THEN
        RAISE EXCEPTION 'Справочники ведёт администратор';
    END IF;
    UPDATE counterparty SET is_active = false WHERE id = p_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Контрагент не найден';
    END IF;
    PERFORM write_audit(p_user_id, 'DEACTIVATE', 'counterparty', p_id::text, '{}'::jsonb);
END;
$$;
