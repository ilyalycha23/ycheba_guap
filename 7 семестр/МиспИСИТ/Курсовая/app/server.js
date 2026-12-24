"use strict";

/*
  ИСУП — сервер приложения (Node.js + Express).
  Запуск: launch_course.ps1 → node server.js, порт 4319.

  Роль слоя: принимает HTTP из браузера (app/public/app.js), проверяет сессию и роль,
  вызывает функции и SQL в PostgreSQL (схема isup, порт 55441).
  Бизнес-правила живут в sql/02_routines.sql — здесь только «тонкий» API.

  Карта маршрутов см. КАРТА_КОДА.txt в корне сдачи.
*/

const path = require("path");
const crypto = require("crypto");
const express = require("express");
const { Pool } = require("pg");

const PORT = Number(process.env.PORT || 4319);
// Пул соединений к учебной БД (отдельный кластер _pgdata, не служба на 5432).
const pool = new Pool({
  host: "127.0.0.1",
  port: 55441,
  user: "postgres",
  password: "",
  database: "isup",
});

// Сессии пользователей в памяти процесса Node (после isup.authenticate).
const sessions = new Map();
const app = express();
app.use(express.json({ limit: "1mb" }));
// Статика: index.html, app.js, styles.css — интерфейс без отдельного фреймворка.
app.use(express.static(path.join(__dirname, "public")));

// Достаёт значение cookie isup_session из заголовка запроса (идентификатор сессии в Map sessions).
function cookieToken(req) {
  const raw = req.headers.cookie || "";
  const part = raw.split(";").map((s) => s.trim()).find((s) => s.startsWith("isup_session="));
  return part ? decodeURIComponent(part.slice("isup_session=".length)) : null;
}

// Возвращает объект { id, login, fullName, roles } по токену или null, если не вошли.
function currentUser(req) {
  const token = cookieToken(req);
  return token ? sessions.get(token) || null : null;
}

// Для защищённых маршрутов: 401 JSON, если сессии нет.
function requireUser(req, res) {
  const user = currentUser(req);
  if (!user) {
    res.status(401).json({ ok: false, message: "Сессия недействительна. Войдите снова." });
    return null;
  }
  return user;
}

// Проверка: хотя бы одна роль из roles есть у user; иначе 403.
function requireRole(user, res, roles) {
  if (!user.roles.some((r) => roles.includes(r))) {
    res.status(403).json({ ok: false, message: "Недостаточно прав для этой операции." });
    return false;
  }
  return true;
}

// Переводит ошибку PostgreSQL (RAISE EXCEPTION, коды 23505…) в ответ 400/409/500 для браузера.
function sendDbError(res, err) {
  const message = (err && err.message) || "Ошибка базы данных";
  const bad = /неполн|не найден|нет действующего|не принадлежит|деактивирован|только черновик|нужно вложение/i.test(message);
  if (bad) {
    res.status(400).json({ ok: false, message });
    return;
  }
  if (err && (err.code === "P0001" || err.code === "23505" || err.code === "23514")) {
    res.status(409).json({ ok: false, message });
    return;
  }
  res.status(500).json({ ok: false, message });
}

// Обёртка pool.query → массив строк (все SQL к isup идут через неё).
async function q(text, params) {
  const result = await pool.query(text, params);
  return result.rows;
}

// ——— Авторизация ———
app.post("/api/login", async (req, res) => {
  try {
    const login = String(req.body.login || "").trim();
    const password = String(req.body.password || "");
    const rows = await q("SELECT * FROM isup.authenticate($1, $2)", [login, password]);
    if (!rows.length) {
      res.status(401).json({ ok: false, message: "Неверный логин или пароль." });
      return;
    }
    await q("SELECT isup.write_audit($1, 'LOGIN', 'app_user', $2, '{}'::jsonb)", [
      rows[0].id,
      String(rows[0].id),
    ]);
    const user = {
      id: rows[0].id,
      login: rows[0].login,
      fullName: rows[0].full_name,
      roles: rows[0].roles || [],
    };
    const token = crypto.randomBytes(24).toString("hex");
    sessions.set(token, user);
    res.setHeader("Set-Cookie", `isup_session=${token}; HttpOnly; Path=/; SameSite=Lax`);
    res.json({ ok: true, user });
  } catch (err) {
    sendDbError(res, err);
  }
});

