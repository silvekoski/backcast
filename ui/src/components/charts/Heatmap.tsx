import { fmtNum } from "./format";
import { TOKENS } from "./palette";
import { TipRow, Tooltip, useTip, useWidth } from "./useChart";

export interface HeatmapProps {
  /** values[weekday][hour]; weekday 0 = Monday. Missing cells count as 0. */
  values: number[][];
  ariaLabel: string;
  format?: (n: number) => string;
  /** Unit name for the tooltip, e.g. "replies". */
  unit?: string;
}

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

/** Weekday x hour grid; one hue (--chart) with opacity for magnitude, zero cells in muted gray. */
export function Heatmap({ values, ariaLabel, format = fmtNum, unit = "" }: HeatmapProps) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const { tip, show, hide } = useTip();
  const max = Math.max(1, ...values.flat());
  const padL = 32, padT = 4, padB = 18, gap = 2;
  const cell = Math.max(8, (width - padL) / 24 - gap);
  const h = padT + 7 * (cell + gap) + padB;
  const sum = values.flat().reduce((a, b) => a + b, 0);
  return (
    <figure ref={ref} className="relative m-0 w-full">
      <svg role="img" aria-label={`${ariaLabel}. Total ${format(sum)}${unit ? ` ${unit}` : ""}.`} viewBox={`0 0 ${width} ${h}`} width="100%" height={h} className="block">
        {DAYS.map((day, d) => (
          <g key={day}>
            <text x={padL - 6} y={padT + d * (cell + gap) + cell / 2 + 4} textAnchor="end" fontSize={11} fill={TOKENS.mutedFg}>{day}</text>
            {Array.from({ length: 24 }, (_, hr) => {
              const v = values[d]?.[hr] ?? 0;
              const cx = padL + hr * (cell + gap);
              const cy = padT + d * (cell + gap);
              const label = `${day} ${String(hr).padStart(2, "0")}:00`;
              return (
                <rect
                  key={hr} x={cx} y={cy} width={cell} height={cell} rx={2}
                  fill={v ? TOKENS.chart : TOKENS.muted} fillOpacity={v ? 0.15 + 0.85 * (v / max) : 1}
                  tabIndex={v ? 0 : -1} aria-label={`${label}: ${format(v)} ${unit}`}
                  onPointerMove={() => show(cx + cell / 2, cy, <TipRow value={format(v)} label={unit ? `${unit}, ${label}` : label} />)}
                  onFocus={() => show(cx + cell / 2, cy, <TipRow value={format(v)} label={unit ? `${unit}, ${label}` : label} />)}
                  onPointerLeave={hide} onBlur={hide}
                />
              );
            })}
          </g>
        ))}
        {[0, 6, 12, 18].map((hr) => (
          <text key={hr} x={padL + hr * (cell + gap)} y={h - 4} fontSize={11} fill={TOKENS.mutedFg}>{String(hr).padStart(2, "0")}</text>
        ))}
      </svg>
      <Tooltip tip={tip} width={width} />
      <div className="mt-2 flex items-center gap-1.5 text-xs text-muted-foreground" aria-hidden>
        <span>0</span>
        <span className="h-2 w-20 rounded-sm" style={{ background: "linear-gradient(to right, color-mix(in oklch, var(--chart) 15%, transparent), var(--chart))" }} />
        <span className="tabular-nums">{format(max)}</span>
      </div>
    </figure>
  );
}
