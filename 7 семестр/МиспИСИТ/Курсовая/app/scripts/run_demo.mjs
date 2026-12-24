"use strict";

/**
 * Сквозной учебный сценарий UC-1 → UC-3 для evidence/demo-flow.json.
 * Запуск: node scripts/run_demo.mjs  (сервер и чистая БД install_db.ps1)
 */
import { writeFileSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const BASE = process.env.ISUP_URL || "http://127.0.0.1:4319";
const root = resolve(dirname(fileURLToPath(import.meta.url)), "../..");

function jar() {
  let cookie = "";
  return {
    async call(path, options = {}) {
      const res = await fetch(BASE + path, {
        ...options,
        headers: {
          "Content-Type": "application/json",
          ...(cookie ? { Cookie: cookie } : {}),
          ...(options.headers || {}),
        },
      });
      const set = res.headers.getSetCookie ? res.headers.getSetCookie() : [];
      if (set.length) cookie = set.map((c) => c.split(";")[0]).join("; ");
      const body = await res.json().catch(() => ({}));
      return { res, body };
    },
  };
}

async function login(login, password) {
  const s = jar();
  const out = await s.call("/api/login", {
    method: "POST",
    body: JSON.stringify({ login, password }),
  });
  if (!out.res.ok) throw new Error(`login ${login}: ${out.body.message}`);
  return s;
}

const log = [];

async function main() {
  const acc = await login("i.lavreshin", "buh");
  const boot = await acc.call("/api/bootstrap");
  const reg = await acc.call("/api/payments", {
    method: "POST",
    body: JSON.stringify({
      direction: "out",
      counterpartyId: boot.body.counterparties[0].id,
      basis: `Счёт-демо-${Date.now()}`,
      amount: 45000,
      cashflowItemId: null,
      cfoId: boot.body.cfos[0].id,
      dueDate: "2026-12-26",
      fileName: "demo.pdf",
      docType: "invoice",
      submit: true,
    }),
  });
  log.push({ step: "UC-1 incomplete", ok: !reg.res.ok, status: reg.res.status, message: reg.body.message });
  const cp = boot.body.counterparties.find((c) => c.inn === "7816123456");
  const item = boot.body.items.find((c) => c.code === "DDS-03");
  const cfo = boot.body.cfos.find((c) => c.code === "IT-1");
  const basis = `Счёт-демо-${Date.now()}`;
  const created = await acc.call("/api/payments", {
    method: "POST",
    body: JSON.stringify({
      direction: "out",
      counterpartyId: cp.id,
      basis,
      amount: 99000,
      cashflowItemId: item.id,
      cfoId: cfo.id,
      dueDate: "2026-12-26",
      fileName: "demo.pdf",
      submit: true,
    }),
  });
  log.push({ step: "UC-1 create", ok: created.res.ok, message: created.body.message });

  const appr = await login("a.approver", "approve");
  const boot2 = await appr.call("/api/bootstrap");
  const task = boot2.body.tasks.find((t) => t.basis === basis && t.status === "pending");
  const approved = await appr.call(`/api/tasks/${task.id}/decide`, {
    method: "POST",
    body: JSON.stringify({ approve: true, comment: "" }),
  });
  log.push({ step: "UC-2 approve", ok: approved.res.ok, result: approved.body.result });

  const treas = await login("t.treasurer", "treas");
  const boot3 = await treas.call("/api/bootstrap");
  const pay = boot3.body.payments.find((p) => p.basis === basis);
  const sent = await treas.call("/api/registry/send", {
    method: "POST",
    body: JSON.stringify({ paymentIds: [pay.id] }),
  });
  log.push({ step: "UC-3 registry", ok: sent.res.ok, message: sent.body.message });

  const fin = await login("f.finance", "fin");
  const rep = await fin.call("/api/report/dds?from=2026-12-01&to=2026-12-31");
  log.push({ step: "UC-5 report", ok: rep.res.ok, rows: rep.body.rows?.length ?? 0 });

  const outPath = resolve(root, "evidence/demo-flow.json");
  writeFileSync(outPath, JSON.stringify({ at: new Date().toISOString(), log }, null, 2), "utf8");
  console.log("written", outPath);
  for (const e of log) console.log(e.step, e.ok ? "OK" : "FAIL", e.message || e.result || "");
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});