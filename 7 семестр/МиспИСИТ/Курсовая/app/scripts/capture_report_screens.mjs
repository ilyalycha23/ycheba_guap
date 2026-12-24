/**
 * Скриншоты для ПЗ: 1920×1080. Сервер: http://127.0.0.1:4319
 * node scripts/capture_report_screens.mjs
 */
import { chromium } from "playwright";
import { mkdir } from "fs/promises";
import path from "path";
import { fileURLToPath } from "url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const COURSE = path.resolve(__dirname, "../..");
const OUT = path.join(COURSE, "evidence", "screenshots");
const BASE = process.env.ISUP_URL || "http://127.0.0.1:4319";

async function login(page, loginName, password) {
  await page.goto(BASE, { waitUntil: "networkidle" });
  await page.fill('input[name="login"]', loginName);
  await page.fill('input[name="password"]', password);
  await page.click('button[type="submit"]');
  await page.waitForSelector("nav .nav-menu", { timeout: 10000 });
}

async function navTo(page, screen) {
  await page.click(`nav .nav-menu button[data-screen="${screen}"]`);
  await page.waitForTimeout(400);
}

async function shot(page, name) {
  await page.screenshot({ path: path.join(OUT, name), fullPage: false });
  console.log("written", name);
}

const flows = [
  async (page) => {
    await page.goto(BASE, { waitUntil: "networkidle" });
    await shot(page, "01-login.png");
  },
  async (page) => {
    await login(page, "i.lavreshin", "buh");
    await shot(page, "02-dashboard.png");
    await navTo(page, "payments");
    await shot(page, "02-payments.png");
    await navTo(page, "match");
    await shot(page, "04-match.png");
  },
  async (page) => {
    await login(page, "a.approver", "approve");
    await navTo(page, "tasks");
    await shot(page, "05-approval.png");
  },
  async (page) => {
    await login(page, "t.treasurer", "treas");
    await navTo(page, "registry");
    await shot(page, "03-registry.png");
  },
  async (page) => {
    await login(page, "f.finance", "fin");
    await navTo(page, "report");
    await page.fill('input[name="from"]', "2026-12-01");
    await page.fill('input[name="to"]', "2026-12-31");
    await page.click("#report-form button[type=submit]");
    await page.waitForTimeout(600);
    await shot(page, "07-report.png");
  },
  async (page) => {
    await login(page, "admin", "admin");
    await navTo(page, "dicts");
    await shot(page, "06-admin.png");
  },
];

const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: { width: 1920, height: 1080 },
  deviceScaleFactor: 1,
});
const page = await context.newPage();
await mkdir(OUT, { recursive: true });

for (const fn of flows) {
  await context.clearCookies();
  await fn(page);
}

await browser.close();
console.log("OK 1920x1080 ->", OUT);