import { fmtNum, fmtPct } from "./format";
import { Sparkline } from "./Sparkline";

export interface KpiTileProps {
  label: string;
  value: number;
  /** Same metric for the previous period; omit to hide the delta. */
  previous?: number;
  format?: (n: number) => string;
  /** True when a drop is good (e.g. bounces, spend). */
  lowerIsBetter?: boolean;
  spark?: number[];
  hint?: string;
}

export function KpiTile({ label, value, previous, format = fmtNum, lowerIsBetter = false, spark, hint }: KpiTileProps) {
  const delta = previous === undefined ? null : value - previous;
  const good = delta !== null && delta !== 0 && (delta > 0) !== lowerIsBetter;
  const tone = delta === null || delta === 0 ? "text-muted-foreground" : good ? "text-good" : "text-bad";
  const rel = previous ? delta! / Math.abs(previous) : null;
  return (
    <div className="rounded-2xl border bg-card p-4 shadow-[0_1px_2px_rgb(16_24_40/0.05)]">
      <div className="text-xs text-muted-foreground">{label}</div>
      <div className="mt-1 flex items-end justify-between gap-2">
        <div className="text-2xl font-semibold tabular-nums tracking-tight">{format(value)}</div>
        {spark && <div className="w-20 shrink"><Sparkline values={spark} ariaLabel={`${label} trend`} /></div>}
      </div>
      {delta !== null && (
        <div className={`mt-1 text-xs tabular-nums ${tone}`}>
          <span aria-hidden>{delta > 0 ? "▲" : delta < 0 ? "▼" : "-"} </span>
          {delta > 0 ? "+" : ""}{format(delta)}
          {rel !== null && ` (${delta > 0 ? "+" : ""}${fmtPct(rel)})`}
          <span className="text-muted-foreground"> vs previous</span>
        </div>
      )}
      {hint && <div className="mt-1 text-xs text-muted-foreground">{hint}</div>}
    </div>
  );
}
