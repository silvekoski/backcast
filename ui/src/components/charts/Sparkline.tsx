import { TOKENS } from "./palette";

export interface SparklineProps {
  values: number[];
  width?: number;
  height?: number;
  color?: string;
  ariaLabel?: string;
}

/** Tiny trend line, no axes; marks the last point. Decorative unless ariaLabel is given. */
export function Sparkline({ values, width = 96, height = 28, color = TOKENS.chart, ariaLabel }: SparklineProps) {
  if (values.length < 2) return null;
  const min = Math.min(...values), max = Math.max(...values);
  const span = max - min || 1;
  const x = (i: number) => 2 + (i / (values.length - 1)) * (width - 4);
  const y = (v: number) => height - 3 - ((v - min) / span) * (height - 6);
  const lastV = values[values.length - 1]!;
  return (
    <svg
      viewBox={`0 0 ${width} ${height}`} width="100%" height={height} style={{ maxWidth: width }} preserveAspectRatio="none"
      role={ariaLabel ? "img" : undefined} aria-label={ariaLabel} aria-hidden={ariaLabel ? undefined : true} className="block"
    >
      <path d={values.map((v, i) => `${i ? "L" : "M"}${x(i)},${y(v)}`).join("")} fill="none" stroke={color} strokeWidth={1.5} strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
      <circle cx={x(values.length - 1)} cy={y(lastV)} r={2.5} fill={color} />
    </svg>
  );
}
