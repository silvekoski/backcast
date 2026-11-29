// Render the project page images: each real screenshot on a CSS laptop, 1600x1200 PNG.
// Usage: node scripts/mockups/render_laptop.mjs
// Writes submission/screenshots-laptop/*.png, copies them to ui/public/screenshots/laptop/,
// and writes 800x600 copies to /tmp/laptop-shots/ for the visual check.
// Every number in the captions comes from ui/public/data/backtest.json or cases.json.
import { execSync } from "node:child_process";
import { copyFileSync, mkdirSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const UI = path.join(ROOT, "ui");
const { chromium } = createRequire(path.join(UI, "package.json"))("playwright-core");
const OUT = path.join(ROOT, "submission", "screenshots-laptop");
const PUB = path.join(UI, "public", "screenshots", "laptop");
const SMALL = "/tmp/laptop-shots";
for (const d of [OUT, PUB, SMALL]) mkdirSync(d, { recursive: true });

const shot = (f) => pathToFileURL(path.join(ROOT, "submission", f)).href;
const slides = [
  {
    file: "00-cover.png", img: shot("cover.png"), eyebrow: "Overview",
    headline: "See public tenders before they drop",
    caption: "Backcast reads public grants, building news and old contracts, and dates each signal. The median lead was <b>471 days</b> per hit on <b>37,303</b> test tenders.",
  },
  {
    file: "01-dated-proof.png", img: shot("screenshots/1-cases-noodi.png"), eyebrow: "Cases",
    headline: "Dated proof, not guesses",
    caption: "Construction news on <b>7 May 2024</b> named the new Noodi building. The tender for 16 biosafety cabinets in Noodi came on <b>19 May 2026</b>, <b>742 days</b> later.",
  },
  {
    file: "02-every-signal-has-a-source.png", img: shot("screenshots/2-signal-chain-brief.png"), eyebrow: "Signals",
    headline: "Every signal has a source",
    caption: "Each step in the chain has a date, a source link and an exact quote. The brief lists the people to contact and the source of each name.",
  },
  {
    file: "03-readable-playbooks.png", img: shot("screenshots/3-playbook-grant-names-instrument.png"), eyebrow: "Playbooks",
    headline: "Readable playbooks",
    caption: "A playbook is a short rule: an infrastructure grant names an instrument, and the buyer tenders it later. Each rule shows its backtest, its gate checks and real chains.",
  },
  {
    file: "04-backtested.png", img: shot("screenshots/4-backtest-vs-baselines.png"), eyebrow: "Backtest",
    headline: "Backtested against the official early notices",
    caption: "The median lead was <b>504.5 days</b> per tender. Prior information notices (B1) gave <b>152 days</b> and the contract clock (B2) gave <b>166 days</b>.",
  },
  {
    file: "05-cheap-and-traceable.png", img: shot("screenshots/5-funnel-and-cost.png"), eyebrow: "Funnel and cost",
    headline: "Cheap and traceable",
    caption: "Rules filter first, and an LLM reads only what passes. The cost is <b>USD 0.04</b> per hit, and the ledger records every call.",
  },
  {
    file: "06-walk-the-building.png", img: shot("screenshots/6-twin-game-evidence.png"), eyebrow: "Buildings",
    headline: "Walk the building",
    caption: "I walk a third-person character through Noodi on the real floor plan. Each room shows its expected purchase and the dated evidence for it.",
  },
];

const font = (pkg, file, family) => {
  const b64 = readFileSync(path.join(UI, "node_modules", "@fontsource-variable", pkg, "files", file)).toString("base64");
  return `@font-face{font-family:"${family}";font-weight:100 900;src:url(data:font/woff2;base64,${b64}) format("woff2");}`;
};
const fonts = font("inter", "inter-latin-wght-normal.woff2", "Inter Variable") + font("fredoka", "fredoka-latin-wght-normal.woff2", "Fredoka Variable");
const logo = pathToFileURL(path.join(UI, "public", "backcast.svg")).href;
const template = pathToFileURL(path.join(ROOT, "scripts", "mockups", "laptop.html")).href;

const browser = await chromium.launch({ executablePath: execSync("readlink -f $(which chromium)").toString().trim() });
try {
  const page = await browser.newPage({ viewport: { width: 1600, height: 1200 } });
  for (const s of slides) {
    await page.goto(template);
    await page.addStyleTag({ content: fonts });
    await page.evaluate(({ s, logo }) => {
      document.getElementById("logo").src = logo;
      document.getElementById("screen").src = s.img;
      document.getElementById("eyebrow").textContent = s.eyebrow;
      document.getElementById("headline").textContent = s.headline;
      document.getElementById("caption").innerHTML = s.caption;
    }, { s, logo });
    await page.evaluate(() => Promise.all([document.fonts.ready, ...[...document.images].map((i) => i.decode())]));
    // Check that the text block stays clear of the laptop lid.
    const gap = await page.evaluate(() => document.querySelector(".lid").getBoundingClientRect().top - document.querySelector(".text").getBoundingClientRect().bottom);
    if (gap < 24) console.warn(`warning: ${s.file}: text is ${gap}px from the laptop`);
    const out = path.join(OUT, s.file);
    const png = await page.screenshot({ path: out });
    copyFileSync(out, path.join(PUB, s.file));
    const thumb = await browser.newPage({ viewport: { width: 800, height: 600 } });
    await thumb.setContent(`<body style="margin:0"><img src="data:image/png;base64,${png.toString("base64")}" style="width:800px;height:600px;display:block">`);
    await thumb.screenshot({ path: path.join(SMALL, s.file) });
    await thumb.close();
    console.log(`${out} (gap ${Math.round(gap)}px)`);
  }
} finally {
  await browser.close();
}