// Завершение сессии: удаление из Map и сброс cookie.
app.post("/api/logout", (req, res) => {
  const token = cookieToken(req);
  if (token) sessions.delete(token);
  res.setHeader("Set-Cookie", "isup_session=; HttpOnly; Path=/; Max-Age=0");
  res.json({ ok: true });
});

// Кто сейчас в системе (app.js boot() проверяет сессию без полной загрузки данных).
app.get("/api/me", (req, res) => {
  const user = currentUser(req);
  if (!user) {
    res.status(401).json({ ok: false, message: "Нет сессии" });
    return;
  }
  res.json({ ok: true, user });
});

// Все данные для экранов одним запросом (справочники, платежи, задачи, выписка, аудит).
app.get("/api/bootstrap", async (req, res) => {
  const user = requireUser(req, res);
  if (!user) return;
  try {
    const [counterparties, contracts, items, cfos, payments, tasks, registries, statements, lines, matchings, audit] =
      await Promise.all([
        q("SELECT id, inn, name, bank_account, bik, is_active FROM isup.counterparty ORDER BY name"),
        q("SELECT id, counterparty_id, number, signed_on FROM isup.contract ORDER BY number"),
        q("SELECT id, code, name, direction, is_active FROM isup.cashflow_item ORDER BY code"),
        q("SELECT id, code, name, is_active FROM isup.cfo ORDER BY code"),
        q(`SELECT p.id, p.number, p.direction, p.basis, p.amount, p.status, p.due_date, p.currency,
                  c.name AS counterparty, c.inn, i.code AS cashflow_code, i.name AS cashflow_name,
                  f.code AS cfo_code, f.name AS cfo_name
           FROM isup.payment p
           JOIN isup.counterparty c ON c.id = p.counterparty_id
           JOIN isup.cashflow_item i ON i.id = p.cashflow_item_id
           JOIN isup.cfo f ON f.id = p.cfo_id
           ORDER BY p.id DESC`),
        q(`SELECT t.id, t.status, t.comment, p.id AS payment_id, p.number, p.amount, p.basis, p.status AS payment_status,
                  l.level_no, l.limit_amount, c.name AS counterparty, i.code AS cashflow_code, f.code AS cfo_code
           FROM isup.approval_task t
           JOIN isup.payment p ON p.id = t.payment_id
           JOIN isup.approval_level l ON l.id = t.level_id
           JOIN isup.counterparty c ON c.id = p.counterparty_id
           JOIN isup.cashflow_item i ON i.id = p.cashflow_item_id
           JOIN isup.cfo f ON f.id = p.cfo_id
           ORDER BY t.id DESC`),
        q(`SELECT r.id, r.number, r.registry_date, r.status, r.sent_at,
                  COUNT(l.payment_id)::int AS lines, COALESCE(SUM(l.amount), 0) AS total
           FROM isup.registry r
           LEFT JOIN isup.registry_line l ON l.registry_id = r.id
           GROUP BY r.id
           ORDER BY r.id DESC`),
        q("SELECT id, period_from, period_to, source, loaded_at FROM isup.bank_statement ORDER BY id DESC"),
        q(`SELECT sl.id, sl.statement_id, sl.operation_date, sl.amount, sl.purpose, sl.counterparty_inn,
                  m.status AS match_status, m.difference, m.payment_id, m.comment
           FROM isup.statement_line sl
           LEFT JOIN isup.matching m ON m.statement_line_id = sl.id
           ORDER BY sl.id`),
        q("SELECT id, statement_line_id, payment_id, status, difference, comment FROM isup.matching ORDER BY id"),
        user.roles.includes("admin")
          ? q(`SELECT a.id, a.occurred_at, a.event_code, a.entity_name, a.entity_id, a.details, u.login
               FROM isup.audit_log a
               LEFT JOIN isup.app_user u ON u.id = a.user_id
               ORDER BY a.id DESC
               LIMIT 80`)
          : Promise.resolve([]),
      ]);
    res.json({
      ok: true,
      user,
      counterparties,
      contracts,
      items,
      cfos,
      payments,
      tasks,
      registries,
      statements,
      lines,
      matchings,
      audit,
    });
  } catch (err) {
    sendDbError(res, err);
  }
});

