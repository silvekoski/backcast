import { useState } from "react";
import { fmtCompact, fmtDate, fmtNum, niceTicks } from "./format";
import { Legend } from "./Legend";
import { TOKENS, type Series } from "./palette";
import { TipRow, Tooltip, useWidth } from "./useChart";

export interface LinePoint {
  /** ISO date (YYYY-MM-DD or full timestamp). Points are evenly spaced in the given order. */
  date: string;
  values: Record<string, number>;
}

export interface LineChartProps {
  data: LinePoint[];
  series: Series[];
  height?: number;
  format?: (n: number) => string;
  ariaLabel: string;
  /** x-axis and tooltip date text (default: short date) */
  dateFormat?: (d: string) => string;
  /** Visually hidden table for screen readers; also toggled visible by "Show table". Default true. */
  table?: boolean;
}

export function LineChart({ data, series, height = 220, format = fmtNum, ariaLabel, table = true, dateFormat = fmtDate }: LineChartProps) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const [showTable, setShowTable] = useState(false);
  const padL = 36, padR = 8, padT = 12, padB = 24;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;
  const max = Math.max(0, ...data.flatMap((d) => series.map((s) => d.values[s.key] ?? 0)));
  const ticks = niceTicks(max);
  const top = ticks[ticks.length - 1]!;
  const n = data.length;
  const x = (i: number) => padL + (n <= 1 ? plotW / 2 : (i / (n - 1)) * plotW);
  const y = (v: number) => padT + plotH - (v / top) * plotH;
  const labelEvery = Math.max(1, Math.ceil((n * 56) / plotW));
  const last = n - 1;

  const pick = (clientX: number, el: SVGSVGElement) => {
    const r = el.getBoundingClientRect();
    const px = ((clientX - r.left) / r.width) * width;
    setHover(Math.max(0, Math.min(last, Math.round(((px - padL) / plotW) * (n - 1)))));
  };

  const hp = hover !== null ? data[hover] : undefined;
  return (
    <figure ref={ref} className="relative m-0 w-full">
      <svg
        role="img" aria-label={ariaLabel} viewBox={`0 0 ${width} ${height}`} width="100%" height={height}
        className="block touch-pan-y overflow-visible" tabIndex={0}
        onPointerMove={(e) => n && pick(e.clientX, e.currentTarget)}
        onPointerLeave={() => setHover(null)}
        onBlur={() => setHover(null)}
        onKeyDown={(e) => {
          if (!n) return;
          if (e.key === "ArrowRight") setHover((h) => Math.min(last, (h ?? -1) + 1));
          if (e.key === "ArrowLeft") setHover((h) => Math.max(0, (h ?? n) - 1));
        }}
      >
        {ticks.map((t) => (
          <g key={t}>
            <line x1={padL} x2={width - padR} y1={y(t)} y2={y(t)} stroke={TOKENS.border} strokeDasharray={t ? "2 3" : undefined} />
            <text x={padL - 6} y={y(t) + 4} textAnchor="end" fontSize={11} fill={TOKENS.mutedFg} className="tabular-nums">{fmtCompact(t)}</text>
          </g>
        ))}
        {data.map((d, i) =>
          i % labelEvery === 0 ? (
            <text key={d.date} x={x(i)} y={height - 6} textAnchor={i === 0 ? "start" : "middle"} fontSize={11} fill={TOKENS.mutedFg}>{dateFormat(d.date)}</text>
          ) : null,
        )}
        {series.map((s) => (
          <path
            key={s.key} fill="none" stroke={s.color} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round"
            d={data.map((d, i) => `${i ? "L" : "M"}${x(i)},${y(d.values[s.key] ?? 0)}`).join("")}
          />
        ))}
        {/* direct end labels for <= 4 series; identity is never color-alone */}
        {series.length > 1 && series.length <= 4 && n > 0 && width >= 480 &&
          series.map((s) => (
            <text key={s.key} x={x(last) - 4} y={y(data[last]!.values[s.key] ?? 0) - 6} textAnchor="end" fontSize={11} fill={TOKENS.mutedFg}>{s.label}</text>
          ))}
        {hp && hover !== null && (
          <g>
            <line x1={x(hover)} x2={x(hover)} y1={padT} y2={padT + plotH} stroke={TOKENS.mutedFg} strokeOpacity={0.5} />
            {series.map((s) => (
              <circle key={s.key} cx={x(hover)} cy={y(hp.values[s.key] ?? 0)} r={4} fill={s.color} stroke={TOKENS.surface} strokeWidth={2} />
            ))}
          </g>
        )}
      </svg>
      <Tooltip
        width={width}
        tip={hp && hover !== null ? {
          x: x(hover), y: padT,
          content: (
            <>
              <div className="mb-0.5 text-muted-foreground">{dateFormat(hp.date)}</div>
              {series.map((s) => <TipRow key={s.key} color={s.color} value={format(hp.values[s.key] ?? 0)} label={s.label} />)}
            </>
          ),
        } : null}
      />
      <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
        <Legend series={series} />
        {table && (
          <button type="button" className="text-xs text-muted-foreground underline-offset-2 hover:underline" aria-expanded={showTable} onClick={() => setShowTable((v) => !v)}>
            {showTable ? "Hide table" : "Show table"}
          </button>
        )}
      </div>
      {table && (
        <div className={showTable ? "mt-2 max-h-64 overflow-auto rounded-lg border" : "sr-only"}>
          <table className="w-full text-xs tabular-nums">
            <caption className="sr-only">{ariaLabel}</caption>
            <thead className="bg-muted text-muted-foreground">
              <tr>
                <th scope="col" className="px-2 py-1 text-left font-medium">Date</th>
                {series.map((s) => <th key={s.key} scope="col" className="px-2 py-1 text-right font-medium">{s.label}</th>)}
              </tr>
            </thead>
            <tbody>
              {data.map((d) => (
                <tr key={d.date} className="border-t">
                  <th scope="row" className="px-2 py-1 text-left font-normal">{dateFormat(d.date)}</th>
                  {series.map((s) => <td key={s.key} className="px-2 py-1 text-right">{format(d.values[s.key] ?? 0)}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </figure>
  );
}
