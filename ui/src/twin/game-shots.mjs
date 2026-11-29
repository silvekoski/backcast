// Game check: a scripted field shift through window.__twin.game, with screenshots and console errors.
// Usage (from ui/): node src/twin/game-shots.mjs [baseUrl=http://127.0.0.1:5190/]
// Needs a running server (vite dev or preview). Screenshots go to /tmp/game-shots/. GAME_GPU="" uses the software path.
import { execSync } from "node:child_process";
import { mkdirSync } from "node:fs";
import { chromium } from "playwright-core";

const BASE = process.argv[2] ?? "http://127.0.0.1:5190/";
const OUT = "/tmp/game-shots";
mkdirSync(OUT, { recursive: true });
// The GPU flags of video/rec/helpers.mjs: WebGL 2 through EGL, about 59 fps headless.
const GPU = process.env.GAME_GPU ?? "--use-gl=angle --use-angle=gl-egl --ignore-gpu-blocklist --enable-gpu";
const executablePath = execSync("readlink -f $(which chromium)", { shell: "/bin/sh" }).toString().trim();
const browser = await chromium.launch({ executablePath, headless: true, args: GPU.split(" ").filter(Boolean) });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const errors = [];
page.on("console", (m) => m.type() === "error" && errors.push(`console: ${m.text()}`));
page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
page.on("response", (r) => r.status() >= 400 && errors.push(`HTTP ${r.status()} ${r.url()}`));
const check = (ok, msg) => ok || errors.push(`check: ${msg}`);
const shot = (name) => page.screenshot({ path: `${OUT}/${name}.png` });
const state = () => page.evaluate(() => window.__twin.game.state());
const wait = (ms) => page.waitForTimeout(ms);

try {
  await page.goto(`${BASE}#/buildings?mode=walk&renderer=webgl`, { waitUntil: "networkidle" });
  await page.waitForFunction(() => window.__twin?.ready === true, null, { timeout: 30000 });
  await page.waitForFunction(() => window.__twin.game.state().loaded === true, null, { timeout: 30000 });
  await wait(2500); // the radio call types out
  let s = await state();
  check(s.outside === true && s.floor === 1, `the game starts outside on the ground floor (${JSON.stringify(s)})`);
  check(s.tickets?.length === 3, `three tickets (${s.tickets?.length})`);
  await shot("1-start-outside-day");

  // Walk toward the entrance.
  await page.evaluate(() => window.__twin.walk(["KeyW"], 2200));
  await wait(300);
  await shot("2-walk-to-entrance");

  // Night with the flashlight.
  await page.evaluate(() => window.__twin.game.setNight(true));
  await wait(1800);
  s = await state();
  check(s.night && s.flashlight, "night turns the flashlight on");
  await shot("3-night-flashlight");
  await page.evaluate(() => window.__twin.game.setNight(false));
  await wait(1500);

  // Walk to the first ticket ring: the evidence chain opens after a moment.
  const first = s.tickets[0].room;
  await page.evaluate((room) => window.__twin.game.walkTo(room, 6), first);
  await wait(200);
  await shot("4-inside-at-ring");
  await wait(1600);
  check((await page.locator('[role="dialog"]').count()) >= 1, "standing in the ticket ring opens the evidence");
  s = await state();
  check(s.tickets[0].done, "the first ticket is closed");
  await shot("5-evidence-open");
  await page.locator('[aria-label="Close the room facts"]').click().catch(() => undefined);

  // Minimap close-up.
  const mini = page.locator('canvas[aria-label^="Minimap"]');
  await mini.screenshot({ path: `${OUT}/7-minimap.png` });

  // The other tickets, one through the lift.
  for (const t of s.tickets.slice(1)) {
    await page.evaluate((room) => window.__twin.game.walkTo(room, 7), t.room);
    await wait(1700);
    await page.locator('[aria-label="Close the room facts"]').click().catch(() => undefined);
    s = await state();
    check(s.tickets.find((x) => x.id === t.id)?.done, `ticket ${t.id} is closed`);
  }
  await page.waitForFunction(() => window.__twin.game.state().won === true, null, { timeout: 15000 });
  await wait(800);
  await shot("6-win-card");
} catch (e) {
  errors.push(`exception: ${e.message.split("\n")[0]}`);
}
console.log(errors.length ? `FAIL\n  ${errors.join("\n  ")}` : `Game checks passed. Screenshots in ${OUT}.`);
await browser.close();
process.exit(errors.length ? 1 : 0);
