// Renders stills of the composition with one bundle: node stills.mjs <frame> [<frame> ...] -> out/stills/f<frame>.png
// Needs REMOTION_BROWSER (on NixOS: $(readlink -f $(which chromium))).
import { bundle } from "@remotion/bundler";
import { renderStill, selectComposition } from "@remotion/renderer";
import { mkdirSync } from "node:fs";

const browserExecutable = process.env.REMOTION_BROWSER || null;
const serveUrl = await bundle({ entryPoint: new URL("./src/index.ts", import.meta.url).pathname, publicDir: new URL("./public", import.meta.url).pathname });
mkdirSync("out/stills", { recursive: true });
const composition = await selectComposition({ serveUrl, id: "Video", browserExecutable });
for (const f of process.argv.slice(2)) {
  await renderStill({ composition, serveUrl, frame: Number(f), output: `out/stills/f${f}.png`, browserExecutable });
  console.log("still", f);
}
