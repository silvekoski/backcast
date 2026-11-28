import { fmtNum, fmtPct } from "@/components/charts";

const dateLong = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

export const NA = "n/a";
export const pct = (n: number | null | undefined) => (n == null ? NA : fmtPct(n));
export const days = (n: number | null | undefined) => (n == null ? NA : `${fmtNum(Math.round(n))} days`);
export const num = (n: number | null | undefined) => (n == null ? NA : fmtNum(n));
export const usd = (n: number | null | undefined) => {
  if (n == null) return NA;
  const d = n !== 0 && Math.abs(n) < 0.01 ? 4 : 2; // sub-cent costs per signal need more digits
  return `$${n.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d })}`;
};
export const eur = (n: number | null | undefined) => (n == null ? NA : `EUR ${Math.round(n).toLocaleString("en-US")}`);
export const date = (d: string | null | undefined) => {
  if (!d) return NA;
  const t = new Date(d);
  return Number.isNaN(t.getTime()) ? d : dateLong.format(t);
};
/** "papers_grants" -> "Papers grants" */
export const human = (s: string) => (s ? s[0]!.toUpperCase() + s.slice(1).replace(/_/g, " ") : s);
/** Whole days from a to b (ISO dates). */
export const daysBetween = (a: string, b: string) => Math.round((Date.parse(b) - Date.parse(a)) / 86_400_000);
