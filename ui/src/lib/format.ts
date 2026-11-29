import { fmtNum, fmtPct } from "@/components/charts";

const dateLong = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

export const NA = "n/a";
export const pct = (n: number | null | undefined) => (n == null ? NA : fmtPct(n));
// Medians of an even count end in .5: show them as the reports and the deck do, not rounded.
export const days = (n: number | null | undefined) => (n == null ? NA : `${fmtNum(n)} days`);
export const num = (n: number | null | undefined) => (n == null ? NA : fmtNum(n));
export const usd = (n: number | null | undefined) => {
  if (n == null) return NA;
  const d = n !== 0 && Math.abs(n) < 0.01 ? 4 : 2; // sub-cent costs per signal need more digits
  return `$${n.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d })}`;
};
export const eur = (n: number | null | undefined) => (n == null ? NA : `EUR ${Math.round(n).toLocaleString("en-US")}`);
export const date = (d: string | null | undefined) => {
  if (!d) return NA;
  // Format the date part as written: a timestamp without an offset would shift by a day in UTC.
  const t = new Date(/^\d{4}-\d{2}-\d{2}/.test(d) ? d.slice(0, 10) : d);
  return Number.isNaN(t.getTime()) ? d : dateLong.format(t);
};
const ACRONYM: Record<string, string> = { ult: "ULT", rf: "RF", av: "AV", it: "IT", xray: "X-ray" };
/** "papers_grants" -> "Papers grants", "ult_freezer" -> "ULT freezer" */
export const human = (s: string) => {
  if (!s) return s;
  const t = s.split("_").map((w) => ACRONYM[w] ?? w).join(" ");
  return t[0]!.toUpperCase() + t.slice(1);
};
/** Whole days from a to b (ISO dates). */
export const daysBetween = (a: string, b: string) => Math.round((Date.parse(b) - Date.parse(a)) / 86_400_000);
/** Export text for display: ISO dates as dates, no spec or workstream references. Never use it on quotes. */
// shortcut: the backtest and desk code still writes these references into the exports, drop the two removals when it stops.
export const prose = (s: string) =>
  s
    .replace(/\s*\(spec [\d.]+\)/gi, "")
    .replace(/\bws\d+ /g, "")
    .replace(/\b\d{4}-\d{2}-\d{2}\b/g, (d) => date(d));
/** Public page of a notice reference. Only TED references map to a URL: a Hilma URL needs the procedure id. */
export const noticeUrl = (ref: string) => {
  const m = /^ted:[A-Z]{2}:(\d+-\d{4})$/.exec(ref);
  return m ? `https://ted.europa.eu/en/notice/-/detail/${m[1]}` : null;
};
/** A title as exported, with an ellipsis where the export cut it. */
// shortcut: the connectors cut titles at 200 characters with no mark, so a title of exactly 200 is taken as cut. Drop this when the export marks the cut.
export const clipped = (s: string) => (s.length === 200 ? `${s.trimEnd()}…` : s);
/** "1 signal", "2 signals" */
export const plural = (n: number, word: string) => `${fmtNum(n)} ${word}${n === 1 ? "" : "s"}`;
