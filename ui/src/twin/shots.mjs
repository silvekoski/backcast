// Twin check: headless screenshots of each mode at two sizes, console errors, hit test, one texture per floor.
// Usage (from ui/): node src/twin/shots.mjs [baseUrl=http://127.0.0.1:5182/]
// TWIN_GPU_ARGS="--enable-unsafe-webgpu" runs the WebGPU path (about 60 fps headless). Without it, Chromium uses the WebGL 2 fallback (about 4 fps headless).
// Needs a running server (vite dev or preview). Screenshots go to /tmp/twin-shots/<w>x<h>/.
import { execSync } from "node:child_process";
import { mkdirSync } from "node:fs";
import path from "node:path";
import { chromium } from "playwright-core";

const BASE = process.argv[2] ?? "http://127.0.0.1:5182/";
const OUT = "/tmp/twin-shots";
const SIZES = [
  [1280, 800],
  [1920, 1080],
];
const executablePath = execSync("readlink -f $(which chromium)", { shell: "/bin/sh" }).toString().trim();
const browser = await chromium.launch({ executablePath, headless: true, args: process.env.TWIN_GPU_ARGS ? process.env.TWIN_GPU_ARGS.split(" ") : [] });
const failures = [];

// Optional export files (meta, chains, cards, suppliers) may be absent: a 404 under data/ is not a failure (as smoke --allow-missing-data).
const optional = (url) => /\/data\/[^/]+\.json$/.test(url ?? "");

for (const [width, height] of SIZES) {
  const dir = path.join(OUT, `${width}x${height}`);
  mkdirSync(dir, { recursive: true });
  const ctx = await browser.newContext({ viewport: { width, height } });
  const errors = [];
  let page = null;
  // A fresh page per take, as a recording script would do.
  // Closing a tab drops the WebGPU device and its pending error scopes. Those teardown messages are not app errors.
  let tab = { live: false };
  const open = async (hash) => {
    tab.live = false;
    await page?.close();
    page = await ctx.newPage();
    const mine = (tab = { live: true });
    page.on("console", (m) => mine.live && m.type() === "error" && !optional(m.location()?.url) && errors.push(`console: ${m.text()}`));
    page.on("pageerror", (e) => mine.live && errors.push(`pageerror: ${e.message}`));
    page.on("response", (r) => r.status() >= 400 && !optional(r.url()) && errors.push(`HTTP ${r.status()} ${r.url()}`));
    await page.goto(`${BASE}#${hash}`, { waitUntil: "networkidle" });
    await page.waitForFunction(() => window.__twin?.ready === true, null, { timeout: 30000 });
    await page.waitForTimeout(1500);
    // After a WebGPU device loss the twin rebuilds on WebGL 2: wait for that engine too.
    await page.waitForFunction(() => window.__twin?.ready === true, null, { timeout: 30000 });
  };
  const shot = (name) => page.screenshot({ path: path.join(dir, `${name}.png`) });
  const check = (ok, msg) => ok || errors.push(`check: ${msg}`);
  try {
    // 1. Replay from above, mid-way through the tenders.
    await open("/buildings?mode=replay&t=2026-07-10");
    const stats = await page.evaluate(() => window.__twin.stats());
    console.log(`${width}x${height} stats`, JSON.stringify(stats));
    check(stats.floorTextures === stats.floors && stats.floors > 0, `one floor texture per floor (${stats.floorTextures} for ${stats.floors})`);
    await shot("1-replay-top");

    // 2. Hover: the homography hit test maps the room centroid back to the same room.
    const room = await page.evaluate(() => {
      const ids = ["tuni-sahkotalo-noodi-f1-noodi", "tuni-sahkotalo-noodi-f1-e"];
      return ids.map((id) => ({ id, at: window.__twin.screenOfRoom(id) }));
    });
    const canvas = await page.locator("canvas").first().boundingBox();
    for (const r of room) {
      if (!r.at) continue;
      await page.mouse.move(canvas.x + r.at.x, canvas.y + r.at.y);
      await page.waitForTimeout(250);
      const hit = await page.evaluate(([x, y]) => window.__twin.roomAtScreen(x, y), [r.at.x, r.at.y]);
      check(hit === r.id, `hit test at ${r.id} gave ${hit}`);
    }
    await shot("2-hover");

    // 3. Replay in 3D with all floors spread apart.
    await page.evaluate(() => {
      window.__twin.setFloor("all");
      window.__twin.setView("orbit");
    });
    await page.waitForTimeout(1600);
    await shot("3-replay-3d-all-floors");

    // 4. Room view with the facts panel, items then evidence.
    await open("/buildings?mode=room&room=tuni-sahkotalo-noodi-f1-noodi&t=2026-08-15");
    await shot("4-room-items");
    await page.getByRole("tab", { name: /Evidence/ }).click();
    await page.waitForTimeout(300);
    await shot("5-room-evidence");

    // 5. Scripted replay take.
    await page.evaluate(() => window.__twin.playReplay(2));
    await page.waitForTimeout(300);
    await shot("6-replay-end");

    // 6. Field shift game (Walk mode): walk forward, the controls overlay, then a scripted walk into the first ticket ring.
    await open("/buildings?mode=walk&t=2026-08-15");
    await page.evaluate(() => window.__twin.walk(["KeyW"], 900));
    await page.waitForTimeout(300);
    await shot("7-walk");
    await page.keyboard.press("F1");
    await page.waitForTimeout(200);
    await shot("8-walk-controls");
    await page.keyboard.press("F1");
    const ticketRoom = await page.evaluate(() => window.__twin.game.state().tickets[0].room);
    await page.evaluate((r) => window.__twin.game.walkTo(r, 3), ticketRoom);
    // The ring opens after 0.8 s of standing still (a few frames on the software renderer).
    await page.locator('[role="dialog"]').waitFor({ timeout: 25000 }).catch(() => undefined);
    check((await page.locator('[role="dialog"]').count()) === 1, "standing in a ticket ring opens the evidence");
    await shot("8b-walk-ring");
    // E opens the evidence of the ring the player stands in. A DOM click: the software renderer can take seconds per frame.
    await page.evaluate(() => document.querySelector('[aria-label="Close the room facts"]')?.click());
    await page.keyboard.press("e");
    await page.waitForTimeout(300);
    check((await page.locator('[role="dialog"]').count()) === 1, "E opens the evidence in a ring");

    // 7. Photo mode hides the UI.
    await open("/buildings?mode=photo&t=2026-10-30");
    await page.waitForTimeout(1500);
    const visibleUi = await page.locator('[role="tablist"]').count();
    check(visibleUi === 0, "photo mode hides the mode bar");
    await shot("9-photo");
    await page.keyboard.press("p");
    await page.waitForTimeout(300);
    check((await page.locator('[role="tablist"]').count()) === 1, "P leaves photo mode");
  } catch (e) {
    errors.push(`exception: ${e.message.split("\n")[0]}`);
  }
  tab.live = false;
  console.log(`${errors.length ? "FAIL" : "ok"} ${width}x${height}${errors.length ? `\n  ${errors.join("\n  ")}` : ""}`);
  if (errors.length) failures.push(`${width}x${height}`);
  await ctx.close();
}
await browser.close();
console.log(failures.length ? `FAILED: ${failures.join(", ")}` : `All twin checks passed. Screenshots in ${OUT}.`);
process.exit(failures.length ? 1 : 0);
