// Self-check for the pure twin logic. Run from ui/: bun src/twin/model.check.ts
import type { TwinItem } from "@/types/backcast";
import { solve, apply, invert } from "./homography";
// @ts-expect-error Bun runs this check, and the UI build has no Node types.
import { readFileSync } from "node:fs";
import type { ChainExport, Signal, TwinBuilding } from "@/types/backcast";
import { centroid, cutDoors, dateRange, insideMask, itemState, placeItems, roomAt, roomState, wallBoxes } from "./model";
import { buildTickets } from "./tickets";

let failed = 0;
const check = (ok: boolean, what: string) => {
  if (!ok) failed++;
  console.log(`${ok ? "ok  " : "FAIL"} ${what}`);
};

const item = (t: Partial<TwinItem["timeline"]>): TwinItem => ({ item_id: "i", room_id: "r", item_class: "other", label: "x", timeline: t });
const full = item({ predicted_at: "2024-01-01", signal_public: "2024-02-01", tender_published: "2025-01-01", awarded_at: "2025-06-01", winner: "W" });

check(itemState(full, "2023-12-31") === "hidden", "hidden before the prediction");
check(itemState(full, "2024-01-01") === "predicted", "predicted on the prediction day");
check(itemState(full, "2024-03-01") === "signal", "signal public after the signal date");
check(itemState(full, "2025-01-01") === "tender", "tender published on the tender day");
check(itemState(full, "2026-01-01") === "awarded", "awarded after the award date");
check(itemState(item({}), "2020-01-01") === "predicted", "an item with no dates counts as predicted");
check(itemState(item({ tender_published: "2025-01-01" }), "2024-01-01") === "hidden", "an item that starts at its tender is hidden before it");
check(roomState([item({ signal_public: "2024-01-01" }), full], "2025-02-01") === "tender", "a room takes its highest item state");
check(roomState([], "2025-02-01") === "hidden", "an empty room is hidden");

const [a, b] = dateRange([full], [{ date: "2023-05-05", kind: "signal", title: "t", url: "u" }]);
check(a === "2023-05-05" && b === "2025-06-01", "the replay runs from the first fact to the last");

const square = [
  [0.2, 0.2],
  [0.6, 0.2],
  [0.6, 0.4],
  [0.2, 0.4],
];
const [cx, cy] = centroid(square);
check(Math.abs(cx - 0.4) < 1e-9 && Math.abs(cy - 0.3) < 1e-9, "centroid of a rectangle");
const places = placeItems(square, 5, 1);
check(places.length === 5 && places.every(([u, v]) => u > 0.2 && u < 0.6 && v > 0.2 && v < 0.4), "item places stay inside the room");
check(new Set(places.map((p) => p.join())).size === 5, "item places do not overlap");

const rooms = [
  { room_id: "big", floor: 1, label: "Big", room_type: "office", polygon: [[0, 0], [1, 0], [1, 1], [0, 1]] },
  { room_id: "small", floor: 1, label: "Small", room_type: "office", polygon: square },
  { room_id: "up", floor: 2, label: "Up", room_type: "office", polygon: square },
];
check(roomAt(rooms, 1, [0.3, 0.3])?.room_id === "small", "the smallest room under a point wins");
check(roomAt(rooms, 1, [0.9, 0.9])?.room_id === "big", "a point outside the small room hits the big one");
check(roomAt(rooms, 2, [0.9, 0.9]) === null, "other floors do not answer");

// Homography: a plan quad seen under a projection maps back to the plan.
const plan = [
  [0, 0],
  [1, 0],
  [1, 1],
  [0, 1],
] as const;
const screen = [
  [100, 120],
  [420, 100],
  [460, 380],
  [80, 400],
] as const;
const h = solve(plan, screen);
const back = h && invert(h);
const p = back && apply(back, apply(h!, [0.3, 0.7]));
check(!!p && Math.abs(p[0] - 0.3) < 1e-9 && Math.abs(p[1] - 0.7) < 1e-9, "homography round trip");

// Walls: runs merge down while they match.
const grid = [
  1, 1, 0, 0,
  1, 1, 0, 1,
  0, 0, 0, 1,
];
const { boxes } = wallBoxes((i) => grid[i]! * 255, 4, 3);
check(boxes.length === 2 && boxes.some((x) => x.join() === "0,0,2,2") && boxes.some((x) => x.join() === "3,1,4,3"), "wall cells merge into two boxes");

// Building outline: a 10 x 8 box of walls with a break of one cell in its top wall. The break does not leak.
const W = 14;
const Hh = 12;
const box = new Uint8Array(W * Hh);
for (let y = 2; y <= 9; y++)
  for (let x = 2; x <= 11; x++) if (y === 2 || y === 9 || x === 2 || x === 11) box[y * W + x] = 255;
box[2 * W + 6] = 0;
const ins = insideMask((i) => box[i]!, W, Hh, 1);
check(ins[5 * W + 6] === 1 && ins[0] === 0 && ins[2 * W + 6] === 1, "a one-cell break in the outer wall does not leak the inside");
check(ins[1 * W + 6] === 0 && ins[10 * W + 6] === 0, "the cells just outside the walls stay outside");
const doors = cutDoors(box, ins, W, Hh, [{ axis: "row", at: 5, from: -1 }], 1, 2);
check(doors.length === 1 && doors[0]!.cx === 2 && doors[0]!.nx === -1 && box[5 * W + 2] === 0 && box[4 * W + 2] === 0, "a door cuts the west wall and faces west");

// Tickets from the real export: the three Noodi tenders with a chain, each radio call reads another signal.
const dir = "public/data/buildings/tuni-sahkotalo-noodi/";
const json = <T,>(f: string): T => JSON.parse(readFileSync(dir + f, "utf8")) as T;
const sigs = json<Signal[]>("signals.json");
const tickets = buildTickets(json<TwinBuilding>("building.json"), json("items.json"), json<ChainExport[]>("chains.json"), new Map(sigs.map((x) => [x.signal_id, x])));
check(tickets.length === 3, `three tickets (${tickets.map((t) => t.id).join(", ")})`);
check(tickets.every((t) => t.radio && t.first && t.radio.public_date < t.published), "each ticket has a radio signal before its tender");
check(new Set(tickets.map((t) => t.radio!.url)).size === 3, "the three radio calls read three different signals");
check(tickets[tickets.length - 1]!.floor >= tickets[0]!.floor, "tickets go up the floors");

if (failed) {
  console.log(`${failed} checks failed`);
  throw new Error("twin model checks failed");
}
console.log("All twin model checks passed.");
