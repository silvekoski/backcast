// Render the cover (#/cover, 1600x1200) and the social preview (#/cover?social=1, 1280x640) to PNG.
// Usage: node scripts/render_cover.mjs [--dist ui/dist] [--out-dir submission] [--port 5183] [--allow-fixture]
// Build first: cd ui && bun run build. It also writes 400x300 and 320x160 copies to /tmp/cover-shots/ for the legibility check.
import { mkdirSync } from "node:fs";
import path from "node:path";
import { arg, fillTwin, load, open, ROOT } from "./export_deck.mjs";

const dist = path.resolve(arg("dist", path.join(ROOT, "ui", "dist")));
const outDir = path.resolve(arg("out-dir", path.join(ROOT, "submission")));
const port = Number(arg("port", 5183));
const small = "/tmp/cover-shots";
mkdirSync(outDir, { recursive: true });
mkdirSync(small, { recursive: true });

const jobs = [
  { file: "cover.png", route: "#/cover", width: 1600, height: 1200, smallWidth: 400 },
  { file: "social.png", route: "#/cover?social=1", width: 1280, height: 640, smallWidth: 320 },
];

const { browser, base, close } = await open(dist, port);
const problems = [];
try {
  for (const j of jobs) {
    const { page, errors } = await load(browser, `${base}${j.route}`, { width: j.width, height: j.height });
    const slots = await fillTwin(browser, base, page);
    const out = path.join(outDir, j.file);
    const png = await page.screenshot({ path: out });
    if (slots) console.warn(`warning: ${j.file}: the twin slot is empty`);
    for (const e of errors) problems.push(`${j.route}: console: ${e}`);
    await page.close();
    // Downscale in the browser, the same way a feed shows a thumbnail.
    const h = Math.round((j.smallWidth * j.height) / j.width);
    const thumb = await browser.newPage({ viewport: { width: j.smallWidth, height: h } });
    await thumb.setContent(`<body style="margin:0"><img src="data:image/png;base64,${png.toString("base64")}" style="width:${j.smallWidth}px;height:${h}px;display:block">`);
    await thumb.screenshot({ path: path.join(small, j.file.replace(".png", `-${j.smallWidth}.png`)) });
    await thumb.close();
    console.log(`${out}: ${j.width}x${j.height}`);
  }
} finally {
  await close();
}
if (problems.length) {
  console.error(`FAILED:\n  ${problems.join("\n  ")}`);
  process.exitCode = 1;
}
