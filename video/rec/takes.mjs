// The screen recordings of the Backcast video (spec 15.3). There is one take per UI page of spec 10.4, plus the 3D twin takes.
// Each take opens `url` on BASE, waits, records `act`, and writes public/rec/<id>.mp4. `act` returns marks
// (seconds into the take) for the scene code. The scene that uses each take is in beats.json ("show").
// Run (UI served from ui/dist):  CHROME_PATH=$(readlink -f $(which chromium)) npm run rec            all takes
//                                CHROME_PATH=... npm run rec -- R7-cases R9-twin-replay               some
// The twin takes use the URL params and window.__twin of ui/src/twin/Twin.tsx (docs/plans/ws5-twin.md).
import { glide, press, smoothScroll } from "./helpers.mjs";

// Port 5180 belongs to another project on this machine, so the default is 5181.
export const BASE = (process.env.BASE_URL || "http://127.0.0.1:5181/").replace(/\/?$/, "/");

// 1280x800 at device scale 1.5 records at 1920x1200: sharp text, and RecWindow crops to 16:9.
export const VIEWPORT = { width: 1280, height: 800, deviceScaleFactor: 1.5 };

const t0 = () => {
  const start = Date.now();
  return () => +((Date.now() - start) / 1000).toFixed(2);
};

/** Scroll to the first element that matches, eased, with a margin above it. No match within 3 s: no scroll. */
const scrollToEl = async (page, locator, ms = 1400, margin = 90) => {
  const box = await locator.first().boundingBox({ timeout: 3000 }).catch(() => null);
  if (box) await smoothScroll(page, Math.max(0, (await page.evaluate(() => scrollY)) + box.y - margin), ms);
};

/** Hides the drawn cursor (CURSOR) after the last click of a take, so it does not sit on the page content. */
const hideCursor = (page) => page.evaluate(() => document.querySelectorAll('body > div[style*="2147483647"]').forEach((d) => (d.style.display = "none")));

/** Waits until the twin engine is ready (WebGPU, or WebGL with ?renderer=webgl). */
const twinReady = (page) => page.waitForFunction(() => window.__twin?.ready, null, { timeout: 90000 });

/** Runs a __twin call that returns a promise, but waits at most `ms`: camera flights are slow in headless software GL. */
const twin = (page, call, arg, ms = 4000) =>
  page.evaluate(([call, arg, ms]) => Promise.race([window.__twin[call](...arg), new Promise((r) => setTimeout(r, ms))]), [call, arg, ms]);

/** The twin room with the most events in events.json: the room with the richest evidence. */
const busiestRoom = (page) =>
  page.evaluate(async () => {
    const get = async (f) => (await fetch(`data/buildings/${f}`, { headers: { Accept: "application/json" } })).json();
    const [id] = await get("index.json");
    const n = {};
    for (const e of await get(`${id}/events.json`)) for (const r of e.room_ids) n[r] = (n[r] ?? 0) + 1;
    return Object.entries(n).sort((a, b) => b[1] - a[1])[0]?.[0] ?? null;
  });

