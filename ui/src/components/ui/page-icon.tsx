import { asset } from "@/lib";

// 3D page icons in /public/icons, keyed by the first route segment.
const ICONS: Record<string, string> = {
  cases: "meetings",
  signals: "suggestions",
  playbooks: "pipeline",
  backtest: "analytics",
  funnel: "dashboard",
  buildings: "type-cvc",
  about: "answers",
};

/** Icon file for a route, e.g. "/signals/abc" -> "icons/suggestions.png"; null when the page has none. */
export function pageIconSrc(path: string): string | null {
  const name = ICONS[path.split(/[/?]/)[1] ?? ""];
  return name ? asset(`icons/${name}.png`) : null;
}

/** Decorative 3D icon for a route (the label next to it names the page). */
export function PageIcon({ to, className }: { to: string; className?: string }) {
  const src = pageIconSrc(to);
  return src ? <img src={src} alt="" aria-hidden width={128} height={128} draggable={false} className={`shrink-0 select-none ${className ?? ""}`} /> : null;
}
