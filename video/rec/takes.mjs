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
const scrollToEl = async (page, locator, ms = 1400) => {
  const box = await locator.first().boundingBox({ timeout: 3000 }).catch(() => null);
  if (box) await smoothScroll(page, Math.max(0, (await page.evaluate(() => scrollY)) + box.y - 90), ms);
};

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
  // Page 2, Signal detail: open the top card, then the chain timeline, the quotes and the brief. Scene s22.
  "R2-signal": {
    url: "#/signals",
    async act(page) {
      const m = t0();
      await page.waitForTimeout(600);
      await press(page, page.locator('a[href^="#/signals/"]').first());
      const opened = m();
      await page.waitForTimeout(1500);
      await smoothScroll(page, 700, 3200);
      await page.waitForTimeout(800);
      await scrollToEl(page, page.getByRole("heading", { name: "Brief" }), 2400);
      await page.waitForTimeout(1500);
      return { opened };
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
  // Page 3, Playbook detail: the YAML, the note, the gate checks and the example chains. Scene s12.
  "R3b-playbook": {
    url: "#/playbooks",
    async act(page) {
      const m = t0();
      await page.waitForTimeout(600);
      await press(page, page.locator('a[href^="#/playbooks/"]').first());
      const opened = m();
      await page.waitForTimeout(1500);
      await smoothScroll(page, 650, 3000);
      await page.waitForTimeout(1000);
      await smoothScroll(page, 1400, 3000);
      await page.waitForTimeout(1000);
      return { opened };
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
  // Twin 3, walk-through: walk mode, a few steps and turns, then photo mode. Scenes s19.
  "R11-twin-walk": {
    url: "#/buildings?mode=walk",
    settle: 4000,
    async act(page) {
      await twinReady(page);
      await page.evaluate(() => window.__twin.setMode("walk"));
      await page.waitForTimeout(1200);
      const m = t0();
      await page.evaluate(() => window.__twin.walk(["KeyW"], 2600));
      await page.evaluate(() => window.__twin.look(0.9, -0.05));
      await page.evaluate(() => window.__twin.walk(["KeyW"], 2000));
      await page.evaluate(() => window.__twin.look(-0.6, -0.1));
      await page.evaluate(() => window.__twin.walk(["KeyW", "KeyA"], 1800));
      const photo = m();
      await page.evaluate(() => window.__twin.setMode("photo"));
      await page.waitForTimeout(2500);
      return { photo };
    },
  },
};
