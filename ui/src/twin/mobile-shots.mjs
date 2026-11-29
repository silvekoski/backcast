// Mobile check of the field shift game: serves dist, emulates phones, plays with touch only, and saves screenshots.
// Usage (from ui/): node src/twin/mobile-shots.mjs [distDir=dist]. Port: MOBILE_PORT, else 5194. Screenshots go to /tmp/mobile-shots/<device>/.
// Taps use page.touchscreen.tap. Drags on the joystick and the look area use CDP Input.dispatchTouchEvent.
// Emulation does not slow the GPU: the fps here is the fps of this machine at the phone size, not the fps of a phone.
import { execSync, spawn } from "node:child_process";
import { mkdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium, devices } from "playwright-core";

const UI = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const dist = path.resolve(process.argv[2] ?? path.join(UI, "dist"));
const PORT = Number(process.env.MOBILE_PORT ?? 5194);
const BASE = `http://127.0.0.1:${PORT}/`;
const OUT = "/tmp/mobile-shots";
const GPU = (process.env.GAME_GPU ?? "--use-gl=angle --use-angle=gl-egl --ignore-gpu-blocklist --enable-gpu").split(" ").filter(Boolean);
const DEVICES = [
  ["iphone14pro-landscape", devices["iPhone 14 Pro landscape"]],
  ["iphone14pro-portrait", devices["iPhone 14 Pro"]],
  ["pixel7-landscape", devices["Pixel 7 landscape"]],
  // 667 px: the Buildings mode bar and the view row do not fit on one line.
  ["iphone-se-landscape", devices["iPhone SE (3rd gen) landscape"]],
  ["ipad-pro-11-portrait", devices["iPad Pro 11"]],
];

const server = spawn(path.join(UI, "node_modules/.bin/vite"), ["preview", "--outDir", dist, "--host", "127.0.0.1", "--port", String(PORT), "--strictPort"], { cwd: UI, stdio: "ignore" });
for (let i = 0; ; i++) {
  try {
    if ((await fetch(BASE)).ok) break;
  } catch {
    /* not up yet */
  }
  if (i > 60) throw new Error(`vite preview did not start on port ${PORT}. Set MOBILE_PORT.`);
  await new Promise((r) => setTimeout(r, 250));
}

const executablePath = execSync("readlink -f $(which chromium)", { shell: "/bin/sh" }).toString().trim();
const browser = await chromium.launch({ executablePath, headless: true, args: GPU });
const failures = [];
const report = [];

