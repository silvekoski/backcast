const num = new Intl.NumberFormat();
const compact = new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 });
const pct = new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 1 });
const dateShort = new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" });

export const fmtNum = (n: number) => num.format(n);
export const fmtCompact = (n: number) => (Math.abs(n) < 10_000 ? num.format(n) : compact.format(n));
export const fmtPct = (ratio: number) => pct.format(ratio);
export const fmtDate = (d: string | Date) => dateShort.format(typeof d === "string" ? new Date(d) : d);

/** Round a max up to a 1/2/5 step so axis ticks land on readable numbers. */
export function niceTicks(max: number, count = 4): number[] {
  if (!(max > 0)) return [0, 1];
  const raw = max / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = ([1, 2, 5, 10].find((m) => m * mag >= raw) ?? 10) * mag;
  const ticks: number[] = [];
  for (let v = 0; v <= max + step * 0.001; v += step) ticks.push(v);
  if (ticks[ticks.length - 1]! < max) ticks.push(ticks.length * step);
  return ticks;
}
