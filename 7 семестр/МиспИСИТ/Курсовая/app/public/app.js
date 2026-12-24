/*
  ИСУП — клиент (браузер). Подключается к server.js через fetch → /api/...
  index.html только подключает этот файл.

  state — текущий пользователь и данные с /api/bootstrap.
  MENU — какие пункты меню у каждой роли (экраны UC).
  screenView() — переключение экранов; bindShell() — обработчики кнопок.

  Навигация по проекту: КАРТА_КОДА.txt в корне папки сдачи.
*/

// ROLE_NAME / STATUS — подписи кодов из БД для интерфейса.
const ROLE_NAME = {
  accountant: "Бухгалтер по расчётам",
  approver: "Согласующий руководитель",
  treasurer: "Казначей",
  chief: "Главный бухгалтер",
  financier: "Финансист",
  admin: "Администратор",
};

const STATUS = {
  draft: "черновик",
  approval: "на согласовании",
  to_pay: "к оплате",
  sent: "отправлен",
  executed: "исполнен",
  rejected: "отклонён",
};

// state — всё состояние UI: пользователь, bootstrap-данные, текущий экран, сообщения.
const state = {
  user: null,
  data: null,
  summary: null,
  screen: "dashboard",
  message: null,
  error: null,
  report: null,
  paymentId: null,
};

// DEMO_ACCOUNTS — быстрый вход на экране логина (пароли совпадают с 03_seed.sql).
const DEMO_ACCOUNTS = [
  { login: "i.lavreshin", password: "buh", label: "Бухгалтер", roleKey: "accountant" },
  { login: "a.approver", password: "approve", label: "Согласующий", roleKey: "approver" },
  { login: "t.treasurer", password: "treas", label: "Казначей", roleKey: "treasurer" },
  { login: "g.chief", password: "chief", label: "Главбух", roleKey: "chief" },
  { login: "f.finance", password: "fin", label: "Финансист", roleKey: "financier" },
  { login: "admin", password: "admin", label: "Админ", roleKey: "admin" },
];

const ROLE_AVATAR_SVG = {
  accountant: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M8 4h8v16H8z"/><path d="M10 8h4M10 12h4M10 16h2"/></svg>`,
  approver: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l7 4v5c0 4.2-2.9 7.4-7 9-4.1-1.6-7-4.8-7-9V7z"/><path d="M9 12l2 2 4-4"/></svg>`,
  treasurer: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="3" y="7" width="18" height="12" rx="2"/><path d="M3 11h18M12 7V5M9 5h6"/><circle cx="12" cy="14" r="2.5"/></svg>`,
  chief: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 7h14v12H5z"/><path d="M8 7V5h8v2M9 11h6M9 14h4"/><path d="M16 3l2 2-2 2" stroke-width="1.6"/></svg>`,
  financier: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M4 18V6M4 18h16"/><rect x="7" y="11" width="3" height="7"/><rect x="12" y="8" width="3" height="10"/><rect x="17" y="13" width="3" height="5"/></svg>`,
  admin: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="3"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.4 1.4M17 17l1.4 1.4M18.4 5.6L17 7M7 17l-1.4 1.4"/></svg>`,
};

// SVG-иконка роли для логина и переключателя пользователей.
function roleAvatarHtml(roleKey, extraClass) {
  const svg = ROLE_AVATAR_SVG[roleKey] || ROLE_AVATAR_SVG.admin;
  const cls = `role-avatar av-${roleKey}${extraClass ? ` ${extraClass}` : ""}`;
  return `<span class="${cls}" aria-hidden="true">${svg}</span>`;
}

const NAV_META = {
  dashboard: { icon: "◈", label: "Обзор" },
  payments: { icon: "☰", label: "Платежи" },
  register: { icon: "＋", label: "Регистрация" },
  tasks: { icon: "✓", label: "Согласование" },
  flow: { icon: "↺", label: "История решений" },
  registry: { icon: "⇄", label: "Реестр к оплате" },
  match: { icon: "⇆", label: "Сверка" },
  statement: { icon: "▥", label: "Выписка банка" },
  report: { icon: "▤", label: "Отчёт ДДС" },
  analytics: { icon: "◫", label: "Аналитика ДДС" },
  dicts: { icon: "◎", label: "Справочники" },
  audit: { icon: "⌗", label: "Журнал аудита" },
  users: { icon: "▣", label: "Пользователи" },
};

// Меню по ролям: id экрана → подпись в боковой панели
const MENU = {
  accountant: [
    ["dashboard", "Обзор"],
    ["payments", "Реестр платежей"],
    ["register", "Регистрация платежа"],
    ["match", "Сверка с выпиской"],
    ["statement", "Выписка банка"],
  ],
  approver: [
    ["dashboard", "Обзор"],
    ["tasks", "Очередь согласования"],
    ["payments", "Все платежи"],
    ["flow", "История решений"],
  ],
  treasurer: [
    ["dashboard", "Обзор"],
    ["registry", "Реестр к оплате"],
    ["payments", "Платежи контура"],
    ["statement", "Выписка банка"],
    ["analytics", "Сводка денежного потока"],
  ],
  chief: [
    ["dashboard", "Обзор"],
    ["match", "Контроль сверки"],
    ["report", "Отчёт ДДС"],
    ["payments", "Платежи контура"],
    ["statement", "Выписка банка"],
  ],
  financier: [
    ["dashboard", "Обзор"],
    ["report", "Отчёт ДДС"],
    ["analytics", "Аналитика ДДС"],
    ["payments", "Платежи контура"],
    ["statement", "Выписка банка"],
  ],
  admin: [
    ["dashboard", "Обзор"],
    ["dicts", "Справочники"],
    ["audit", "Журнал аудита"],
    ["payments", "Платежи контура"],
    ["users", "Пользователи и роли"],
  ],
};