// UC-1: регистрация платежа → isup.register_payment()
app.post("/api/payments", async (req, res) => {
  const user = requireUser(req, res);
  if (!user || !requireRole(user, res, ["accountant"])) return;
  try {
    const b = req.body || {};
    const rows = await q(
      `SELECT isup.register_payment($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12) AS id`,
      [
        user.id,
        b.direction || "out",
        b.counterpartyId || null,
        b.contractId || null,
        b.basis || "",
        b.amount || null,
        b.cashflowItemId || null,
        b.cfoId || null,
        b.dueDate || null,
        b.fileName || "",
        b.docType || "invoice",
        Boolean(b.submit),
      ]
    );
    const created = await q("SELECT number, status FROM isup.payment WHERE id = $1", [rows[0].id]);
    res.json({
      ok: true,
      id: rows[0].id,
      message: `Платёж ${created[0].number} сохранён, статус «${statusRu(created[0].status)}».`,
    });
  } catch (err) {
    sendDbError(res, err);
  }
});

// UC-2: согласование → isup.decide_payment()
app.post("/api/tasks/:id/decide", async (req, res) => {
  const user = requireUser(req, res);
  if (!user || !requireRole(user, res, ["approver"])) return;
  try {
    const rows = await q("SELECT isup.decide_payment($1,$2,$3,$4) AS result", [
      user.id,
      Number(req.params.id),
      Boolean(req.body.approve),
      req.body.comment || "",
    ]);
    const result = rows[0].result;
    const messages = {
      rejected: "Платёж отклонён.",
      escalated: "Сумма выше лимита уровня: задача передана на следующий уровень.",
      to_pay: "Платёж утверждён и переведён в статус «к оплате».",
      approval: "Уровень утверждён, ожидается следующее решение.",
    };
    res.json({ ok: true, result, message: messages[result] || result });
  } catch (err) {
    sendDbError(res, err);
  }
});

// UC-3: реестр к оплате → isup.create_and_send_registry()
app.post("/api/registry/send", async (req, res) => {
  const user = requireUser(req, res);
  if (!user || !requireRole(user, res, ["treasurer"])) return;
  try {
    const ids = Array.isArray(req.body.paymentIds) ? req.body.paymentIds.map(Number) : [];
    const rows = await q("SELECT isup.create_and_send_registry($1, $2::int[]) AS id", [user.id, ids]);
    const created = await q("SELECT number FROM isup.registry WHERE id = $1", [rows[0].id]);
    res.json({ ok: true, id: rows[0].id, message: `Реестр ${created[0].number} сформирован и отмечен как переданный в банк.` });
  } catch (err) {
    sendDbError(res, err);
  }
});

// UC-4: сверка строки выписки с платежом → isup.match_statement_line()
app.post("/api/match", async (req, res) => {
  const user = requireUser(req, res);
  if (!user || !requireRole(user, res, ["accountant", "chief"])) return;
  try {
    const rows = await q("SELECT isup.match_statement_line($1,$2,$3,$4,$5) AS result", [
      user.id,
      Number(req.body.lineId),
      req.body.paymentId ? Number(req.body.paymentId) : null,
      Boolean(req.body.acceptDiff),
      req.body.comment || "",
    ]);
    const result = rows[0].result;
    const messages = {
      matched: "Строка сопоставлена, платёж отмечен исполненным.",
      mismatch: "Суммы расходятся. Строка не закрыта.",
      accepted_diff: "Расхождение принято решением главного бухгалтера.",
      unmatched: "Строка отмечена как несопоставленная.",
    };
    res.json({ ok: result !== "mismatch", result, message: messages[result] || result });
  } catch (err) {
    sendDbError(res, err);
  }
});

// UC-5: отчёт по движению денежных средств → isup.dds_report()
app.get("/api/report/dds", async (req, res) => {
  const user = requireUser(req, res);
  if (!user || !requireRole(user, res, ["financier", "chief", "admin"])) return;
  try {
    const from = req.query.from || "2026-12-01";
    const to = req.query.to || "2026-12-31";
    const rows = await q("SELECT * FROM isup.dds_report($1::date, $2::date)", [from, to]);
    res.json({ ok: true, from, to, rows });
  } catch (err) {
    sendDbError(res, err);
  }
});