export const takes = {
  // Page 1, Signals: the capped queue for one supplier and week, then the Removed tab. Scene s21.
  "R1-signals": {
    url: "#/signals",
    async act(page) {
      const m = t0();
      await page.waitForTimeout(800);
      await glide(page, page.locator("#supplier"));
      await page.waitForTimeout(600);
      await smoothScroll(page, 520, 2600);
      await page.waitForTimeout(500);
      await smoothScroll(page, 0, 1200);
      const removed = m();
      await press(page, page.getByRole("tab", { name: /Removed/ }));
      await page.waitForTimeout(1600);
      await press(page, page.getByRole("tab", { name: /Queue/ }));
      await page.waitForTimeout(1000);
      return { removed };
    },
  },
  // Page 2, Signal detail: open the top card, then the brief section by section, one per phrase of the voice (s21):
  // the named contacts (the role-only rows scroll under the app bar), price intel, installed base, talking points.
  "R2-signal": {
    url: "#/signals",
    async act(page) {
      const m = t0();
      await page.waitForTimeout(600);
      await press(page, page.locator('a[href^="#/signals/"]').first());
      const opened = m();
      await hideCursor(page);
      await page.waitForTimeout(1000);
      const marks = { opened };
      const steps = [
        ["contacts", page.getByRole("row").filter({ has: page.getByRole("link") }), 58],
        ["price", page.getByRole("heading", { name: "Price intel" }), 70],
        ["installed", page.getByRole("heading", { name: "Installed base" }), 70],
        ["talking", page.getByRole("heading", { name: "Talking points" }), 70],
      ];
      for (const [name, loc, margin] of steps) {
        marks[name] = m();
        await scrollToEl(page, loc, 800, margin);
        await page.waitForTimeout(1800);
      }
      await page.waitForTimeout(1500);
      return marks;
    },
  },
  // Page 3, Playbooks: the list with status, origin and backtest numbers. Scene s12.
  "R3-playbooks": {
    url: "#/playbooks",
    async act(page) {
      await page.waitForTimeout(800);
      await press(page, page.getByRole("tab").nth(1));
      await page.waitForTimeout(1200);
      await press(page, page.getByRole("tab").first());
      await page.waitForTimeout(600);
      await smoothScroll(page, 500, 2600);
      await page.waitForTimeout(800);
    },
  },
  // Page 3, Playbook detail: the playbook that the factory proposed itself (origin proposed, live), with its note, gate
  // checks and definition. Scenes s11, s12.
  "R3b-playbook": {
    url: "#/playbooks",
    // 16:9 (1920x1080): the page can then scroll far enough that the empty example chains block sits under the app bar.
    viewport: { width: 1280, height: 720 },
    async act(page) {
      const m = t0();
      await page.waitForTimeout(600);
      await press(page, page.locator('a[href="#/playbooks/pb-aging-instrument-fleet-replacement"]').first());
      const opened = m();
      await hideCursor(page);
      // The page top (badges, backtest table, the note's rule) holds for s11 and the first half of s12. Then one scroll
      // goes past the empty example chains block to the YAML and the definition (window 180 to 720 days).
      await page.waitForTimeout(8000);
      const yaml = m();
      await scrollToEl(page, page.getByRole("heading", { name: "YAML" }), 1400, 70);
      await page.waitForTimeout(5000);
      return { opened, yaml };
    },
  },
  // Page 4, Backtest: the KPI tiles, the baselines B0, B1 and B2, the breakdowns, the lead time chart. Scenes s13, s14.
  "R4-backtest": {
    url: "#/backtest",
    async act(page) {
      const m = t0();
      await page.waitForTimeout(2200);
      const baselines = m();
      await scrollToEl(page, page.getByText(/B1/), 2000);
      await page.waitForTimeout(1800);
      const chart = m();
      await scrollToEl(page, page.locator('svg[aria-label^="Lead time distribution"]'), 2000);
      await page.waitForTimeout(2200);
      const tabs = page.getByRole("tab");
      if ((await tabs.count()) > 1) {
        await scrollToEl(page, tabs, 1400);
        await press(page, tabs.nth(1));
        await page.waitForTimeout(1500);
      }
      return { baselines, chart };
    },
  },
  // Page 5, Funnel and cost: the stages with the LLM cost per stage, per signal and per hit. Scene s15.
  "R5-funnel": {
    url: "#/funnel",
    async act(page) {
      await page.waitForTimeout(2000);
      await smoothScroll(page, 600, 3000);
      await page.waitForTimeout(1500);
    },
  },
  // Page 6, Buildings: the twin page as it opens, from above. Scene s16.
  "R6-buildings": {
    url: "#/buildings",
    settle: 4000,
    async act(page) {
      await twinReady(page);
      await page.waitForTimeout(1500);
      await page.mouse.move(640, 420, { steps: 60 });
      await page.waitForTimeout(2500);
    },
  },
  // Page 7, Cases: the Noodi replay, event by event. Scenes s10, s11.
  "R7-cases": {
    url: "#/cases/noodi",
    async act(page) {
      const m = t0();
      await page.waitForTimeout(800);
      await press(page, page.getByRole("button", { name: "Replay" }));
      const replay = m();
      await page.getByRole("button", { name: "Replay" }).waitFor({ timeout: 120000 });
      const done = m();
      await page.waitForTimeout(1500);
      return { replay, done };
    },
  },
  // Page 7, Cases: the Turku case for the hook, the 2016 tender and the 2026 direct award. Scenes s01, s02.
  "R7b-turku": {
    url: "#/cases/turku-microscope",
    async act(page) {
      await page.waitForTimeout(1500);
      await smoothScroll(page, 420, 2600);
      await page.waitForTimeout(2000);
    },
  },
  // Page 8, About: the pitch line, the links and the credits. Scene s25.
  "R8-about": {
    url: "#/about",
    async act(page) {
      await page.waitForTimeout(1500);
      await smoothScroll(page, 500, 2800);
      await page.waitForTimeout(1200);
    },
  },

  // Twin 1, replay: the time slider from the first event to today, seen from above. Scenes s16, s17.
  "R9-twin-replay": {
    url: "#/buildings?mode=replay",
    settle: 4000,
    async act(page) {
      await twinReady(page);
      await page.waitForTimeout(800);
      const m = t0();
      await twin(page, "playReplay", [14], 20000);
      return { replayEnd: m() };
    },
  },
  // Twin 2, room click: a real click on the busiest room opens its facts, then the evidence tab. Scene s18.
  "R10-twin-room": {
    url: "#/buildings?mode=room",
    settle: 4000,
    async act(page) {
      await twinReady(page);
      const room = await busiestRoom(page);
      if (!room) throw new Error("R10-twin-room: events.json names no room");
      await twin(page, "flyTo", [room]);
      await page.waitForTimeout(800);
      const at = await page.evaluate((r) => {
        const p = window.__twin.screenOfRoom(r);
        const box = document.querySelector("canvas")?.getBoundingClientRect();
        return p && box ? { x: box.left + p.x, y: box.top + p.y } : null;
      }, room);
      const m = t0();
      if (at) {
        await page.mouse.move(at.x, at.y, { steps: 60 });
        await page.waitForTimeout(300);
        await page.mouse.down(); await page.waitForTimeout(90); await page.mouse.up();
      }
      // A click on a wall or a label can miss the room. The API call opens the same facts, so the take always shows them.
      await page.waitForTimeout(600);
      await twin(page, "openRoom", [room], 3000);
      const clicked = m();
      await page.waitForTimeout(1800);
      await press(page, page.getByText(/^Evidence/).first());
      const evidence = m();
      await page.waitForTimeout(3500);
      return { room, clicked, evidence };
    },
  },
  // Twin 3, walk-through: the Walk mode game (docs/decisions/ws5-game.md). The technician starts outside, walks in through
  // the entrance to the first ticket ring (game.walkTo moves by real time), presses E, and the evidence panel opens.
  // A click first locks the pointer, as a user does, so the "Click the view" hint goes. The game fills the window and its
  // HUD sits at the top and the bottom, so the take is 16:9 (1920x1080) and needs no crop. Scene s19.
  "R11-twin-walk": {
    url: "#/buildings?mode=walk",
    viewport: { width: 1280, height: 720 },
    settle: 4000,
    async act(page) {
      await twinReady(page);
      await page.waitForFunction(() => window.__twin.game.state().loaded === true, null, { timeout: 30000 });
      const box = await page.locator("canvas").first().boundingBox();
      await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
      await hideCursor(page); // it would stay in the middle of the view while the pointer is locked
      const m = t0();
      await page.waitForTimeout(800);
      const room = await page.evaluate(() => window.__twin.game.state().tickets[0].room);
      const go = m();
      await page.evaluate((r) => window.__twin.game.walkTo(r, 14), room);
      const arrived = m();
      // E opens the ring at once (the prompt says so). Standing still takes 0.8 s more, and s19 is only 5.1 s long.
      await page.keyboard.press("KeyE");
      await page.locator('[role="dialog"]').first().waitFor({ timeout: 5000 });
      const evidence = m();
      await page.waitForTimeout(3500);
      return { room, go, arrived, evidence };
    },
  },
  // Video v2, the full field shift (record from the live site: BASE_URL=https://silvekoski.github.io/backcast/). Day outside
  // with the radio call and the minimap, through the entrance, night with the flashlight, ticket 1 (742-day toast), ticket 2,
  // the lift to floor 2 for ticket 3, the win card. Scenes s01, s16 to s19.
  "R12-game": {
    url: "#/buildings?mode=walk",
    viewport: { width: 1280, height: 720 },
    settle: 4000,
    async act(page) {
      const game = (fn, ...a) => page.evaluate(([fn, a]) => window.__twin.game[fn](...a), [fn, a]);
      const state = () => page.evaluate(() => window.__twin.game.state());
      const close = async () => {
        await page.getByRole("button", { name: "Close the room facts" }).click({ timeout: 3000 }).catch(() => {});
        await hideCursor(page);
      };
      await twinReady(page);
      await page.waitForFunction(() => window.__twin.game.state().loaded === true, null, { timeout: 30000 });
      const box = await page.locator("canvas").first().boundingBox();
      await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
      await hideCursor(page);
      const m = t0();
      await game("start"); // a fresh shift: the first radio call types in again after 0.9 s
      const radio = m();
      await page.waitForTimeout(4500);
      const { tickets } = await state();
      const go = m();
      const walk1 = game("walkTo", tickets[0].room, 14);
      await page.waitForTimeout(7000);
      await game("setNight", true); // the flashlight comes on with the night
      const night = m();
      await walk1;
      const ring1 = m();
      await page.keyboard.press("KeyE");
      const evidence1 = m();
      await page.waitForTimeout(4500);
      await close();
      await page.waitForTimeout(400);
      const go2 = m();
      await game("walkTo", tickets[1].room, 4);
      await page.keyboard.press("KeyE");
      const evidence2 = m();
      await page.waitForTimeout(5500); // the radio call of ticket 3 comes 5 s after ticket 2
      await close();
      const go3 = m();
      const walk3 = game("walkTo", tickets[2].room, 18);
      await page.waitForFunction(() => window.__twin.game.state().floor === 2, null, { timeout: 30000 }).catch(() => {});
      const floor2 = m();
      await walk3;
      const ring3 = m();
      await page.keyboard.press("KeyE");
      const evidence3 = m();
      await page.locator('[aria-label="Shift complete"]').waitFor({ timeout: 15000 });
      const win = m();
      await page.waitForTimeout(5000);
      return { radio, go, night, ring1, evidence1, go2, evidence2, go3, floor2, ring3, evidence3, win, tickets };
    },
  },
};
