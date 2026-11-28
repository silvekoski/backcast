import { fmtNum, fmtPct } from "./format";
import { Legend } from "./Legend";
import { TOKENS, type Series } from "./palette";
import type { BarDatum } from "./BarChart";
import { TipRow, Tooltip, useTip, useWidth } from "./useChart";

export interface StackedBarProps {
  /** One horizontal bar per row, segments in series order. */
  data: BarDatum[];
  series: Series[];
  /** Scale every row to 100% (shares) instead of absolute totals. */
  normalize?: boolean;
  format?: (n: number) => string;
  ariaLabel: string;
}

const GAP = 2;

export function StackedBar({ data, series, normalize = false, format = fmtNum, ariaLabel }: StackedBarProps) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const { tip, show, hide } = useTip();
  const totals = data.map((d) => series.reduce((a, s) => a + (d.values[s.key] ?? 0), 0));
  const maxTotal = Math.max(1, ...totals);
  const labelW = Math.min(140, width * 0.35);
  const plotW = width - labelW - 52;
  const barH = 18, rowH = 30;
  const h = data.length * rowH;
  return (
    <figure ref={ref} className="relative m-0 w-full">
      <svg role="img" aria-label={ariaLabel} viewBox={`0 0 ${width} ${h}`} width="100%" height={h} className="block">
        {data.map((d, i) => {
          const total = totals[i]!;
          const scale = plotW / (normalize ? total || 1 : maxTotal);
          let x = labelW;
          const y = i * rowH + (rowH - barH) / 2;
          return (
            <g key={d.label}>
              <text x={labelW - 8} y={y + barH / 2 + 4} textAnchor="end" fontSize={12} fill={TOKENS.fg}>
                {d.label.length > 20 ? `${d.label.slice(0, 19)}…` : d.label}
              </text>
              {series.map((s) => {
                const v = d.values[s.key] ?? 0;
                if (v <= 0) return null;
                const w = Math.max(1, v * scale - GAP);
                const sx = x;
                x += v * scale;
                const text = `${format(v)} (${fmtPct(total ? v / total : 0)})`;
                return (
                  <rect
                    key={s.key} x={sx} y={y} width={w} height={barH} rx={2} fill={s.color} tabIndex={0}
                    aria-label={`${d.label}, ${s.label}: ${text}`}
                    onPointerMove={() => show(sx + w / 2, y, <TipRow color={s.color} value={text} label={`${s.label}, ${d.label}`} />)}
                    onFocus={() => show(sx + w / 2, y, <TipRow color={s.color} value={text} label={`${s.label}, ${d.label}`} />)}
                    onPointerLeave={hide} onBlur={hide}
                  />
                );
              })}
              <text x={x + 4} y={y + barH / 2 + 4} fontSize={11} fill={TOKENS.mutedFg} className="tabular-nums">
                {normalize ? "" : format(total)}
              </text>
            </g>
          );
        })}
      </svg>
      <Tooltip tip={tip} width={width} />
      <Legend series={series} className="mt-2" />
    </figure>
  );
}
