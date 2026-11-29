// Copied from refs/junction-2026/stoa-desk-studio/src/app/hud/homography.ts (MIT, (c) 2026 Pixel Point). See docs/decisions/ws5-twin.md.
// The map between the sheet and the screen. The browser places four marks of the sheet plane on the
// screen (CSS 3D). From the four pairs we solve the plane projection, so a pointer place gives a
// sheet place and a sheet place gives a screen place, for each tilt, turn, zoom and pan.
export type Point = readonly [number, number];

export type Matrix = readonly [number, number, number, number, number, number, number, number, number];

/** Solves the projection that takes each `from` point to its `to` point. Returns null when the points are degenerate. */
export const solve = (from: readonly Point[], to: readonly Point[]): Matrix | null => {
  if (from.length < 4 || to.length < 4) return null;
  const rows: number[][] = [];
  for (let index = 0; index < 4; index += 1) {
    const [x, y] = from[index]!;
    const [u, v] = to[index]!;
    rows.push([x, y, 1, 0, 0, 0, -u * x, -u * y, u]);
    rows.push([0, 0, 0, x, y, 1, -v * x, -v * y, v]);
  }
  for (let column = 0; column < 8; column += 1) {
    let best = column;
    for (let row = column + 1; row < 8; row += 1) {
      if (Math.abs(rows[row]![column]!) > Math.abs(rows[best]![column]!)) best = row;
    }
    if (Math.abs(rows[best]![column]!) < 1e-10) return null;
    [rows[column], rows[best]] = [rows[best]!, rows[column]!];
    const pivot = rows[column]!;
    for (let row = 0; row < 8; row += 1) {
      if (row === column) continue;
      const factor = rows[row]![column]! / pivot[column]!;
      if (factor === 0) continue;
      for (let at = column; at < 9; at += 1) rows[row]![at]! -= factor * pivot[at]!;
    }
  }
  const h = rows.map((row, index) => row[8]! / row[index]!);
  if (h.some((value) => !Number.isFinite(value))) return null;
  return [h[0]!, h[1]!, h[2]!, h[3]!, h[4]!, h[5]!, h[6]!, h[7]!, 1];
};

export const invert = (m: Matrix): Matrix | null => {
  const [a, b, c, d, e, f, g, h, i] = m;
  const det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g);
  if (Math.abs(det) < 1e-14) return null;
  return [
    (e * i - f * h) / det,
    (c * h - b * i) / det,
    (b * f - c * e) / det,
    (f * g - d * i) / det,
    (a * i - c * g) / det,
    (c * d - a * f) / det,
    (d * h - e * g) / det,
    (b * g - a * h) / det,
    (a * e - b * d) / det,
  ];
};

export const apply = (m: Matrix, point: Point): Point => {
  const w = m[6] * point[0] + m[7] * point[1] + m[8];
  return [(m[0] * point[0] + m[1] * point[1] + m[2]) / w, (m[3] * point[0] + m[4] * point[1] + m[5]) / w];
};

export const inside = (ring: readonly Point[], point: Point): boolean => {
  let hit = false;
  for (let index = 0, last = ring.length - 1; index < ring.length; last = index, index += 1) {
    const a = ring[index]!;
    const b = ring[last]!;
    if (a[1] > point[1] !== b[1] > point[1] && point[0] < ((b[0] - a[0]) * (point[1] - a[1])) / (b[1] - a[1]) + a[0]) {
      hit = !hit;
    }
  }
  return hit;
};