// UC-6: справочник контрагентов (ограничения CHECK на ИНН/счёт/БИК в 01_schema.sql)
app.post("/api/counterparties", async (req, res) => {
  const user = requireUser(req, res);
  if (!user || !requireRole(user, res, ["admin"])) return;
  try {
    const inn = String(req.body.inn || "").replace(/\D/g, "");
    const name = String(req.body.name || "").trim();
  const bankRaw = String(req.body.bankAccount || "").replace(/\s/g, "");
  const bikRaw = String(req.body.bik || "").replace(/\s/g, "");
  const bankAccount = bankRaw === "" ? null : bankRaw;
  const bik = bikRaw === "" ? null : bikRaw;
  if (bankAccount !== null && !/^[0-9]{20}$/.test(bankAccount)) {
    res.status(400).json({
      ok: false,
      message: "Расчётный счёт: ровно 20 цифр или оставьте поле пустым.",
    });
    return;
  }
  if (bik !== null && !/^[0-9]{9}$/.test(bik)) {
    res.status(400).json({ ok: false, message: "БИК: ровно 9 цифр или оставьте поле пустым." });
    return;
  }
  if (!/^[0-9]{10}([0-9]{2})?$/.test(inn)) {
    res.status(400).json({ ok: false, message: "ИНН: 10 цифр (юрлицо) или 12 (ИП)." });
    return;
  }
    const rows = await q(
      `INSERT INTO isup.counterparty (inn, name, bank_account, bik)
       VALUES ($1, $2, $3, $4)
       RETURNING id, inn, name`,
      [inn, name, bankAccount, bik]
    );
    await q("SELECT isup.write_audit($1, 'CREATE', 'counterparty', $2, $3::jsonb)", [
      user.id,
      String(rows[0].id),
      JSON.stringify({ inn, name }),
    ]);
    res.json({ ok: true, message: `Контрагент ${rows[0].name} записан.`, row: rows[0] });
  } catch (err) {
    if (err && err.code === "23505") {
      res.status(409).json({ ok: false, message: "Контрагент с таким ИНН уже есть." });
      return;
    }
    sendDbError(res, err);
  }
});

// UC-6: isup.deactivate_counterparty — мягкое отключение, не DELETE.
app.post("/api/counterparties/:id/deactivate", async (req, res) => {
  const user = requireUser(req, res);
  if (!user || !requireRole(user, res, ["admin"])) return;
  try {
    await q("SELECT isup.deactivate_counterparty($1, $2)", [user.id, Number(req.params.id)]);
    res.json({ ok: true, message: "Контрагент деактивирован. Удаление записи, на которую ссылаются платежи, не выполняется." });
  } catch (err) {
    sendDbError(res, err);
  }
});

// Сводка для дашборда: платежи по status, число pending approval_task, несверенных строк.
app.get("/api/summary", async (req, res) => {
  const user = requireUser(req, res);
  if (!user) return;
  try {
    const rows = await q(`
      SELECT status, COUNT(*)::int AS cnt, COALESCE(SUM(amount), 0) AS total
      FROM isup.payment
      GROUP BY status
      ORDER BY status`);
    const pending = await q(
      `SELECT COUNT(*)::int AS cnt FROM isup.approval_task WHERE status = 'pending'`
    );
    const unmatched = await q(
      `SELECT COUNT(*)::int AS cnt
       FROM isup.statement_line sl
       LEFT JOIN isup.matching m ON m.statement_line_id = sl.id
       WHERE m.id IS NULL OR m.status IN ('unmatched', 'mismatch')`
    );
    res.json({
      ok: true,
      byStatus: rows,
      pendingApprovals: pending[0].cnt,
      unmatchedLines: unmatched[0].cnt,
    });
  } catch (err) {
    sendDbError(res, err);
  }
});

// Проверка «жива ли БД» (диагностика, в UI не вызывается).
app.get("/api/health", async (_req, res) => {
  try {
    const rows = await q("SELECT current_database() AS db, now() AS ts");
    res.json({ ok: true, db: rows[0].db, ts: rows[0].ts });
  } catch (err) {
    res.status(503).json({ ok: false, message: "База недоступна" });
  }
});

// Код статуса payment → русская подпись в сообщениях API.
function statusRu(status) {
  return (
    {
      draft: "черновик",
      approval: "на согласовании",
      to_pay: "к оплате",
      sent: "отправлен",
      executed: "исполнен",
      rejected: "отклонён",
    }[status] || status
  );
}

// Слушаем только localhost (учебный стенд, не выставляем в сеть).
app.listen(PORT, "127.0.0.1", () => {
  console.log(`ИСУП: http://127.0.0.1:${PORT}`);
});
