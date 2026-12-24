"use strict";

const { test, before, after } = require("node:test");
const assert = require("node:assert/strict");

const BASE = process.env.ISUP_URL || "http://127.0.0.1:4319";
const SUF = String(Date.now());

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
      const body = await res.json();
      return { res, body };
    },
  };
}

async function login(loginName, password) {
  const s = jar();
  const { res, body } = await s.call("/api/login", {
    method: "POST",
    body: JSON.stringify({ login: loginName, password }),
  });
  assert.equal(res.status, 200, body.message);
  return s;
}

test("health and login", async () => {
  const health = await fetch(BASE + "/api/health");
  assert.equal(health.status, 200);
  const bad = jar();
  const denied = await bad.call("/api/login", {
    method: "POST",
    body: JSON.stringify({ login: "i.lavreshin", password: "wrong" }),
  });
  assert.equal(denied.res.status, 401);
  await login("i.lavreshin", "buh");
});

test("UC-1 duplicate basis is rejected and incomplete payment is rejected", async () => {
  const acc = await login("i.lavreshin", "buh");
  const boot = await acc.call("/api/bootstrap");
  const cp = boot.body.counterparties.find((c) => c.inn === "7816123456");
  const item = boot.body.items.find((c) => c.code === "DDS-03");
  const cfo = boot.body.cfos.find((c) => c.code === "IT-1");

  const incomplete = await acc.call("/api/payments", {
    method: "POST",
    body: JSON.stringify({
      direction: "out",
      counterpartyId: cp.id,
      basis: "Счёт-119",
      amount: 50000,
      cashflowItemId: null,
      cfoId: cfo.id,
      dueDate: "2026-12-25",
      fileName: "schet-119.pdf",
      submit: true,
    }),
  });
  assert.equal(incomplete.res.status, 400);

  const first = await acc.call("/api/payments", {
    method: "POST",
    body: JSON.stringify({
      direction: "out",
      counterpartyId: cp.id,
      basis: `Счёт-118-тест-${SUF}`,
      amount: 120000,
      cashflowItemId: item.id,
      cfoId: cfo.id,
      dueDate: "2026-12-25",
      fileName: "schet-118-test.pdf",
      submit: true,
    }),
  });
  assert.equal(first.res.status, 200, first.body.message);

  const dup = await acc.call("/api/payments", {
    method: "POST",
    body: JSON.stringify({
      direction: "out",
      counterpartyId: cp.id,
      basis: `Счёт-118-тест-${SUF}`,
      amount: 120000,
      cashflowItemId: item.id,
      cfoId: cfo.id,
      dueDate: "2026-12-25",
      fileName: "schet-118-test.pdf",
      submit: true,
    }),
  });
  assert.equal(dup.res.status, 409);
});

test("UC-2 reject without comment fails, approve over limit escalates", async () => {
  const acc = await login("i.lavreshin", "buh");
  const before = await acc.call("/api/bootstrap");
  const cp = before.body.counterparties.find((c) => c.inn === "7815223456");
  const item = before.body.items.find((c) => c.code === "DDS-02");
  const cfo = before.body.cfos.find((c) => c.code === "ADM-1");
  const created = await acc.call("/api/payments", {
    method: "POST",
    body: JSON.stringify({
      direction: "out",
      counterpartyId: cp.id,
      basis: `Счёт-сверх-лимита-${SUF}`,
      amount: 150000,
      cashflowItemId: item.id,
      cfoId: cfo.id,
      dueDate: "2026-12-26",
      fileName: "over-limit.pdf",
      submit: true,
    }),
  });
  assert.equal(created.res.status, 200, created.body.message);
  const boot = await acc.call("/api/bootstrap");
  const task = boot.body.tasks.find((t) => t.status === "pending" && Number(t.amount) === 150000);
  assert.ok(task, "нужна задача с суммой выше лимита первого уровня");

  const approver = await login("a.approver", "approve");
  const noComment = await approver.call(`/api/tasks/${task.id}/decide`, {
    method: "POST",
    body: JSON.stringify({ approve: false, comment: "" }),
  });
  assert.equal(noComment.res.status, 409);

  const escalated = await approver.call(`/api/tasks/${task.id}/decide`, {
    method: "POST",
    body: JSON.stringify({ approve: true, comment: "" }),
  });
  assert.equal(escalated.res.status, 200, escalated.body.message);
  assert.equal(escalated.body.result, "escalated");
});

test("UC-3 treasurer cannot put approval payment into registry", async () => {
  const treas = await login("t.treasurer", "treas");
  const boot = await treas.call("/api/bootstrap");
  const pending = boot.body.payments.find((p) => p.status === "approval");
  assert.ok(pending);
  const denied = await treas.call("/api/registry/send", {
    method: "POST",
    body: JSON.stringify({ paymentIds: [pending.id] }),
  });
  assert.equal(denied.res.status, 409);
});

test("UC-2 approve PL-246 and UC-3 send registry", async () => {
  const approver = await login("a.approver", "approve");
  const boot = await approver.call("/api/bootstrap");
  const task = boot.body.tasks.find((t) => t.number === "PL-246" && t.status === "pending");
  assert.ok(task, "задача по PL-246");
  const approved = await approver.call(`/api/tasks/${task.id}/decide`, {
    method: "POST",
    body: JSON.stringify({ approve: true, comment: "" }),
  });
  assert.equal(approved.res.status, 200, approved.body.message);
  assert.ok(["approved", "to_pay"].includes(approved.body.result), approved.body.result);

  const treas = await login("t.treasurer", "treas");
  const boot2 = await treas.call("/api/bootstrap");
  const pl246 = boot2.body.payments.find((p) => p.number === "PL-246" && p.status === "to_pay");
  assert.ok(pl246);
  const sent = await treas.call("/api/registry/send", {
    method: "POST",
    body: JSON.stringify({ paymentIds: [pl246.id] }),
  });
  assert.equal(sent.res.status, 200, sent.body.message);
});

test("UC-4 match statement line and chief accepts mismatch", async () => {
  const acc = await login("i.lavreshin", "buh");
  const boot = await acc.call("/api/bootstrap");
  const line = boot.body.lines.find((l) => Number(l.amount) === 119500);
  const pay = boot.body.payments.find((p) => p.number === "PL-237");
  assert.ok(line && pay);

  const mismatch = await acc.call("/api/match", {
    method: "POST",
    body: JSON.stringify({ lineId: line.id, paymentId: pay.id, acceptDiff: false, comment: "" }),
  });
  assert.equal(mismatch.res.status, 200);
  assert.equal(mismatch.body.result, "mismatch");

  const chief = await login("g.chief", "chief");
  const accepted = await chief.call("/api/match", {
    method: "POST",
    body: JSON.stringify({
      lineId: line.id,
      paymentId: pay.id,
      acceptDiff: true,
      comment: "Принято расхождение комиссии банка",
    }),
  });
  assert.equal(accepted.res.status, 200, accepted.body.message);
  assert.equal(accepted.body.result, "accepted_diff");
});

test("UC-6 duplicate INN is rejected", async () => {
  const admin = await login("admin", "admin");
  const dup = await admin.call("/api/counterparties", {
    method: "POST",
    body: JSON.stringify({ inn: "7816123456", name: "Повтор" }),
  });
  assert.equal(dup.res.status, 409);
});

test("accountant cannot open DDS report", async () => {
  const acc = await login("i.lavreshin", "buh");
  const denied = await acc.call("/api/report/dds?from=2026-12-01&to=2026-12-31");
  assert.equal(denied.res.status, 403);
});
