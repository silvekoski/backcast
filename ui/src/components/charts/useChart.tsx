import { useEffect, useRef, useState, type ReactNode } from "react";

/** Measured container width, so SVG text stays at real pixel size at 390px and on desktop. */
export function useWidth<T extends HTMLElement>(fallback = 600) {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(fallback);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => e && setWidth(Math.max(200, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, width] as const;
}

export interface TipState {
  x: number;
  y: number;
  content: ReactNode;
}

export function useTip() {
  const [tip, setTip] = useState<TipState | null>(null);
  return { tip, show: (x: number, y: number, content: ReactNode) => setTip({ x, y, content }), hide: () => setTip(null) };
}

/** One floating readout per chart; parent must be `relative`. Clamped inside the chart width. */
export function Tooltip({ tip, width }: { tip: TipState | null; width: number }) {
  if (!tip) return null;
  const left = Math.min(Math.max(tip.x, 70), width - 70);
  return (
    <div
      role="status"
      className="pointer-events-none absolute z-10 min-w-28 -translate-x-1/2 -translate-y-full rounded-lg border bg-card px-2.5 py-1.5 text-xs shadow-md"
      style={{ left, top: Math.max(tip.y - 8, 0) }}
    >
      {tip.content}
    </div>
  );
}

/** Tooltip row: short line key in series color, value strong, label after. */
export function TipRow({ color, value, label }: { color?: string; value: string; label: string }) {
  return (
    <div className="flex items-center gap-1.5 whitespace-nowrap">
      {color && <span className="inline-block h-0.5 w-3 rounded" style={{ background: color }} />}
      <strong className="tabular-nums font-semibold">{value}</strong>
      <span className="text-muted-foreground">{label}</span>
    </div>
  );
}
