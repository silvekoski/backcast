import { fmtNum, fmtPct } from "./format";

export interface FunnelChartStep {
  label: string;
  value: number;
}

export interface FunnelChartProps {
  steps: FunnelChartStep[];
  ariaLabel: string;
  color?: string;
}

/** Tapered funnel: each step is a centered trapezoid, width proportional to its count, with a conversion pill between steps. */
export function FunnelChart({ steps, ariaLabel, color = "var(--chart)" }: FunnelChartProps) {
  // Scale to the largest step, so a stage that grows (a different unit) cannot overflow the chart.
  const top = Math.max(1, ...steps.map((s) => s.value));
  // Keep a minimum width so labels stay readable at the narrow end.
  const w = (v: number) => 48 + (v / top) * 52;
  return (
    <ol className="m-0 flex list-none flex-col items-center p-0" aria-label={ariaLabel}>
      {steps.map((s, i) => {
        const prev = steps[i - 1];
        // A pill only for a real narrowing step: no pill after an empty stage or where the unit changes and the count grows.
        const conv = prev && prev.value > 0 && s.value <= prev.value ? s.value / prev.value : null;
        const next = steps[i + 1];
        const topW = w(s.value);
        const botW = next ? w(next.value) : topW * 0.92;
        const inset = ((1 - botW / topW) / 2) * 100;
        return (
          <li key={s.label} className="flex w-full flex-col items-center">
            {conv !== null && (
              <span
                className="z-10 -my-1.5 rounded-full border border-border bg-background px-2 py-0.5 text-[11px] font-semibold tabular-nums shadow-sm"
                aria-label={`${fmtPct(conv)} conversion from ${prev!.label}`}
              >
                {fmtPct(conv)}
              </span>
            )}
            <div
              className="flex h-10 items-center justify-center gap-2 px-3 text-white motion-safe:transition-[width] motion-safe:duration-500"
              style={{
                width: `${topW}%`,
                background: color,
                opacity: 1 - i * (0.45 / Math.max(1, steps.length - 1)),
                clipPath: `polygon(0 0, 100% 0, ${100 - inset}% 100%, ${inset}% 100%)`,
              }}
            >
              <span className="truncate text-xs font-medium">{s.label}</span>
              <strong className="shrink-0 text-base font-semibold tabular-nums">{fmtNum(s.value)}</strong>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