for (const [name, dev] of DEVICES) {
  const dir = path.join(OUT, name);
  mkdirSync(dir, { recursive: true });
  const { defaultBrowserType: _, ...opts } = dev;
  const ctx = await browser.newContext({ ...opts, hasTouch: true, isMobile: true });
  const page = await ctx.newPage();
  const cdp = await ctx.newCDPSession(page);
  const errors = [];
  page.on("console", (m) => m.type() === "error" && errors.push(`console: ${m.text()}`));
  page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
  page.on("response", (r) => r.status() >= 400 && errors.push(`HTTP ${r.status()} ${r.url()}`));
  const check = (ok, msg) => ok || errors.push(`check: ${msg}`);
  const shot = (n) => page.screenshot({ path: path.join(dir, `${n}.png`) });
  const wait = (ms) => page.waitForTimeout(ms);
  const state = () => page.evaluate(() => window.__twin.game.state());
  const box = async (sel) => (await page.locator(sel).first().boundingBox()) ?? null;
  const tap = async (sel) => {
    const b = await box(sel);
    if (!b) return errors.push(`check: no ${sel} to tap`);
    await page.touchscreen.tap(b.x + b.width / 2, b.y + b.height / 2);
  };
  const touch = (type, pts) => cdp.send("Input.dispatchTouchEvent", { type, touchPoints: pts.map(([x, y], id) => ({ x, y, id })) });
  const { width: W, height: H } = opts.viewport;
  // Touch targets in the full-screen game (the fixed root): every visible button, tab and link is at least 44 px.
  // Links inside a dialog (the evidence, the win card text) are content links and do not count.
  const small = async (when) => {
    const list = await page.evaluate(() =>
      [...document.querySelectorAll("button, [role=tab], a")]
        .filter((e) => {
          const b = e.getBoundingClientRect();
          const cs = getComputedStyle(e);
          if (!b.width || cs.visibility === "hidden" || cs.pointerEvents === "none" || b.bottom <= 0 || b.top >= innerHeight || b.right <= 0 || b.left >= innerWidth) return false;
          if (!e.closest(".fixed") || (e.tagName === "A" && e.closest('[role="dialog"]'))) return false;
          return b.width < 43.5 || b.height < 43.5;
        })
        .map((e) => `"${(e.getAttribute("aria-label") || e.textContent).trim().slice(0, 30)}" ${Math.round(e.getBoundingClientRect().width)}x${Math.round(e.getBoundingClientRect().height)}`),
    );
    check(list.length === 0, `touch targets under 44 px (${when}): ${list.join(", ")}`);
  };
  // The toast must not lie on the radio banner or on the minimap.
  const clash = async (when) => {
    const r = await page.evaluate(() => {
      const rect = (e) => e && e.getBoundingClientRect();
      const st = [...document.querySelectorAll('[role="status"]')];
      const toast = rect(st.find((e) => !e.textContent.startsWith("Radio")));
      const radio = rect(st.find((e) => e.textContent.startsWith("Radio")));
      const mini = rect(document.querySelector('canvas[aria-label^="Minimap"]'));
      const hit = (a, b) => !!(a && b && a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom);
      return { toast: !!toast, radio: hit(toast, radio), mini: hit(toast, mini) };
    });
    check(!r.radio && !r.mini, `the toast is clear of the radio banner and the minimap (${when}: ${JSON.stringify(r)})`);
    return r.toast;
  };
  // Steer the joystick along game.route(room). A route to a ring on another floor ends at the lift: wait for the ride, then route again.
  const steer = async (room, onTick = async () => undefined, maxMs = 90000) => {
    const sb = await box('[aria-label^="Joystick"] > div');
    const cx = sb.x + sb.width / 2;
    const cy = sb.y + sb.height / 2;
    let route = await page.evaluate((r) => window.__twin.game.route(r), room);
    check(route.length >= 2, `a route to the ring in ${room} (${route.length} points)`);
    let wp = 1;
    const t0 = Date.now();
    await touch("touchStart", [[cx, cy]]);
    while (Date.now() - t0 < maxMs) {
      const s = await state();
      if (wp >= route.length) {
        if (!String(s.ring).startsWith("lift")) break;
        await touch("touchEnd", []);
        await page.waitForFunction((f) => window.__twin.game.state().floor !== f, s.floor, { timeout: 8000 });
        await wait(1200);
        route = await page.evaluate((r) => window.__twin.game.route(r), room);
        wp = 1;
        await touch("touchStart", [[cx, cy]]);
        continue;
      }
      const p = route[wp];
      const last = wp === route.length - 1;
      const dx = p.x - s.x;
      const dz = p.z - s.z;
      const d = Math.hypot(dx, dz);
      if (d < (last ? 0.5 : 1.0)) {
        wp++;
        continue;
      }
      // World direction to joystick: forward is -y, right is +x (game.ts step).
      const fwd = (-dx * Math.sin(s.yaw) - dz * Math.cos(s.yaw)) / d;
      const side = (dx * Math.cos(s.yaw) - dz * Math.sin(s.yaw)) / d;
      const k = last && d < 4 ? 0.5 : 1; // run, then walk into the ring
      await touch("touchMove", [[cx + side * 52 * k, cy - fwd * 52 * k]]);
      await onTick(Date.now() - t0);
      await wait(60);
    }
    await touch("touchEnd", []);
  };
  try {
    // 1. Reach the game from the app shell: the header link to Buildings, then the Walk tab, by touch.
    await page.goto(`${BASE}#/cases`, { waitUntil: "networkidle" });
    await shot("0-cases-header");
    // Under 1024 px the header has a menu button.
    await tap('button[aria-controls="main-menu"]');
    await wait(200);
    await shot("0b-menu-open");
    await tap('#main-menu a[href$="/buildings"]');
    await page.waitForFunction(() => window.__twin?.ready === true, null, { timeout: 30000 });
    await wait(800);
    await shot("1-buildings-page");
    check(await page.evaluate(() => matchMedia("(pointer: coarse)").matches), "the emulated phone has a coarse pointer");
    check((await page.evaluate(() => window.__twin.backend)) === "WebGL 2", "phones use WebGL 2");
    // Each mode tab is the top element at its centre (no row of the twin lies over it).
    check(
      await page.evaluate(() => [...document.querySelectorAll('[role="tab"]')].filter((t) => t.offsetParent).every((t) => { const b = t.getBoundingClientRect(); return t.contains(document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2)); })),
      "no control covers a mode tab",
    );
    await page.getByRole("tab", { name: "Walk" }).scrollIntoViewIfNeeded();
    await tap('[role="tab"]:has-text("Walk")');
    await page.waitForFunction(() => window.__twin.game.state().loaded === true, null, { timeout: 30000 });
    await wait(2500); // the radio call types out
    check((await page.locator('[aria-label^="Joystick"]').count()) === 1, "touch controls show");
    const leave = await box('button:has-text("Leave")');
    check(leave && leave.x >= 0 && leave.y >= 0 && leave.x + leave.width <= W && leave.y + leave.height <= H, "the Leave button is on screen");
    await shot("2-start");
    await small("start");

    // 2. Look: a drag on the right half turns the camera.
    const yaw0 = (await state()).yaw;
    await touch("touchStart", [[W * 0.8, H * 0.5]]);
    for (let k = 1; k <= 8; k++) await touch("touchMove", [[W * 0.8 - k * 15, H * 0.5 + k * 2]]);
    await touch("touchEnd", []);
    await wait(100);
    const yaw1 = (await state()).yaw;
    check(Math.abs(yaw1 - yaw0) > 0.1, `a drag on the look area turns the camera (${yaw0} to ${yaw1})`);
    // Pinch: two fingers apart bring the camera closer. No check: the distance is not in the state.
    await touch("touchStart", [[W * 0.7, H * 0.5], [W * 0.8, H * 0.5]]);
    for (let k = 1; k <= 5; k++) await touch("touchMove", [[W * 0.7 - k * 6, H * 0.5], [W * 0.8 + k * 6, H * 0.5]]);
    await touch("touchEnd", []);
    // Jump here: a jump in a ring starts the ring timer again, and the evidence would open a second time.
    await tap('[aria-label="Jump"]');
    await wait(150);
    await shot("2b-jump");
    // The page does not scroll.
    check((await page.evaluate(() => document.scrollingElement.scrollTop)) === 0, "the page does not scroll");

    // 3. Walk with the joystick along the route to the first ticket ring.
    const s0 = await state();
    let shotWalk = false;
    const fpsSamples = [];
    await steer(s0.tickets[0].room, async (ms) => {
      if (shotWalk || ms < 2500) return;
      shotWalk = true;
      fpsSamples.push(await page.evaluate(() => window.__twin.stats().fps));
      await shot("3-walking");
    });
    fpsSamples.push(await page.evaluate(() => window.__twin.stats().fps));
    const s1 = await state();
    check(s1.ring === s0.tickets[0].id, `the player stands in the first ticket ring (ring ${s1.ring}, at ${s1.x}, ${s1.z})`);
    await shot("4-in-ring");
    // Standing still in the ring opens the evidence by itself.
    await page.locator('[role="dialog"]').waitFor({ timeout: 5000 }).catch(() => undefined);
    await wait(600);
    check((await page.locator('[role="dialog"]').count()) === 1, "standing in the ring opens the evidence");
    check((await state()).tickets[0].done, "the first ticket is closed");
    await shot("5-evidence-sheet");
    check(await clash("first ring"), "a toast shows after the first ring");
    check((await page.locator('[aria-label^="Joystick"]').count()) === 0, "the touch controls hide under the evidence sheet");
    await small("evidence sheet");
    // The sheet scrolls with a touch drag.
    const sheet = await box('[role="dialog"]');
    if (sheet) {
      await touch("touchStart", [[sheet.x + sheet.width / 2, sheet.y + sheet.height * 0.8]]);
      for (let k = 1; k <= 8; k++) await touch("touchMove", [[sheet.x + sheet.width / 2, sheet.y + sheet.height * 0.8 - k * 20]]);
      await touch("touchEnd", []);
      await wait(400);
      check((await page.evaluate(() => document.querySelector('[role="dialog"]').scrollTop)) > 0, "the evidence sheet scrolls");
      await shot("6-evidence-scrolled");
    }
    await tap('[aria-label="Close the room facts"]');
    await wait(300);
    check((await page.locator('[role="dialog"]').count()) === 0, "the close button closes the sheet");
    // E opens the evidence of the ring again.
    await tap('[aria-label^="Interact"]');
    await wait(400);
    check((await page.locator('[role="dialog"]').count()) === 1, "the E button opens the evidence in a ring");
    await tap('[aria-label="Close the room facts"]');
    await wait(300);

    // 4. Buttons: flashlight, day or night, jump, the ticket, help, photo.
    const fl = (await state()).flashlight;
    await tap('[aria-label="Flashlight"]');
    await wait(100);
    check((await state()).flashlight !== fl, "the Light button toggles the flashlight");
    await tap('[aria-label="Day or night"]');
    await wait(1800);
    check((await state()).night === true, "the Day or night button turns on the night");
    await shot("7-night");
    await tap('[aria-label="Day or night"]');
    await wait(1500);
    await tap('[aria-label^="Signal ticket"]');
    await wait(300);
    await shot("8-ticket-open");
    await small("ticket open");
    await tap('[aria-label="Signal ticket: tap to close"]');
    await wait(200);
    check((await page.locator('[aria-label="Signal ticket: tap to close"]').count()) === 0, "a tap closes the ticket again");
    await tap('[aria-label="Controls"]');
    await wait(300);
    check((await page.locator('h3:has-text("Controls")').count()) === 1, "the Help button opens the controls card");
    await shot("9-help");
    await page.touchscreen.tap(8, H - 8);
    await wait(200);
    await tap('[aria-label="Photo mode"]');
    await wait(500);
    check((await page.locator('[aria-label^="Joystick"]').count()) === 0, "photo mode hides the touch controls");
    await page.touchscreen.tap(W / 2, H / 2);
    await wait(200);
    await tap('button:has-text("Exit photo mode")');
    await wait(500);
    check((await page.locator('[aria-label^="Joystick"]').count()) === 1, "leaving photo mode brings the touch controls back");

    // 5. The other tickets, then the win card must fit the screen. The first device steers by touch along game.route
    //    (ticket 2 shares the room of ticket 1, and ticket 3 is on floor 2 through the lift). The second one walks by script.
    if (name === DEVICES[0][0] || name === DEVICES[1][0]) {
      for (const [k, t] of (await state()).tickets.slice(1).entries()) {
        if (name === DEVICES[0][0]) {
          await steer(t.room);
          check((await state()).ring === t.id, `steering along game.route reaches the ring of ticket ${k + 2} (ring ${(await state()).ring})`);
          await page.locator('[role="dialog"]').waitFor({ timeout: 5000 }).catch(() => undefined);
        } else await page.evaluate((r) => window.__twin.game.walkTo(r, 4), t.room);
        await wait(1600);
        await clash(`ticket ${k + 2}`);
        await shot(`9-ticket-${k + 2}-sheet`);
        await wait(4000); // the next radio call is due 5 s after the ring, while the toast is still up
        await clash(`ticket ${k + 2}, 5.6 s`);
        await shot(`9-ticket-${k + 2}-sheet-later`);
        await tap('[aria-label="Close the room facts"]');
      }
      await page.waitForFunction(() => window.__twin.game.state().won === true, null, { timeout: 15000 });
      await wait(600);
      const win = await box('[aria-label="Shift complete"]');
      check(win && win.y >= 0 && win.y + win.height <= H + 1, "the win card fits the screen");
      const leave = await box('button:has-text("Leave the game")');
      check(leave && leave.y >= 0 && leave.y + leave.height <= H, "the Leave the game button is on screen without a scroll");
      await small("win card");
      await shot("10-win");
    }
    report.push(`${name} ${W}x${H}: fps ${fpsSamples.map((f) => Math.round(f)).join(", ")}`);
  } catch (e) {
    errors.push(`exception: ${e.message.split("\n")[0]}`);
  }
  console.log(`${errors.length ? "FAIL" : "ok"} ${name}${errors.length ? `\n  ${errors.join("\n  ")}` : ""}`);
  if (errors.length) failures.push(name);
  await ctx.close();
}
await browser.close();
server.kill();
console.log(report.join("\n"));
console.log("Note: emulation does not slow the GPU, so a real phone is slower than this.");
console.log(failures.length ? `FAILED: ${failures.join(", ")}` : `All mobile checks passed. Screenshots in ${OUT}.`);
process.exit(failures.length ? 1 : 0);
