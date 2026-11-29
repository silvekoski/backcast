import { useLayoutEffect, useState, type ReactNode } from "react";

/** A fixed-size artboard, scaled to fit the window and centered. At the artboard size the scale is exactly 1. */
export function Fit({ w, h, children }: { w: number; h: number; children: ReactNode }) {
  const [s, setS] = useState(1);
  useLayoutEffect(() => {
    const on = () => setS(Math.min(window.innerWidth / w, window.innerHeight / h));
    on();
    window.addEventListener("resize", on);
    return () => window.removeEventListener("resize", on);
  }, [w, h]);
  return (
    <div className="bg-muted fixed inset-0 grid place-items-center overflow-hidden">
      <div style={{ width: w * s, height: h * s }}>
        <div style={{ width: w, height: h, transform: `scale(${s})`, transformOrigin: "0 0" }}>{children}</div>
      </div>
    </div>
  );
}
