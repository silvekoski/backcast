// Pure twin logic: item states over time, room states, the replay range and item places. No three.js here.
import type { TwinEvent, TwinItem, TwinRoom } from "@/types/backcast";
import { inside, type Point } from "./homography";

export type ItemState = "hidden" | "predicted" | "signal" | "tender" | "awarded";
export const RANK: Record<ItemState, number> = { hidden: 0, predicted: 1, signal: 2, tender: 3, awarded: 4 };
export const STATE_LABEL: Record<ItemState, string> = {
  hidden: "Not predicted yet",
  predicted: "Predicted",
  signal: "Signal public",
  tender: "Tender published",
  awarded: "Awarded",
};

const dates = (i: TwinItem) => [i.timeline.predicted_at, i.timeline.signal_public, i.timeline.tender_published, i.timeline.awarded_at];

/** State of an item on an ISO day. An item with no date at all counts as predicted from the start. */
export function itemState(item: TwinItem, day: string): ItemState {
  const t = item.timeline;
  if (t.awarded_at && t.awarded_at <= day) return "awarded";
  if (t.tender_published && t.tender_published <= day) return "tender";
  if (t.signal_public && t.signal_public <= day) return "signal";
  if (t.predicted_at && t.predicted_at <= day) return "predicted";
  return dates(item).some(Boolean) ? "hidden" : "predicted";
}

/** The highest state of the items in a room. */
export function roomState(items: TwinItem[], day: string): ItemState {
  let best: ItemState = "hidden";
  for (const i of items) {
    const s = itemState(i, day);
    if (RANK[s] > RANK[best]) best = s;
  }
  return best;
}

/** Replay range: from the first dated fact to the last one. */
export function dateRange(items: TwinItem[], events: TwinEvent[]): [string, string] {
  const all = [...events.map((e) => e.date), ...items.flatMap((i) => dates(i))].filter((d): d is string => !!d).sort();
  const today = new Date().toISOString().slice(0, 10);
  return [all[0] ?? today, all[all.length - 1] ?? today];
}

export const dayToMs = (d: string) => Date.parse(`${d}T00:00:00Z`);
export const msToDay = (ms: number) => new Date(ms).toISOString().slice(0, 10);

/** Area centroid of a polygon (normalized plan units). */
export function centroid(poly: number[][]): Point {
  let a = 0;
  let cx = 0;
  let cy = 0;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [x0, y0] = poly[j] as [number, number];
    const [x1, y1] = poly[i] as [number, number];
    const f = x0 * y1 - x1 * y0;
    a += f;
    cx += (x0 + x1) * f;
    cy += (y0 + y1) * f;
  }
  if (Math.abs(a) < 1e-12) {
    const n = poly.length || 1;
    return [poly.reduce((s, p) => s + p[0]!, 0) / n, poly.reduce((s, p) => s + p[1]!, 0) / n];
  }
  return [cx / (3 * a), cy / (3 * a)];
}

export const bounds = (poly: number[][]) => {
  const xs = poly.map((p) => p[0]!);
  const ys = poly.map((p) => p[1]!);
  return { x0: Math.min(...xs), y0: Math.min(...ys), x1: Math.max(...xs), y1: Math.max(...ys) };
};

/**
 * Plan places for n items in a room: a grid over the inset bounds that follows the room's aspect.
 * `aspect` is the world width/height ratio of one plan unit, so a long wing gets a row.
 */
export function placeItems(poly: number[][], n: number, aspect = 1): Point[] {
  if (n === 0) return [];
  const b = bounds(poly);
  const w = (b.x1 - b.x0) * aspect;
  const h = b.y1 - b.y0;
  const cols = Math.max(1, Math.min(n, Math.ceil(Math.sqrt((n * w) / Math.max(h, 1e-9)))));
  const rows = Math.ceil(n / cols);
  const c = centroid(poly);
  const ring = poly.map((p) => [p[0]!, p[1]!] as const);
  const inset = 0.18;
  const out: Point[] = [];
  for (let i = 0; i < n; i++) {
    const u = b.x0 + (b.x1 - b.x0) * (inset + ((1 - 2 * inset) * ((i % cols) + 0.5)) / cols);
    const v = b.y0 + (b.y1 - b.y0) * (inset + ((1 - 2 * inset) * (Math.floor(i / cols) + 0.5)) / rows);
    out.push(inside(ring, [u, v]) ? [u, v] : c);
  }
  return out;
}

/** The smallest room on a floor that holds a plan point (Stoa studio rule: the smallest box wins). */
export function roomAt(rooms: TwinRoom[], floor: number, at: Point): TwinRoom | null {
  let best: TwinRoom | null = null;
  let bestArea = Infinity;
  for (const r of rooms) {
    if (r.floor !== floor) continue;
    const b = bounds(r.polygon);
    if (at[0] < b.x0 || at[0] > b.x1 || at[1] < b.y0 || at[1] > b.y1) continue;
    const area = (b.x1 - b.x0) * (b.y1 - b.y0);
    if (area < bestArea && inside(r.polygon.map((p) => [p[0]!, p[1]!] as const), at)) {
      best = r;
      bestArea = area;
    }
  }
  return best;
}

/** Wall cells from the walls layer, merged into boxes: runs per row, joined down while they match. */
export function wallBoxes(alpha: (i: number) => number, gw: number, gh: number, threshold = 100) {
  const grid = new Uint8Array(gw * gh);
  for (let i = 0; i < gw * gh; i++) grid[i] = alpha(i) > threshold ? 1 : 0;
  const done: [number, number, number, number][] = [];
  let open = new Map<string, [number, number, number, number]>();
  for (let y = 0; y < gh; y++) {
    const next = new Map<string, [number, number, number, number]>();
    for (let x = 0; x < gw; ) {
      if (!grid[y * gw + x]) {
        x++;
        continue;
      }
      const x0 = x;
      while (x < gw && grid[y * gw + x]) x++;
      const key = `${x0},${x}`;
      const box = open.get(key);
      if (box) {
        box[3] = y + 1;
        open.delete(key);
        next.set(key, box);
      } else next.set(key, [x0, y, x, y + 1]);
    }
    for (const b of open.values()) done.push(b);
    open = next;
  }
  for (const b of open.values()) done.push(b);
  return { grid, boxes: done };
}