// Все запросы к Node-серверу (JSON + cookie сессии).
async function api(url, options = {}) {
  let res;
  try {
    res = await fetch(url, {
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
  } catch {
    throw new Error(
      "Нет связи с сервером. Запустите «Запустить_курсовую.cmd» и откройте http://127.0.0.1:4319 (окно Node не закрывайте)."
    );
  }
  const body = await res.json().catch(() => ({ ok: false, message: "Некорректный ответ сервера" }));
  if (!res.ok || body.ok === false) {
    const err = new Error(body.message || "Ошибка запроса");
    err.payload = body;
    throw err;
  }
  return body;
}

// Формат суммы в рублях для таблиц.
function money(v) {
  return Number(v).toLocaleString("ru-RU", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

// Дата YYYY-MM-DD из поля PostgreSQL date/timestamptz.
function day(v) {
  return v ? String(v).slice(0, 10) : "";
}

// Строка «Бухгалтер, Казначей» по массиву user.roles.
function roleTitle(user) {
  return (user.roles || []).map((r) => ROLE_NAME[r] || r).join(", ");
}

// Одна «главная» роль для темы оформления shell (цвета role-accountant и т.д.).
function primaryRole(user) {
  const order = ["accountant", "approver", "treasurer", "chief", "financier", "admin"];
  for (const r of order) {
    if ((user.roles || []).includes(r)) return r;
  }
  return "accountant";
}

// Объединяет пункты MENU для всех ролей пользователя без дубликатов экранов.
function menuOf(user) {
  const items = [];
  for (const role of user.roles) {
    for (const item of MENU[role] || []) {
      if (!items.some((x) => x[0] === item[0])) items.push(item);
    }
  }
  return items;
}

// Подпись пункта бокового меню из NAV_META.
function navLabel(id, fallback) {
  const m = NAV_META[id];
  return m ? m.label : fallback;
}

// Символ-иконка для пункта меню.
function navIcon(id) {
  return (NAV_META[id] && NAV_META[id].icon) || "•";
}

// Сумма поля amount по массиву объектов.
function sumAmount(list) {
  return list.reduce((s, p) => s + Number(p.amount || 0), 0);
}

// HTML плитки KPI на дашборде.
function kpiTile(title, value, hint, tone) {
  return `<div class="kpi-tile tone-${tone || "mint"}">
    <div class="kpi-title">${title}</div>
    <div class="kpi-value">${value}</div>
    ${hint ? `<div class="kpi-hint">${hint}</div>` : ""}
  </div>`;
}

// Визуальная цепочка статусов (согласование → к оплате → …).
function pipeSteps(steps) {
  return `<div class="pipe">${steps
    .map(
      (s) => `<div class="pipe-step">
        <div class="pipe-dot">${s.count}</div>
        <div class="pipe-name">${s.label}</div>
      </div>`
    )
    .join("")}</div>`;
}

// Строки <tr> таблицы платежей; data-pay — выбор карточки; checkbox — реестр UC-3.
function paymentTableRows(payments, { selectable, interactive = true } = {}) {
  return payments
    .map((p) => {
      const sel = interactive && state.paymentId === p.id ? " sel" : "";
      const click = interactive ? ` data-pay="${p.id}"` : "";
      return `<tr class="${sel}"${click}>
        ${selectable ? `<td><input type="checkbox" name="pid" value="${p.id}" /></td>` : ""}
        <td><strong>${p.number}</strong></td>
        <td>${p.counterparty}</td>
        <td>${p.basis}</td>
        <td class="num">${money(p.amount)}</td>
        <td>${p.cashflow_code}</td>
        <td>${p.cfo_code}</td>
        <td><span class="badge status-${p.status}">${STATUS[p.status]}</span></td>
      </tr>`;
    })
    .join("");
}

// Нижняя панель: выбранный платёж и цепочка approval_task из state.data.
function paymentDetailBlock() {
  const selected = state.data.payments.find((p) => p.id === state.paymentId);
  if (!selected) {
    return `<p class="muted">Нажмите на строку, чтобы открыть карточку и цепочку согласования из PostgreSQL.</p>`;
  }
  const taskRows = state.data.tasks
    .filter((t) => t.payment_id === selected.id)
    .map(
      (t) =>
        `<li>Уровень ${t.level_no}, лимит ${money(t.limit_amount)} — <strong>${t.status}</strong>${t.comment ? ` · ${t.comment}` : ""}</li>`
    )
    .join("");
  return `<hr class="soft" /><div class="detail-panel">
    <h2>Карточка ${selected.number}</h2>
    <p class="muted">Срок ${day(selected.due_date)} · ${selected.direction === "in" ? "поступление" : "списание"} · ${selected.counterparty}</p>
    <ul class="timeline">${taskRows || "<li>Задач согласования нет</li>"}</ul>
  </div>`;
}

// Кнопки «сменить пользователя» в боковой панели (демо-роли без выхода с сайта).
function userSwitcherHtml() {
  const cur = state.user && state.user.login;
  return DEMO_ACCOUNTS.map((a) => {
    const active = cur === a.login ? " current" : "";
    return `<button type="button" class="switch-user${active}" data-switch-login="${a.login}" data-switch-pass="${a.password}" title="${a.label} · ${a.login}"${active ? " disabled" : ""}>
      ${roleAvatarHtml(a.roleKey, "switch-avatar")}
      <span class="switch-text">${a.label}</span>
    </button>`;
  }).join("");
}

// Перезагрузка данных из PostgreSQL через /api/bootstrap.
async function load() {
  state.data = await api("/api/bootstrap");
  state.user = state.data.user;
  try {
    state.summary = (await api("/api/summary"));
  } catch (_e) {
    state.summary = null;
  }
}

// Сообщение об успехе (зелёное) или ошибке (красное) над контентом.
function setMsg(ok, text) {
  state.message = ok ? text : null;
  state.error = ok ? null : text;
}

// Полная перерисовка #app: либо loginView, либо shell + screenView + bindShell/bindLogin.
function render() {
  const root = document.getElementById("app");
  if (!state.user) {
    root.innerHTML = loginView();
    bindLogin();
    return;
  }
  const role = primaryRole(state.user);
  root.innerHTML = `
    <div class="shell role-${role}">
      <header class="top">
        <div class="brand">ИСУП<span>учёт платежей</span></div>
        <div class="userbox">
          <span class="role-pill">${roleTitle(state.user)}</span>
          <div>${state.user.fullName}<br><small>${state.user.login}</small></div>
          <button class="ghost" id="logout">Выйти</button>
        </div>
      </header>
      <div class="layout">
        <nav class="side-nav" aria-label="Навигация">
          <div class="nav-menu">${menuOf(state.user)
            .map(([id, title]) => {
              const label = navLabel(id, title);
              const active = state.screen === id ? " active" : "";
              return `<button type="button" data-screen="${id}" class="nav-item${active}" title="${title}">
                <span class="nav-ico" aria-hidden="true">${navIcon(id)}</span>
                <span class="nav-label">${label}</span>
              </button>`;
            })
            .join("")}</div>
          <div class="nav-switch">
            <p class="nav-switch-title">Сменить пользователя</p>
            <div class="switch-list">${userSwitcherHtml()}</div>
          </div>
        </nav>
        <main>
          ${state.message ? `<div class="msg ok">${state.message}</div>` : ""}
          ${state.error ? `<div class="msg err">${state.error}</div>` : ""}
          ${screenView()}
        </main>
      </div>
    </div>`;
  bindShell();
}

// HTML страницы входа (форма → POST /api/login).
function loginView() {
  const quick = DEMO_ACCOUNTS.map(
    (a) =>
      `<button type="button" class="quick-user" data-login="${a.login}" data-pass="${a.password}">
        ${roleAvatarHtml(a.roleKey, "quick-avatar")}
        <span class="quick-user-text">${a.label}<small>${a.login}</small></span>
      </button>`
  ).join("");
  return `
    <div class="login-page">
      <div class="login-bg" aria-hidden="true">
        <span class="login-orb o1"></span>
        <span class="login-orb o2"></span>
        <span class="login-grid"></span>
      </div>
      <div class="login-shell">
        <aside class="login-brand">
          <div class="login-brand-inner">
            <p class="kicker">Вариант 9 · кафедра 42 · ГУАП</p>
            <div class="login-logo">ИС<span>УП</span></div>
            <h1 class="hero-title">Информационная система учёта платежей</h1>
            <p class="hero-text">Единый контур: документ → согласование → реестр → банк → сверка → отчёт ДДС. Вся бизнес-логика в PostgreSQL — один статус на всех рабочих местах.</p>
            <div class="login-chips">
              <span>UC-1…UC-6</span><span>20 таблиц</span><span>Журнал аудита</span><span>Репликация</span>
            </div>
            <div class="login-pipeline" aria-hidden="true">
              <div class="lp-step"><span>1</span>Регистрация</div>
              <div class="lp-step"><span>2</span>Согласование</div>
              <div class="lp-step"><span>3</span>Реестр</div>
              <div class="lp-step"><span>4</span>Сверка</div>
            </div>
          </div>
        </aside>
        <div class="login-main">
          <form class="login-card" id="login-form">
            <div class="login-card-head">
              <h2>Добро пожаловать</h2>
              <p>Вход для пользователей информационной системы</p>
            </div>
            ${state.error ? `<div class="msg err">${state.error}</div>` : ""}
            <label class="field">
              <span>Логин</span>
              <input name="login" id="login-field" value="i.lavreshin" autocomplete="username" placeholder="i.lavreshin" />
            </label>
            <label class="field">
              <span>Пароль</span>
              <input name="password" id="pass-field" type="password" value="buh" autocomplete="current-password" placeholder="••••••" />
            </label>
            <p class="quick-title">Быстрый вход по роли</p>
            <div class="quick-grid">${quick}</div>
            <button class="login-submit primary" type="submit">
              <span>Войти в систему</span>
              <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"><path d="M5 12h14M13 6l6 6-6 6"/></svg>
            </button>
          </form>
          <p class="login-footer">ГУАП · кафедра 42 · PostgreSQL 18</p>
        </div>
      </div>
    </div>`;
}

// Кнопки-чипы «перейти на экран» на дашборде (data-goto).
function quickActions(buttons) {
  const html = buttons
    .map(([id, text]) => `<button type="button" class="ghost chip" data-goto="${id}">${text}</button>`)
    .join("");
  return `<div class="quick-actions">${html}</div>`;
}

// Главный экран «Обзор»: KPI и подсказки зависят от primaryRole.
function dashboardView() {
  const pays = state.data.payments;
  const pendingTasks = state.data.tasks.filter((t) => t.status === "pending");
  const toPay = pays.filter((p) => p.status === "to_pay");
  const sentExec = pays.filter((p) => p.status === "sent" || p.status === "executed");
  const unmatched = state.data.lines.filter((l) => !l.match_status || l.match_status === "unmatched");
  const mismatches = state.data.lines.filter((l) => l.match_status === "mismatch");
  const role = primaryRole(state.user);
  const pipe = pipeSteps([
    { label: "согласование", count: pays.filter((p) => p.status === "approval").length },
    { label: "к оплате", count: toPay.length },
    { label: "отправлены", count: pays.filter((p) => p.status === "sent").length },
    { label: "исполнены", count: pays.filter((p) => p.status === "executed").length },
  ]);

  let body = "";
  let actions = [];
  if (role === "accountant") {
    actions = [
      ["register", "Новый платёж"],
      ["match", "Сверка"],
      ["payments", "Все платежи"],
    ];
    body = `<p class="lead">Операционный контур: регистрация документов, контроль статусов и сверка с банком.</p>
      ${quickActions(actions)}
      <div class="kpi-row">
        ${kpiTile("Всего платежей", pays.length, "в базе isup", "mint")}
        ${kpiTile("На согласовании", pendingTasks.length, "задач в очереди", "amber")}
        ${kpiTile("К оплате", money(sumAmount(toPay)), `${toPay.length} док.`, "blue")}
        ${kpiTile("Несверено", unmatched.length, "строк выписки", "rose")}
      </div>
      <div class="card card-accent"><h2>Жизненный цикл документов</h2>${pipe}</div>`;
  } else if (role === "approver") {
    actions = [
      ["tasks", "Очередь"],
      ["flow", "История"],
      ["payments", "Платежи"],
    ];
    const top = pendingTasks.slice(0, 4);
    const list = top
      .map((t) => `<li><strong>${t.number}</strong> · ${money(t.amount)} · ${t.basis}</li>`)
      .join("");
    body = `<p class="lead">Решения по лимитам маршрута; эскалация при превышении порога уровня.</p>
      ${quickActions(actions)}
      <div class="kpi-row">
        ${kpiTile("Ждут решения", pendingTasks.length, "UC-2", "amber")}
        ${kpiTile("Сумма очереди", money(sumAmount(pendingTasks.map((t) => ({ amount: t.amount })))), "руб.", "mint")}
        ${kpiTile("Всего задач", state.data.tasks.length, "в журнале", "blue")}
      </div>
      <div class="card card-accent"><h2>Срочно в очереди</h2><ul class="dash-list">${list || "<li>Очередь пуста — можно проверить историю</li>"}</ul></div>`;
  } else if (role === "treasurer") {
    actions = [
      ["registry", "Сформировать реестр"],
      ["payments", "Платежи"],
      ["analytics", "Сводка"],
    ];
    const regsSent = state.data.registries.filter((r) => r.status === "sent");
    body = `<p class="lead">Формирование реестра на оплату и фиксация передачи в банк (UC-3).</p>
      ${quickActions(actions)}
      <div class="kpi-row">
        ${kpiTile("К оплате", money(sumAmount(toPay)), `${toPay.length} платеж(ей)`, "blue")}
        ${kpiTile("Реестров", state.data.registries.length, `отправлено: ${regsSent.length}`, "mint")}
        ${kpiTile("Отправлено", pays.filter((p) => p.status === "sent").length, "документов", "amber")}
      </div>
      <div class="card card-accent"><h2>Поток оплат</h2>${pipe}</div>`;
  } else if (role === "financier") {
    actions = [
      ["report", "Отчёт ДДС"],
      ["analytics", "Аналитика"],
      ["payments", "Платежи"],
    ];
    const out = sumAmount(sentExec.filter((p) => p.direction === "out"));
    const inn = sumAmount(sentExec.filter((p) => p.direction === "in"));
    body = `<p class="lead">Управленческий контур ДДС по отправленным и исполненным платежам (UC-5).</p>
      ${quickActions(actions)}
      <div class="kpi-row">
        ${kpiTile("Списания", money(out), "sent + executed", "rose")}
        ${kpiTile("Поступления", money(inn), "sent + executed", "mint")}
        ${kpiTile("Статей ДДС", state.data.items.length, "в справочнике", "blue")}
      </div>`;
  } else if (role === "chief") {
    actions = [
      ["match", "Сверка"],
      ["report", "Отчёт"],
      ["statement", "Выписка"],
    ];
    body = `<p class="lead">Контроль расхождений сверки и аналитика для главного бухгалтера.</p>
      ${quickActions(actions)}
      <div class="kpi-row">
        ${kpiTile("Несверено", unmatched.length, "строк", "amber")}
        ${kpiTile("Расхождения", mismatches.length, "требуют решения", "rose")}
        ${kpiTile("Платежей", pays.length, "в контуре", "blue")}
      </div>`;
  } else {
    actions = [
      ["dicts", "Справочники"],
      ["audit", "Аудит"],
      ["users", "Пользователи"],
    ];
    const activeCp = state.data.counterparties.filter((c) => c.is_active).length;
    body = `<p class="lead">Сопровождение справочников, ролей и журнала событий (UC-6).</p>
      ${quickActions(actions)}
      <div class="kpi-row">
        ${kpiTile("Контрагентов", activeCp, "активных", "mint")}
        ${kpiTile("Записей аудита", state.data.audit.length, "последние 80", "blue")}
        ${kpiTile("Пользователей", DEMO_ACCOUNTS.length, "в системе", "amber")}
      </div>`;
  }

  return `<section class="page-hero card card-hero">
      <h1>Обзор · ${ROLE_NAME[role] || role}</h1>
      ${body}
    </section>`;
}

// Таблица всех payment из bootstrap + карточка по клику.
function paymentsBrowseView() {
  const pays = state.data.payments;
  const by = {};
  for (const p of pays) by[p.status] = (by[p.status] || 0) + 1;
  const readOnly = !state.user.roles.includes("accountant");
  const rows = paymentTableRows(pays);
  return `<div class="card card-accent">
    <h1>${readOnly ? "Платежи контура" : "Реестр платежей"}</h1>
    <p class="muted">${readOnly ? "Режим просмотра: статусы едины для всех рабочих мест PostgreSQL." : "Регистрация — отдельный пункт меню. Нажмите строку для карточки."}</p>
    <div class="tag-row">${Object.keys(STATUS)
      .map((k) => `<span class="tag">${STATUS[k]}: <strong>${by[k] || 0}</strong></span>`)
      .join("")}</div>
    <table><thead><tr><th>Номер</th><th>Контрагент</th><th>Основание</th><th>Сумма</th><th>ДДС</th><th>ЦФО</th><th>Статус</th></tr></thead>
    <tbody>${rows}</tbody></table>
    ${paymentDetailBlock()}
  </div>`;
}

// Просмотр bank_statement / statement_line (только чтение, сверка — экран match).
function statementView() {
  const stm = state.data.statements[0];
  const meta = stm
    ? `Период ${day(stm.period_from)} — ${day(stm.period_to)} · ${stm.source}`
    : "Выписка не загружена";
  const rows = state.data.lines
    .map((l) => {
      const st = l.match_status || "не сверена";
      const cls = l.match_status ? `match-${l.match_status}` : "match-none";
      return `<tr><td>${l.id}</td><td>${day(l.operation_date)}</td><td class="num">${money(l.amount)}</td>
        <td>${l.purpose}</td><td>${l.counterparty_inn || "—"}</td>
        <td><span class="badge ${cls}">${st}</span></td></tr>`;
    })
    .join("");
  return `<div class="card card-accent"><h1>Выписка банка</h1>
    <p class="muted">${meta}. Строки используются в UC-4.</p>
    <table><thead><tr><th>#</th><th>Дата</th><th>Сумма</th><th>Назначение</th><th>ИНН</th><th>Сверка</th></tr></thead>
    <tbody>${rows}</tbody></table></div>`;
}

// Все approval_task — история UC-2 для согласующего.
function flowView() {
  const rows = [...state.data.tasks]
    .sort((a, b) => b.id - a.id)
    .map(
      (t) => `<tr>
        <td>${t.number}</td><td>${money(t.amount)}</td><td>ур. ${t.level_no}</td>
        <td><span class="badge task-${t.status}">${t.status}</span></td>
        <td>${t.comment || "—"}</td>
      </tr>`
    )
    .join("");
  return `<div class="card card-accent"><h1>История согласования</h1>
    <p class="muted">Все задачи маршрута из таблицы approval_task.</p>
    <table><thead><tr><th>Платёж</th><th>Сумма</th><th>Уровень</th><th>Статус</th><th>Комментарий</th></tr></thead>
    <tbody>${rows}</tbody></table></div>`;
}

// Простая аналитика на клиенте (без отдельного API): суммы по ЦФО и ДДС.
function analyticsView() {
  const pays = state.data.payments.filter((p) => p.status === "sent" || p.status === "executed");
  const byCfo = {};
  for (const p of pays) {
    const k = p.cfo_code || "?";
    byCfo[k] = (byCfo[k] || 0) + Number(p.amount);
  }
  const max = Math.max(...Object.values(byCfo), 1);
  const bars = Object.entries(byCfo)
    .sort((a, b) => b[1] - a[1])
    .map(([code, val]) => {
      const w = Math.round((val / max) * 100);
      return `<div class="bar-row"><span class="bar-label">${code}</span>
        <div class="bar-track"><div class="bar-fill" style="width:${w}%"></div></div>
        <span class="bar-val">${money(val)}</span></div>`;
    })
    .join("");
  const byItem = {};
  for (const p of pays) {
    const k = p.cashflow_code;
    byItem[k] = (byItem[k] || 0) + 1;
  }
  const tags = Object.entries(byItem)
    .map(([k, n]) => `<span class="tag">${k}: ${n} пл.</span>`)
    .join("");
  return `<div class="card card-accent"><h1>Аналитика денежного потока</h1>
    <p class="muted">Агрегация по данным PostgreSQL (отправленные и исполненные).</p>
    <div class="tag-row">${tags}</div>
    <h2>Оборот по ЦФО</h2>
    <div class="bar-chart">${bars || "<p class='muted'>Нет данных</p>"}</div>
  </div>`;
}

// Справка по демо-логинам (соответствие user_role в БД).
function usersView() {
  const rows = DEMO_ACCOUNTS.map(
    (a) => `<tr><td>${a.login}</td><td>${a.label}</td><td class="num">${a.password}</td></tr>`
  ).join("");
  return `<div class="card card-accent"><h1>Пользователи и роли</h1>
    <p class="muted">Назначение ролей — в таблицах app_user и user_role. Пароли в базе хранятся как bcrypt-хеш (pgcrypto); значения для входа совпадают с экраном авторизации.</p>
    <table><thead><tr><th>Логин</th><th>Роль</th><th>Пароль</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

// Маршрутизатор экранов (state.screen задаётся кликом по меню).
function screenView() {
  switch (state.screen) {
    case "dashboard": return dashboardView();
    case "payments": return paymentsBrowseView();
    case "register": return registerView();
    case "tasks": return tasksView();
    case "registry": return registryView();
    case "match": return matchView();
    case "statement": return statementView();
    case "flow": return flowView();
    case "analytics": return analyticsView();
    case "report": return reportView();
    case "dicts": return dictsView();
    case "audit": return auditView();
    case "users": return usersView();
    default: return dashboardView();
  }
}

// UC-1: форма создания платежа → POST /api/payments
function registerView() {
  const cps = state.data.counterparties.filter((c) => c.is_active)
    .map((c) => `<option value="${c.id}">${c.name} · ${c.inn}</option>`).join("");
  const items = state.data.items.filter((c) => c.is_active)
    .map((c) => `<option value="${c.id}">${c.code} — ${c.name}</option>`).join("");
  const cfos = state.data.cfos.filter((c) => c.is_active)
    .map((c) => `<option value="${c.id}">${c.code} — ${c.name}</option>`).join("");
  return `<form class="card" id="pay-form">
    <h1>Регистрация платежа</h1>
    <p class="muted">UC-1. Повтор основания и суммы блокируется базой. Без статьи ДДС документ в согласование не переводится.</p>
    <div class="grid">
      <label>Направление
        <select name="direction"><option value="out">Исходящий</option><option value="in">Входящий</option></select>
      </label>
      <label>Контрагент<select name="counterpartyId">${cps}</select></label>
      <label>Основание<input name="basis" placeholder="Счёт-118" /></label>
      <label>Сумма<input name="amount" type="number" min="0.01" step="0.01" /></label>
      <label>Статья ДДС<select name="cashflowItemId"><option value="">Не выбрана</option>${items}</select></label>
      <label>ЦФО<select name="cfoId">${cfos}</select></label>
      <label>Срок<input name="dueDate" type="date" value="2026-12-25" /></label>
      <label>Вложение<input name="fileName" placeholder="schet-118.pdf" /></label>
    </div>
    <div class="actions">
      <button class="primary" name="submit" value="1" type="submit">Передать на согласование</button>
      <button class="ghost" name="submit" value="0" type="submit">Сохранить черновик</button>
    </div>
  </form>`;
}

// UC-2: очередь согласования → POST /api/tasks/:id/decide
function tasksView() {
  const pending = state.data.tasks.filter((t) => t.status === "pending");
  const done = state.data.tasks.filter((t) => t.status !== "pending").slice(0, 8);
  const rows = pending.map((t) => `<tr>
      <td>${t.number}</td><td>${t.counterparty}</td><td>${t.basis}</td>
      <td>${money(t.amount)}</td><td>${t.level_no}</td><td>${money(t.limit_amount)}</td>
      <td>
        <button class="primary" data-approve="${t.id}">Утвердить</button>
        <button class="danger" data-reject="${t.id}">Отклонить</button>
      </td>
    </tr>`).join("") || `<tr><td colspan="7">Очередь пуста</td></tr>`;
  const hist = done
    .map(
      (t) =>
        `<tr><td>${t.number}</td><td>${money(t.amount)}</td><td>${t.status}</td><td>${t.comment || "—"}</td></tr>`
    )
    .join("");
  return `<div class="kpi-row compact">
    ${kpiTile("В очереди", pending.length, "pending", "amber")}
    ${kpiTile("Сумма", money(sumAmount(pending.map((t) => ({ amount: t.amount })))), "к решению", "mint")}
  </div>
  <div class="card card-accent"><h1>Очередь согласования</h1>
    <p class="muted">UC-2. Отклонение без комментария не сохраняется. Сумма выше лимита уровня уходит на следующий уровень.</p>
    <table><thead><tr><th>Платёж</th><th>Контрагент</th><th>Основание</th><th>Сумма</th><th>Уровень</th><th>Лимит</th><th></th></tr></thead>
    <tbody>${rows}</tbody></table></div>
  <div class="card"><h2>Недавние решения</h2>
    <table><thead><tr><th>Платёж</th><th>Сумма</th><th>Статус</th><th>Комментарий</th></tr></thead>
    <tbody>${hist || "<tr><td colspan='4'>Пока нет завершённых задач</td></tr>"}</tbody></table></div>`;
}

// UC-3: реестр к оплате → POST /api/registry/send
function registryView() {
  const ready = state.data.payments.filter((p) => p.status === "to_pay");
  const rows = ready.length
    ? paymentTableRows(ready, { selectable: true, interactive: false })
    : `<tr><td colspan="8">Нет платежей «к оплате»</td></tr>`;
  const regs = state.data.registries.map((r) => `<tr>
      <td>${r.number}</td><td>${day(r.registry_date)}</td><td>${r.status === "sent" ? "отправлен" : "черновик"}</td><td>${r.lines}</td><td>${money(r.total)}</td>
    </tr>`).join("");
  return `<div class="kpi-row compact">
    ${kpiTile("К оплате", ready.length, money(sumAmount(ready)), "blue")}
    ${kpiTile("Реестров", state.data.registries.length, "всего", "mint")}
  </div>
  <div class="card card-accent"><h1>Реестр к оплате</h1>
    <p class="muted">UC-3. В реестр попадают только платежи после завершённого согласования. Передача в банк фиксируется статусом «отправлен» (внешний банковский API в границы работы не входит).</p>
    <form id="reg-form">
      <table><thead><tr><th></th><th>Номер</th><th>Контрагент</th><th>Основание</th><th>Сумма</th><th>ДДС</th><th>ЦФО</th><th>Статус</th></tr></thead><tbody>${rows}</tbody></table>
      <div class="actions"><button class="primary" type="submit">Сформировать и отправить реестр</button></div>
    </form></div>
    <div class="card"><h2>Ранее отправленные реестры</h2>
    <table><thead><tr><th>Номер</th><th>Дата</th><th>Статус</th><th>Строк</th><th>Сумма</th></tr></thead><tbody>${regs}</tbody></table></div>`;
}

// UC-4: сверка выписки → POST /api/match (matchLine)
function matchView() {
  const pays = state.data.payments.filter((p) => p.status === "sent" || p.status === "executed");
  const options = pays.map((p) => `<option value="${p.id}">${p.number} · ${money(p.amount)} · ${p.basis}</option>`).join("");
  const rows = state.data.lines.map((l) => `<tr>
      <td>${l.id}</td><td>${day(l.operation_date)}</td><td>${money(l.amount)}</td><td>${l.purpose}</td>
      <td>${l.match_status || "не сверена"}</td>
      <td class="row-actions">
        <select data-line-pay="${l.id}"><option value="">Платёж</option>${options}</select>
        <button class="primary" data-match="${l.id}">Сопоставить</button>
        ${state.user.roles.includes("chief") ? `<button class="ghost" data-accept="${l.id}">Принять расхождение</button>` : ""}
      </td>
    </tr>`).join("");
  const open = state.data.lines.filter((l) => !l.match_status || l.match_status === "mismatch").length;
  return `<div class="kpi-row compact">${kpiTile("Строк выписки", state.data.lines.length, "", "blue")}${kpiTile("Открыто", open, "сверка / расхождения", "amber")}</div>
  <div class="card card-accent"><h1>Сверка с выпиской</h1>
    <p class="muted">UC-4. При расхождении суммы строка не закрывается без решения главного бухгалтера и комментария.</p>
    <table><thead><tr><th>Строка</th><th>Дата</th><th>Сумма</th><th>Назначение</th><th>Сверка</th><th></th></tr></thead>
    <tbody>${rows}</tbody></table></div>`;
}

// UC-5: отчёт ДДС → GET /api/report/dds
function reportView() {
  const rep = state.report || [];
  let totalIn = 0;
  let totalOut = 0;
  for (const r of rep) {
    if (r.direction === "in") totalIn += Number(r.total_amount);
    else totalOut += Number(r.total_amount);
  }
  const rows = rep.map((r) => `<tr>
      <td>${r.cashflow_code}</td><td>${r.cashflow_name}</td><td>${r.cfo_code}</td>
      <td>${r.direction === "in" ? "поступление" : "списание"}</td>
      <td>${r.payments_count}</td><td>${money(r.total_amount)}</td>
    </tr>`).join("") || `<tr><td colspan="6">Нажмите «Построить», чтобы получить выборку из базы.</td></tr>`;
  const foot = rep.length
    ? `<tfoot><tr><td colspan="5"><strong>Итого поступления / списания</strong></td>
       <td class="num"><span class="ok-text">+${money(totalIn)}</span> · <span class="out-text">−${money(totalOut)}</span></td></tr></tfoot>`
    : "";
  return `<form class="card card-accent" id="report-form"><h1>Отчёт ДДС</h1>
    <p class="muted">UC-5. В отчёт входят платежи в статусах «отправлен» и «исполнен».</p>
    <div class="grid">
      <label>С<input name="from" type="date" value="2026-12-01" /></label>
      <label>По<input name="to" type="date" value="2026-12-31" /></label>
    </div>
    <div class="actions"><button class="primary" type="submit">Построить</button></div>
    <table><thead><tr><th>Код</th><th>Статья</th><th>ЦФО</th><th>Направление</th><th>Платежей</th><th>Сумма</th></tr></thead>
    <tbody>${rows}</tbody>${foot}</table></form>`;
}

// UC-6: справочник контрагентов → POST /api/counterparties
function dictsView() {
  const rows = state.data.counterparties.map((c) => `<tr>
      <td>${c.inn}</td><td>${c.name}</td><td>${c.is_active ? "действует" : "отключён"}</td>
      <td>${c.is_active ? `<button class="ghost" data-off="${c.id}">Деактивировать</button>` : ""}</td>
    </tr>`).join("");
  return `<form class="card" id="cp-form"><h1>Справочник контрагентов</h1>
    <p class="muted">UC-6. ИНН — 10 или 12 цифр. Счёт — ровно 20 цифр, БИК — 9 цифр; банковские поля можно не заполнять (пусто = в БД NULL).</p>
    <div class="grid">
      <label>ИНН<input name="inn" placeholder="7816123456" inputmode="numeric" /></label>
      <label>Наименование<input name="name" /></label>
      <label>Расчётный счёт<input name="bankAccount" placeholder="40702810100000000003" maxlength="20" inputmode="numeric" /></label>
      <label>БИК<input name="bik" placeholder="044030001" maxlength="9" inputmode="numeric" /></label>
    </div>
    <div class="actions"><button class="primary" type="submit">Сохранить</button></div></form>
    <div class="card"><table><thead><tr><th>ИНН</th><th>Наименование</th><th>Состояние</th><th></th></tr></thead>
    <tbody>${rows}</tbody></table></div>`;
}

// UC-6: просмотр audit_log (данные приходят из bootstrap, без отдельного API)
function auditView() {
  const rows = state.data.audit.map((a) => `<tr>
      <td>${String(a.occurred_at).replace("T", " ").slice(0, 19)}</td><td>${a.login || "система"}</td><td>${a.event_code}</td>
      <td>${a.entity_name}</td><td>${a.entity_id || ""}</td>
    </tr>`).join("");
  return `<div class="card"><h1>Журнал аудита</h1>
    <table><thead><tr><th>Время</th><th>Пользователь</th><th>Событие</th><th>Сущность</th><th>ID</th></tr></thead>
    <tbody>${rows}</tbody></table></div>`;
}

// Подсветка кнопки быстрого входа, совпадающей с полем логина.
function syncQuickPick() {
  const login = document.getElementById("login-field");
  if (!login) return;
  const v = login.value.trim();
  document.querySelectorAll(".quick-user").forEach((btn) => {
    btn.classList.toggle("picked", btn.dataset.login === v);
  });
}

// Обработчики формы входа и кнопок быстрого входа.
function bindLogin() {
  document.querySelectorAll(".quick-user").forEach((btn) => {
    btn.onclick = () => {
      document.getElementById("login-field").value = btn.dataset.login;
      document.getElementById("pass-field").value = btn.dataset.pass;
      syncQuickPick();
    };
  });
  const loginField = document.getElementById("login-field");
  if (loginField) {
    loginField.addEventListener("input", syncQuickPick);
    syncQuickPick();
  }
  document.getElementById("login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await api("/api/login", { method: "POST", body: JSON.stringify({ login: fd.get("login"), password: fd.get("password") }) });
      state.error = null;
      await load();
      state.screen = menuOf(state.user)[0][0];
      render();
    } catch (err) {
      state.error = err.message;
      render();
    }
  });
}

// После render(): навигация, формы UC, logout, decide/match/deactivate — все onclick/onsubmit.
function bindShell() {
  document.getElementById("logout").onclick = async () => {
    await api("/api/logout", { method: "POST", body: "{}" });
    state.user = null;
    state.data = null;
    state.message = null;
    render();
  };
  document.querySelectorAll("nav .nav-menu button[data-screen]").forEach((btn) => {
    btn.onclick = () => {
      state.screen = btn.dataset.screen;
      state.message = null;
      state.error = null;
      render();
    };
  });
  document.querySelectorAll("[data-goto]").forEach((btn) => {
    btn.onclick = () => {
      state.screen = btn.dataset.goto;
      state.message = null;
      state.error = null;
      render();
    };
  });
  document.querySelectorAll(".switch-user:not([disabled])").forEach((btn) => {
    btn.onclick = () => switchAccount(btn.dataset.switchLogin, btn.dataset.switchPass);
  });
  const pay = document.getElementById("pay-form");
  if (pay) {
    pay.onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(pay);
      const submitter = e.submitter;
      try {
        const body = await api("/api/payments", {
          method: "POST",
          body: JSON.stringify({
            direction: fd.get("direction"),
            counterpartyId: Number(fd.get("counterpartyId")),
            basis: fd.get("basis"),
            amount: fd.get("amount") ? Number(fd.get("amount")) : null,
            cashflowItemId: fd.get("cashflowItemId") ? Number(fd.get("cashflowItemId")) : null,
            cfoId: Number(fd.get("cfoId")),
            dueDate: fd.get("dueDate"),
            fileName: fd.get("fileName"),
            docType: "invoice",
            submit: submitter && submitter.value === "1",
          }),
        });
        await load();
        setMsg(true, body.message);
        state.screen = "payments";
        render();
      } catch (err) {
        setMsg(false, err.message);
        render();
      }
    };
  }
  document.querySelectorAll("[data-approve]").forEach((btn) => {
    btn.onclick = () => decide(btn.dataset.approve, true);
  });
  document.querySelectorAll("[data-reject]").forEach((btn) => {
    btn.onclick = () => decide(btn.dataset.reject, false);
  });
  const reg = document.getElementById("reg-form");
  if (reg) {
    reg.onsubmit = async (e) => {
      e.preventDefault();
      const ids = [...reg.querySelectorAll("input[name=pid]:checked")].map((x) => Number(x.value));
      try {
        const body = await api("/api/registry/send", { method: "POST", body: JSON.stringify({ paymentIds: ids }) });
        await load();
        setMsg(true, body.message);
        render();
      } catch (err) {
        setMsg(false, err.message);
        render();
      }
    };
  }
  document.querySelectorAll("[data-match]").forEach((btn) => {
    btn.onclick = () => matchLine(btn.dataset.match, false);
  });
  document.querySelectorAll("[data-accept]").forEach((btn) => {
    btn.onclick = () => matchLine(btn.dataset.accept, true);
  });
  const report = document.getElementById("report-form");
  if (report) {
    report.onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(report);
      try {
        const body = await api(`/api/report/dds?from=${fd.get("from")}&to=${fd.get("to")}`);
        state.report = body.rows;
        setMsg(true, `Отчёт построен: ${body.rows.length} строк.`);
        render();
      } catch (err) {
        setMsg(false, err.message);
        render();
      }
    };
  }
  const cp = document.getElementById("cp-form");
  if (cp) {
    cp.onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(cp);
      try {
        const body = await api("/api/counterparties", {
          method: "POST",
          body: JSON.stringify({
            inn: fd.get("inn"),
            name: fd.get("name"),
            bankAccount: fd.get("bankAccount") || null,
            bik: fd.get("bik") || null,
          }),
        });
        await load();
        setMsg(true, body.message);
        render();
      } catch (err) {
        setMsg(false, err.message);
        render();
      }
    };
  }
  document.querySelectorAll("[data-pay]").forEach((row) => {
    row.onclick = () => {
      state.paymentId = Number(row.dataset.pay);
      render();
    };
  });
  document.querySelectorAll("[data-off]").forEach((btn) => {
    btn.onclick = async () => {
      try {
        const body = await api(`/api/counterparties/${btn.dataset.off}/deactivate`, { method: "POST", body: "{}" });
        await load();
        setMsg(true, body.message);
        render();
      } catch (err) {
        setMsg(false, err.message);
        render();
      }
    };
  });
}

// UC-2: кнопки Утвердить/Отклонить → POST /api/tasks/:id/decide.
async function decide(id, approve) {
  let comment = "";
  if (!approve) {
    comment = prompt("Комментарий к отклонению") || "";
  }
  try {
    const body = await api(`/api/tasks/${id}/decide`, {
      method: "POST",
      body: JSON.stringify({ approve, comment }),
    });
    await load();
    setMsg(true, body.message);
    render();
  } catch (err) {
    setMsg(false, err.message);
    render();
  }
}

// UC-4: сопоставить строку выписки с выбранным платежом (acceptDiff — только chief).
async function matchLine(lineId, acceptDiff) {
  const select = document.querySelector(`[data-line-pay="${lineId}"]`);
  const paymentId = select && select.value ? Number(select.value) : null;
  let comment = "";
  if (acceptDiff) comment = prompt("Решение по расхождению суммы") || "";
  try {
    const body = await api("/api/match", {
      method: "POST",
      body: JSON.stringify({ lineId: Number(lineId), paymentId, acceptDiff, comment }),
    });
    await load();
    setMsg(body.ok !== false && body.result !== "mismatch", body.message);
    if (body.result === "mismatch") setMsg(false, body.message);
    render();
  } catch (err) {
    setMsg(false, err.message);
    render();
  }
}

// Повторный /api/login без страницы входа (смена роли на демо-стенде).
async function switchAccount(login, password) {
  if (state.user && state.user.login === login) return;
  try {
    await api("/api/login", { method: "POST", body: JSON.stringify({ login, password }) });
    state.report = null;
    state.paymentId = null;
    await load();
    state.screen = menuOf(state.user)[0][0];
    setMsg(true, `Сессия: ${roleTitle(state.user)}`);
    render();
  } catch (err) {
    setMsg(false, err.message);
    render();
  }
}

// Старт: проверка сессии /api/me, затем load() и первый экран меню роли.
async function boot() {
  try {
    await api("/api/me");
    await load();
    state.screen = menuOf(state.user)[0][0];
  } catch (_err) {
    state.user = null;
    state.data = null;
  }
  render();
}

boot();
