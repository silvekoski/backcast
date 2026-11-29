import { fmtCompact, fmtNum, niceTicks } from "./format";
import { Legend } from "./Legend";
import { TOKENS, type Series } from "./palette";
import { TipRow, Tooltip, useTip, useWidth } from "./useChart";

export interface BarDatum {
  label: string;
  values: Record<string, number>;
}

export interface BarChartProps {
  data: BarDatum[];
  /** One entry = simple bar chart; several = grouped bars (fixed slot order, legend shown). */
  series: Series[];
  orientation?: "vertical" | "horizontal";
  /** Plot height for vertical charts; horizontal height grows with rows. */
  height?: number;
  /** Print the value at each bar end (default on for <= 12 bars). */
  showValues?: boolean;
  format?: (n: number) => string;
  ariaLabel: string;
  /** Click or Enter on a vertical bar. */
  onSelect?: (d: BarDatum) => void;
}

const GAP = 2; // surface gap between adjacent bars

export function BarChart({ data, series, orientation = "vertical", height = 220, showValues, format = fmtNum, ariaLabel, onSelect }: BarChartProps) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const { tip, show, hide } = useTip();
  const max = Math.max(0, ...data.flatMap((d) => series.map((s) => d.values[s.key] ?? 0)));
  const ticks = niceTicks(max);
  const top = ticks[ticks.length - 1]!;
  const labels = showValues ?? data.length * series.length <= 12;
  const horizontal = orientation === "horizontal";

  if (horizontal) {
    // About 6.5 px per character of 12 px text: room for the longest label, up to 40% of the width.
    const labelW = Math.min(Math.max(0, ...data.map((d) => d.label.length)) * 6.5 + 12, width * 0.4);
    const maxChars = Math.max(4, Math.floor((labelW - 12) / 6.5));
    const barH = series.length > 1 ? 12 : 18;
    const rowH = series.length * (barH + GAP) + 12;
    const h = data.length * rowH + 8;
    const plotW = width - labelW - 44;
    const x = (v: number) => (v / top) * plotW;
    return (
      <figure ref={ref} className="relative m-0 w-full">
        <svg role="img" aria-label={ariaLabel} viewBox={`0 0 ${width} ${h}`} width="100%" height={h} className="block overflow-visible">
          {data.map((d, i) => (
            <g key={d.label} transform={`translate(0 ${i * rowH + 4})`}>
              <text x={labelW - 8} y={(rowH - 12) / 2 + 4} textAnchor="end" fontSize={12} fill={TOKENS.fg}>
                {d.label.length > maxChars ? `${d.label.slice(0, maxChars - 1)}…` : d.label}
                <title>{d.label}</title>
              </text>
              {series.map((s, j) => {
                const v = d.values[s.key] ?? 0;
                const y = j * (barH + GAP);
                const w = Math.max(v > 0 ? 2 : 0, x(v));
                return (
                  <g key={s.key}>
                    <path d={roundedEnd(labelW, y, w, barH, "right")} fill={s.color} className="motion-safe:transition-all" />
                    {labels && (
                      <text x={labelW + w + 4} y={y + barH / 2 + 4} fontSize={11} fill={TOKENS.mutedFg} className="tabular-nums">
                        {format(v)}
                      </text>
                    )}
                    <rect
                      x={labelW} y={y - 1} width={plotW} height={barH + GAP} fill="transparent" tabIndex={0}
                      aria-label={`${d.label}, ${s.label}: ${format(v)}`}
                      onPointerMove={() => show(labelW + w, i * rowH + y, <TipRow color={s.color} value={format(v)} label={series.length > 1 ? `${s.label}, ${d.label}` : d.label} />)}
                      onFocus={() => show(labelW + w, i * rowH + y, <TipRow color={s.color} value={format(v)} label={`${s.label}, ${d.label}`} />)}
                      onPointerLeave={hide} onBlur={hide}
                    />
                  </g>
                );
              })}
            </g>
          ))}
          <line x1={labelW} x2={labelW} y1={0} y2={h} stroke={TOKENS.border} />
        </svg>
        <Tooltip tip={tip} width={width} />
        <Legend series={series} className="mt-2" />
      </figure>
    );
  }

  const padL = 36, padB = 24, padT = 14;
  const plotW = width - padL - 4;
  const plotH = height - padB - padT;
  const groupW = plotW / Math.max(1, data.length);
  const barW = Math.max(3, Math.min(32, (groupW * 0.7) / series.length - GAP));
  const y = (v: number) => padT + plotH - (v / top) * plotH;
  const every = Math.ceil((data.length * 48) / plotW); // thin x labels so they never collide
  return (
    <figure ref={ref} className="relative m-0 w-full">
      <svg role="img" aria-label={ariaLabel} viewBox={`0 0 ${width} ${height}`} width="100%" height={height} className="block overflow-visible">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={padL} x2={width} y1={y(t)} y2={y(t)} stroke={TOKENS.border} strokeDasharray={t ? "2 3" : undefined} />
            <text x={padL - 6} y={y(t) + 4} textAnchor="end" fontSize={11} fill={TOKENS.mutedFg} className="tabular-nums">{fmtCompact(t)}</text>
          </g>
        ))}
        {data.map((d, i) => {
          const gx = padL + i * groupW + (groupW - series.length * (barW + GAP)) / 2;
          return (
            <g key={d.label}>
              {series.map((s, j) => {
                const v = d.values[s.key] ?? 0;
                const bx = gx + j * (barW + GAP);
                const bh = Math.max(v > 0 ? 2 : 0, padT + plotH - y(v));
                return (
                  <g key={s.key}>
                    <path d={roundedEnd(bx, padT + plotH - bh, barW, bh, "top")} fill={s.color} className="motion-safe:transition-all" />
                    {labels && (
                      <text x={bx + barW / 2} y={padT + plotH - bh - 4} textAnchor="middle" fontSize={11} fill={TOKENS.mutedFg} className="tabular-nums">{fmtCompact(v)}</text>
                    )}
                    <rect
                      x={bx - GAP / 2} y={padT} width={barW + GAP} height={plotH} fill="transparent" tabIndex={0}
                      aria-label={`${d.label}, ${s.label}: ${format(v)}`}
                      role={onSelect ? "button" : undefined}
                      className={onSelect ? "cursor-pointer" : undefined}
                      onClick={onSelect && (() => onSelect(d))}
                      onKeyDown={onSelect && ((e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onSelect(d)))}
                      onPointerMove={() => show(bx + barW / 2, padT + plotH - bh, <TipRow color={s.color} value={format(v)} label={series.length > 1 ? `${s.label}, ${d.label}` : d.label} />)}
                      onFocus={() => show(bx + barW / 2, padT + plotH - bh, <TipRow color={s.color} value={format(v)} label={`${s.label}, ${d.label}`} />)}
                      onPointerLeave={hide} onBlur={hide}
                    />
                  </g>
                );
              })}
              {i % every === 0 && (
                <text x={padL + i * groupW + groupW / 2} y={height - 6} textAnchor="middle" fontSize={11} fill={TOKENS.mutedFg}>
                  {d.label.length > 10 ? `${d.label.slice(0, 9)}…` : d.label}
                </text>
              )}
            </g>
          );
        })}
      </svg>
      <Tooltip tip={tip} width={width} />
      <Legend series={series} className="mt-2" />
    </figure>
  );
}

/** Bar path with a 4px rounded data end, square at the baseline. */
export function roundedEnd(x: number, y: number, w: number, h: number, end: "top" | "right"): string {
  if (w <= 0 || h <= 0) return "";
  if (end === "top") {
    const r = Math.min(4, w / 2, h);
    return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`;
  }
  const r = Math.min(4, h / 2, w);
  return `M${x},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h - r}Q${x + w},${y + h} ${x + w - r},${y + h}H${x}Z`;
}
