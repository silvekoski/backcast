// Smoke test: serve a built dist with vite preview, open every route at two sizes, fail on console errors.
// Usage: node scripts/smoke.mjs [distDir=dist] [--allow-missing-data]
// Port: 5180, or SMOKE_PORT when 5180 is taken by another server.
// SMOKE_BASE=/backcast/ serves the build under a sub-path, as on GitHub Pages.
// --allow-missing-data ignores HTTP 404 for data/ files (for a run with no export).
// Screenshots go to /tmp/ui-shots/<width>x<height>/.
import { execSync, spawn } from "node:child_process";
import { existsSync, mkdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";

const UI = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const args = process.argv.slice(2);
const allowMissing = args.includes("--allow-missing-data");
const dist = path.resolve(args.find((a) => !a.startsWith("--")) ?? path.join(UI, "dist"));
const PORT = Number(process.env.SMOKE_PORT ?? 5180);
const SUB = process.env.SMOKE_BASE ?? "/";
const BASE = `http://127.0.0.1:${PORT}${SUB}`;
const SHOTS = "/tmp/ui-shots";
const SIZES = [
  [1280, 800],
  [1920, 1080],
];

const readJson = (f) => {
  const p = path.join(dist, "data", f);
  try {
    return existsSync(p) ? JSON.parse(readFileSync(p, "utf8")) : null;
  } catch {
    return null;
  }
};
const enc = encodeURIComponent;
const routes = ["/cases", "/signals", "/playbooks", "/backtest", "/funnel", "/buildings", "/about", "/deck", "/cover", "/no-such-page", "/signals/no-such-card"];
for (const c of readJson("cases.json") ?? []) routes.push(`/cases/${enc(c.case_id)}`);
const card = (readJson("cards.json") ?? [])[0];
if (card) routes.push(`/signals/${enc(card.card_id)}`);
const removed = (readJson("cards.json") ?? []).find((c) => c.status === "removed");
if (removed) routes.push(`/signals/${enc(removed.card_id)}`);
for (const p of (readJson("playbooks.json") ?? []).slice(0, 3)) routes.push(`/playbooks/${enc(p.playbook.id)}`);
const meta = readJson("meta.json");
if (meta?.default_building) routes.push(`/buildings/${enc(meta.default_building)}`);

// Route-specific interactions after the page loads.
const actions = {
  "/cases": async (page) => {
    const replay = page.getByRole("button", { name: "Replay" });
    if (!(await replay.count())) return;
    await replay.click();
    await page.waitForTimeout(2000);
  },
  "/signals": async (page) => {
    const tab = page.getByRole("tab", { name: /Removed/ });
    if (await tab.count()) await tab.click();
  },
};

const executablePath = execSync("readlink -f $(which chromium)", { shell: "/bin/sh" }).toString().trim();

const server = spawn(path.join(UI, "node_modules/.bin/vite"), ["preview", "--outDir", dist, "--base", SUB, "--host", "127.0.0.1", "--port", String(PORT), "--strictPort"], {
  cwd: UI,
  stdio: ["ignore", "pipe", "pipe"],
});
let serverLog = "";
server.stdout.on("data", (d) => (serverLog += d));
server.stderr.on("data", (d) => (serverLog += d));

let exited = false;
server.on("exit", () => (exited = true));

async function waitForServer() {
  for (let i = 0; i < 100; i++) {
    if (exited) break;
    try {
      // Check the title too: another app can hold the port.
      const r = await fetch(BASE);
      if (r.ok && (await r.text()).includes("<title>Backcast</title>")) return;
    } catch {}
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error(`vite preview did not serve Backcast on port ${PORT}. Set SMOKE_PORT to a free port.\n${serverLog}`);
}

const failures = [];
let browser;
try {
  await waitForServer();
  browser = await chromium.launch({ executablePath, headless: true });
  for (const [width, height] of SIZES) {
    const dir = path.join(SHOTS, `${width}x${height}`);
    mkdirSync(dir, { recursive: true });
    const ctx = await browser.newContext({ viewport: { width, height } });
    for (const route of routes) {
      const page = await ctx.newPage();
      const errors = [];
      const ignorable = (url) => allowMissing && /\/data\//.test(url);
      page.on("console", (m) => {
        if (m.type() === "error" && !ignorable(m.location()?.url ?? "")) errors.push(`console: ${m.text()}`);
      });
      page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
      page.on("response", (r) => {
        if (r.status() >= 400 && !ignorable(r.url())) errors.push(`HTTP ${r.status()} ${r.url()}`);
      });
      try {
        await page.goto(`${BASE}#${route}`, { waitUntil: "networkidle" });
        await page.waitForFunction(() => !document.querySelector('[aria-label="Loading"]'), null, { timeout: 10000 });
        if (actions[route]) await actions[route](page);
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
        if (overflow > 1) errors.push(`horizontal overflow of ${overflow}px`);
        const h1 = await page.locator("h1").count();
        if (h1 === 0 && !["/deck", "/cover"].includes(route)) errors.push("no h1 on the page");
      } catch (e) {
        errors.push(`exception: ${e.message.split("\n")[0]}`);
      }
      const name = route.replace(/^\//, "").replace(/[^a-z0-9-]+/gi, "_") || "root";
      await page.screenshot({ path: path.join(dir, `${name}.png`), fullPage: true }).catch(() => {});
      const status = errors.length ? "FAIL" : "ok";
      console.log(`${status} ${width}x${height} #${route}${errors.length ? `\n  ${errors.join("\n  ")}` : ""}`);
      if (errors.length) failures.push(`${width}x${height} #${route}`);
      await page.close();
    }
    await ctx.close();
  }
} finally {
  await browser?.close();
  server.kill();
}

console.log(`\n${failures.length ? `FAILED: ${failures.length}` : "All routes passed"} (${routes.length} routes x ${SIZES.length} sizes). Screenshots in ${SHOTS}.`);
process.exit(failures.length ? 1 : 0);
