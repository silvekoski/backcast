// Export the slide deck (#/deck) to a PDF, one page per slide, with Playwright and the system Chromium.
// Usage: node scripts/export_deck.mjs [--dist ui/dist] [--out submission/deck.pdf] [--port 5183] [--allow-fixture]
// Build first: cd ui && bun run build (after `backcast export ui`, so dist/data has the real export).
// Checks: every slide is complete (no element outside the slide, no clipped text) and the PDF has one page per slide.
// Slide PNGs for a visual check go to /tmp/deck-shots/.
import { execSync, spawn } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const UI = path.join(ROOT, "ui");
const { chromium } = createRequire(path.join(UI, "package.json"))("playwright-core");

export function arg(name, fallback) {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 ? process.argv[i + 1] : fallback;
}

/** Serve a built dist with vite preview and open the system Chromium. WebGL runs on SwiftShader for the twin. */
export async function open(dist, port) {
  const data = path.join(dist, "data", "backtest.json");
  if (!existsSync(data)) throw new Error(`${data} is missing. Run "backcast export ui", then "cd ui && bun run build".`);
  const bt = JSON.parse(readFileSync(data, "utf8"));
  // No fixture numbers in a deliverable: fixtures are for local checks only.
  if (/fixture/i.test(bt.run_id) && !process.argv.includes("--allow-fixture")) throw new Error(`backtest.json is fixture data (run_id ${bt.run_id}). Use --allow-fixture and an --out outside submission/.`);
  const base = `http://127.0.0.1:${port}/`;
  // Another server on the port would pass the title check below, so the port must be free first.
  if (await fetch(base).then(() => true, () => false)) throw new Error(`port ${port} is busy. Pick a free port with --port.`);
  const server = spawn(path.join(UI, "node_modules/.bin/vite"), ["preview", "--outDir", dist, "--host", "127.0.0.1", "--port", String(port), "--strictPort"], {
    cwd: UI,
    stdio: "ignore",
  });
  for (let i = 0; ; i++) {
    try {
      const r = await fetch(base);
      if (r.ok && (await r.text()).includes("<title>Backcast</title>")) break;
    } catch {}
    if (i > 100 || server.exitCode !== null) {
      server.kill();
      throw new Error(`vite preview did not serve Backcast on port ${port}. Pick a free port with --port.`);
    }
    await new Promise((r) => setTimeout(r, 100));
  }
  const executablePath = execSync("readlink -f $(which chromium)", { shell: "/bin/sh" }).toString().trim();
  const browser = await chromium.launch({ executablePath, headless: true, args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
  const close = async () => {
    await browser.close();
    server.kill();
  };
  return { browser, base, close };
}

/** Open a route in export mode (no live twin frame), collect console errors, and wait for the data and the fonts. */
export async function load(browser, url, viewport) {
  const page = await browser.newPage({ viewport });
  const errors = [];
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  page.on("pageerror", (e) => errors.push(e.message));
  await page.addInitScript(() => (window.__twinExport = true));
  await page.goto(url, { waitUntil: "networkidle" });
  await page.waitForSelector("[data-ready]", { state: "attached", timeout: 15000 });
  const status = await page.getAttribute("[data-ready]", "data-status");
  if (status !== "ready") throw new Error(`${url}: data status is "${status}"`);
  await page.evaluate(() => document.fonts.ready);
  return { page, errors };
}

/**
 * Render the twin photo mode (#/buildings?mode=photo) in its own page at the size of each twin slot,
 * and put the shot into the slot. Returns the number of slots left empty (no canvas within 40 s).
 */
export async function fillTwin(browser, base, page) {
  const slots = page.locator("[data-twin]");
  const boxes = await slots.evaluateAll((es) => es.map((e) => [Math.round(e.clientWidth), Math.round(e.clientHeight)]));
  let empty = 0;
  for (const [i, [width, height]] of boxes.entries()) {
    // Twice the pixels, so the downscaled shot has smooth lines.
    const twin = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 2 });
    try {
      await twin.goto(`${base}?frame=twin#/buildings?mode=photo`, { waitUntil: "networkidle" });
      await twin.waitForSelector("canvas", { timeout: 40000 });
      // Photo mode loads the plans, then moves the camera for 1.2 s. Software WebGL is slow, so give it time.
      // shortcut: a fixed wait, because the twin pulses and no two frames are equal. Raise it if a shot shows the top view.
      await twin.waitForTimeout(10000);
      const png = (await twin.screenshot({ timeout: 120000 })).toString("base64");
      await slots.nth(i).evaluate((el, src) => {
        const img = document.createElement("img");
        img.src = src;
        img.alt = "3D twin, photo mode";
        img.style.cssText = "position:absolute;inset:0;width:100%;height:100%;object-fit:cover";
        el.replaceChildren(img);
        el.dataset.twin = "live";
        return img.decode();
      }, `data:image/png;base64,${png}`);
    } catch (e) {
      console.warn(`warning: twin slot ${i + 1} stays empty: ${e.message.split("\n")[0]}`);
      empty++;
    } finally {
      await twin.close();
    }
  }
  return empty;
}

