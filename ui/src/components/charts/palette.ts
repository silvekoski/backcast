/* Categorical slots 1-4 of the dataviz reference palette, validated (light, adjacent pairs):
   CVD dE >= 9.1, normal-vision dE >= 22.9. Aqua and yellow sit below 3:1 on white, so every chart
   using them ships direct labels or a table view. */
export const SERIES = ["#2f74e0", "#8059e8", "#139a74", "#d0408c"] as const;

/** Theme tokens from index.css, as CSS var references for SVG fill/stroke. */
export const TOKENS = {
  chart: "var(--chart)",
  primary: "var(--primary)",
  good: "var(--good)",
  warn: "var(--warn)",
  bad: "var(--bad)",
  muted: "var(--muted)",
  mutedFg: "var(--muted-foreground)",
  border: "var(--border)",
  fg: "var(--foreground)",
  surface: "var(--card)",
} as const;

export interface Series {
  key: string;
  label: string;
  color: string;
}
