// Self-check for the pure twin logic. Run from ui/: bun src/twin/model.check.ts
import type { TwinItem } from "@/types/backcast";
import { solve, apply, invert } from "./homography";
import { centroid, dateRange, itemState, placeItems, roomAt, roomState, wallBoxes } from "./model";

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

if (failed) {
  console.log(`${failed} checks failed`);
  throw new Error("twin model checks failed");
}
console.log("All twin model checks passed.");