/** Elements outside their slide, and text cut by its own box. */
async function cutText(page) {
  return page.evaluate(() =>
    [...document.querySelectorAll("[data-slide]")].flatMap((slide) => {
      const s = slide.getBoundingClientRect();
      const bad = [];
      for (const el of slide.querySelectorAll("*")) {
        if (el.closest("[data-twin]") && !el.matches("[data-twin]")) continue;
        const r = el.getBoundingClientRect();
        if (!r.width || !r.height) continue;
        const what = `${el.tagName.toLowerCase()} "${(el.textContent ?? "").trim().slice(0, 50)}"`;
        if (r.left < s.left - 1 || r.top < s.top - 1 || r.right > s.right + 1 || r.bottom > s.bottom + 1) bad.push(`slide ${slide.dataset.slide}: outside the slide: ${what}`);
        const hasText = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
        // Tight line heights overflow a little in height without any cut, so height counts only in a clipping box.
        const clips = getComputedStyle(el).overflowY !== "visible";
        if (hasText && (el.scrollWidth > el.clientWidth + 1 || (clips && el.scrollHeight > el.clientHeight + 1))) bad.push(`slide ${slide.dataset.slide}: text cut: ${what}`);
      }
      const leftover = (slide.textContent ?? "").match(/\{\{[^}]*\}\}|\bn\/a\b/g);
      if (leftover) bad.push(`slide ${slide.dataset.slide}: unfilled values: ${[...new Set(leftover)].join(", ")}`);
      return bad;
    }),
  );
}

async function main() {
  const dist = path.resolve(arg("dist", path.join(UI, "dist")));
  const out = path.resolve(arg("out", path.join(ROOT, "submission", "deck.pdf")));
  const port = Number(arg("port", 5183));
  const shots = "/tmp/deck-shots";
  mkdirSync(shots, { recursive: true });
  mkdirSync(path.dirname(out), { recursive: true });
  const { browser, base, close } = await open(dist, port);
  try {
    const { page, errors } = await load(browser, `${base}#/deck?print=1`, { width: 1920, height: 1080 });
    const slides = page.locator("[data-slide]");
    const n = await slides.count();
    const problems = await cutText(page);
    const slots = await fillTwin(browser, base, page);
    for (let i = 0; i < n; i++) await slides.nth(i).screenshot({ path: path.join(shots, `${String(i + 1).padStart(2, "0")}.png`) });
    await page.emulateMedia({ media: "print" });
    const pdf = await page.pdf({ width: "1920px", height: "1080px", printBackground: true, preferCSSPageSize: true });
    writeFileSync(out, pdf);
    const pages = (pdf.toString("latin1").match(/\/Type\s*\/Page(?!s)/g) ?? []).length;
    if (pages !== n) problems.push(`the PDF has ${pages} pages for ${n} slides`);
    if (slots) console.warn(`warning: ${slots} twin slot(s) are empty`);
    for (const e of errors) problems.push(`console: ${e}`);
    console.log(`${out}: ${pages} pages. Slide PNGs in ${shots}.`);
    if (problems.length) {
      console.error(`FAILED:\n  ${problems.join("\n  ")}`);
      process.exitCode = 1;
    }
  } finally {
    await close();
  }
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) await main();
