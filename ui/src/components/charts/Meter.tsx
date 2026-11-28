import { fmtNum, fmtPct } from "./format";

export interface MeterProps {
  label: string;
  value: number;
  cap: number;
  /** Share of cap where the bar turns warn / bad. Defaults 0.8 / 1. */
  warnAt?: number;
  badAt?: number;
  format?: (n: number) => string;
}

/** Value vs cap. Status color always ships with a text label, never color alone. */
export function Meter({ label, value, cap, warnAt = 0.8, badAt = 1, format = fmtNum }: MeterProps) {
  const ratio = cap > 0 ? value / cap : 0;
  const status = ratio >= badAt ? "bad" : ratio >= warnAt ? "warn" : "good";
  const statusText = { good: "OK", warn: "Near cap", bad: "At cap" }[status];
  return (
    <div>
      <div className="flex items-baseline justify-between gap-2 text-sm">
        <span className="truncate">{label}</span>
        <span className="shrink-0 tabular-nums">
          <strong className="font-semibold">{format(value)}</strong>
          <span className="text-muted-foreground"> / {format(cap)}</span>
        </span>
      </div>
      <div
        role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={cap} aria-valuenow={value}
        aria-valuetext={`${format(value)} of ${format(cap)}, ${statusText}`}
        className="relative mt-1 h-2 rounded-full bg-muted"
      >
        <div
          className="h-full rounded-full motion-safe:transition-[width] motion-safe:duration-500"
          style={{ width: `${Math.min(100, ratio * 100)}%`, background: `var(--${status === "good" ? "chart" : status})` }}
        />
        {warnAt < 1 && <span aria-hidden className="absolute top-[-2px] h-3 w-px bg-muted-foreground/50" style={{ left: `${warnAt * 100}%` }} />}
      </div>
      <div className="mt-0.5 flex justify-between text-[11px] text-muted-foreground">
        <span className="tabular-nums">{fmtPct(ratio)}</span>
        {status !== "good" && <span style={{ color: `var(--${status})` }}>{status === "bad" ? "● " : "▲ "}{statusText}</span>}
      </div>
    </div>
  );
}
