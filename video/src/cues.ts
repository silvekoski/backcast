// Sounds that beats.json cannot express: [scene id, second into the scene, file in public/sfx without .mp3, volume].
// Typing sits where each VHS take types (0.6 s into a tape, after its Sleep 600ms). Clicks sit on the clicks of the
// UI takes (the marks that rec/takes.mjs returns, shifted by the cut in src/scenes/all.tsx).
import { FPS, cue } from "./kit";
import { MCP_TYPING, R10_CLICK, R3B } from "./scenes/all";

const T = 0.16; // typing volume
const K = 0.32; // click volume
const s18 = cue("s18", "Click", 0, 8) / FPS;
const s15 = (cue("s15", "All", 0, 100) - 8) / FPS;
void R10_CLICK;

export const SFX: [string, number, string, number][] = [
  ["s05", 0.6, "type", T],
  ["s06", 0.6, "type", T], ["s06", 2.0, "type", T],
  ["s07", 0.6, "type", T],
  ["s08", 0.6, "type", T],
  ["s15", s15 + 0.1, "type", T],
  ...MCP_TYPING.map(([id, s]) => [id, s, "type", T] as [string, number, string, number]),
  ["s11", R3B.click, "click", K],
  ["s18", s18 + 0.4, "click", K], ["s18", s18 + 92 / FPS, "click", K],
  ["s20", 8.55, "click", K],
  ["s21", 0.65, "click", K],
];

// The stage rail at the top: not used in this video.
export const STAGES: string[] = [];
export const RAIL: Record<string, number> = {};
