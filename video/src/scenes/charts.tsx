// Video v2: animated statistics and credits. Every value comes from ui/public/data (the same files as the UI and the
// voice), and every element arrives on its spoken word through cue().
import React from "react";
import { AbsoluteFill, Img, staticFile, useCurrentFrame } from "remotion";
import { C, DISPLAY, MONO, Panel, TEXT, alpha, cue, inOut, lerp, prog } from "../kit";
import bt from "../../../ui/public/data/backtest.json";
import funnelJson from "../../../ui/public/data/funnel.json";
import chainsJson from "../../../ui/public/data/chains.json";

const base = Object.fromEntries(bt.baselines.map((b) => [b.baseline, b]));
const n = (v: number) => v.toLocaleString("en-US");
/** A number that counts up from 0 to `to` over 24 frames from `at`, with the decimals of `to`. */
const count = (f: number, at: number, to: number, dec = 0) => (to * prog(f, at, 24)).toFixed(dec);

/** A small stat tile: a large value and a label. */
const Stat: React.FC<{ at: number; value: string; label: string; note?: string; accent?: boolean; w?: number }> = ({ at, value, label, note, accent, w = 460 }) => {
  const f = useCurrentFrame();
  const t = prog(f, at, 16);
  return (
    <div style={{ width: w, opacity: t, transform: `translateY(${(1 - t) * 12}px)` }}>
      <Panel style={{ padding: "22px 30px", boxShadow: accent ? `0 0 0 4px ${alpha(C.accent, 0.12)}, 0 24px 60px -28px ${alpha(C.accent, 0.55)}` : undefined }}>
        <div style={{ fontFamily: DISPLAY, fontSize: 84, fontWeight: 500, lineHeight: 1, color: accent ? C.accent : C.text, letterSpacing: "-0.02em" }}>{value}</div>
        <div style={{ fontFamily: TEXT, fontSize: 26, color: C.text, marginTop: 10 }}>{label}</div>
        {note && <div style={{ fontFamily: MONO, fontSize: 17, color: C.sub, marginTop: 6 }}>{note}</div>}
      </Panel>
    </div>
  );
};

const Title: React.FC<{ at: number; title: string; sub: string; x?: number; y?: number }> = ({ at, title, sub, x = 130, y = 120 }) => {
  const f = useCurrentFrame();
  const t = prog(f, at, 16);
  return (
    <div style={{ position: "absolute", left: x, top: y, opacity: t }}>
      <div style={{ fontFamily: DISPLAY, fontSize: 46, fontWeight: 500, color: C.text }}>{title}</div>
      <div style={{ fontFamily: TEXT, fontSize: 22, color: C.sub, marginTop: 6 }}>{sub}</div>
    </div>
  );
};

// s13: lead time of each hit (backtest.json lead_days_hist, 55 values), 60-day bins, lines at 180 and 365 days.
export const LeadHistogram: React.FC = () => {
  const f = useCurrentFrame();
  const days = bt.lead_days_hist as number[];
  const BIN = 60, MAXD = 1020, X0 = 150, W = 1060, Y0 = 790, HH = 470;
  const counts = Array.from({ length: MAXD / BIN }, (_, i) => days.filter((d) => Math.floor(d / BIN) === i).length);
  const top = Math.max(...counts);
  const px = (d: number) => X0 + (d / MAXD) * W;
  const bars = cue("s13", "55", 0, 88), lines = cue("s13", "hits", 0, 113), med = cue("s13", "471", 0, 280);
  const vline = (d: number, at: number, label: string, color: string, strong = false) => {
    const t = prog(f, at, 16);
    return (
      <React.Fragment key={label}>
        <div style={{ position: "absolute", left: px(d) - (strong ? 2 : 1), top: Y0 - HH - 30 + (1 - t) * HH, width: strong ? 4 : 0, height: (HH + 30) * t,
          borderLeft: strong ? undefined : `3px dashed ${color}`, background: strong ? color : undefined }} />
        <div style={{ position: "absolute", left: px(d) + 10, top: Y0 - HH - 34, opacity: t, fontFamily: strong ? DISPLAY : TEXT, fontSize: strong ? 30 : 22,
          fontWeight: 500, color, whiteSpace: "nowrap" }}>{label}</div>
      </React.Fragment>
    );
  };
  return (
    <AbsoluteFill>
      <Title at={0} title="Lead time of each hit" sub="days from the first public signal to the tender · live playbooks, test period" />
      <div style={{ position: "absolute", left: X0, top: Y0, width: W, height: 2, background: C.line2 }} />
      {counts.map((c, i) => {
        const t = prog(f, bars + i * 2, 18);
        const h = (c / top) * HH * t;
        return <div key={i} style={{ position: "absolute", left: px(i * BIN) + 3, top: Y0 - h, width: (BIN / MAXD) * W - 6, height: h, borderRadius: "8px 8px 0 0",
          background: i * BIN + BIN <= 180 ? alpha(C.accent, 0.4) : C.accent }} />;
      })}
      {[0, 200, 400, 600, 800, 1000].map((d) => (
        <div key={d} style={{ position: "absolute", left: px(d) - 40, width: 80, top: Y0 + 12, textAlign: "center", fontFamily: MONO, fontSize: 20, color: C.sub, opacity: prog(f, 0, 16) }}>{d}</div>
      ))}
      <div style={{ position: "absolute", left: X0 + W - 200, width: 200, top: Y0 + 42, textAlign: "right", fontFamily: TEXT, fontSize: 20, color: C.sub }}>days before the tender</div>
      {vline(180, lines, "180 days", C.sub)}
      {vline(365, lines + 6, "1 year", C.sub)}
      {vline(bt.overall.median_lead_days, med, `median ${bt.overall.median_lead_days} days per hit`, C.text, true)}
      <div style={{ position: "absolute", left: 1330, top: 200, display: "flex", flexDirection: "column", gap: 26 }}>
        <Stat at={bars} value={count(f, bars, bt.overall.hits)} label="hits" note={`hit predictions · ${bt.overall.false_alarms} false alarms`} />
        <Stat at={cue("s13", "42", 0, 128)} value={count(f, cue("s13", "42", 0, 128), base.Backcast.tenders_covered)} label="distinct tenders" note="each hit is a real tender in its window" />
        <Stat at={cue("s13", "66", 0, 179)} value={`${count(f, cue("s13", "66", 0, 179), Math.round(bt.overall.precision * 100))}%`} label="precision" note={`${bt.overall.hits} hits / ${bt.overall.hits + bt.overall.false_alarms} closed windows`} accent />
      </div>
    </AbsoluteFill>
  );
};

// s14: median lead per tender (backtest.json baselines): Backcast 504.5, B1 152, B2 166. A panel over the R4 take.
export const TenderBars: React.FC = () => {
  const f = useCurrentFrame();
  const rows: [string, string, number, number, boolean][] = [
    ["Backcast", "live playbooks", base.Backcast.median_lead_days, cue("s14", "504.5", 0, 83), true],
    ["B1", "prior information notices", base.B1.median_lead_days, cue("s14", "152", 0, 215), false],
    ["B2", "contract clock", base.B2.median_lead_days, cue("s14", "166", 0, 304), false],
  ];
  const BW = 560, MAX = 600;
  const t0 = prog(f, cue("s14", "504.5", 0, 83) - 6, 14);
  return (
    <div style={{ position: "absolute", left: 1000, top: 250, width: 780, opacity: t0, transform: `translateY(${(1 - t0) * 12}px)` }}>
      <Panel style={{ padding: "28px 34px 30px", boxShadow: `0 30px 80px -24px rgba(28,26,51,0.45), 0 0 0 3px ${alpha(C.accent, 0.10)}` }}>
        <div style={{ fontFamily: DISPLAY, fontSize: 38, fontWeight: 500, color: C.text }}>Lead time, median per tender</div>
        <div style={{ fontFamily: TEXT, fontSize: 20, color: C.sub, marginTop: 4 }}>the best lead of each tender, in days</div>
        {rows.map(([k, label, v, at, hot]) => {
          const t = prog(f, at, 22);
          return (
            <div key={k} style={{ marginTop: 26, opacity: prog(f, at, 10) }}>
              <div style={{ fontFamily: TEXT, fontSize: 22, color: C.text }}><b style={{ fontWeight: 600 }}>{k}</b> <span style={{ color: C.sub }}>· {label}</span></div>
              <div style={{ display: "flex", alignItems: "center", gap: 16, marginTop: 8 }}>
                <div style={{ width: (v / MAX) * BW * t, height: 44, borderRadius: 10, background: hot ? C.accent : alpha(C.text, 0.28) }} />
                <div style={{ fontFamily: DISPLAY, fontSize: 40, fontWeight: 500, color: hot ? C.accent : C.text, whiteSpace: "nowrap" }}>{count(f, at, v, v % 1 ? 1 : 0)}</div>
              </div>
            </div>
          );
        })}
        <div style={{ fontFamily: MONO, fontSize: 16, color: C.sub, marginTop: 22 }}>
          tenders: Backcast {n(base.Backcast.tenders_covered)} · B1 {n(base.B1.tenders_covered)} · B2 {n(base.B2.tenders_covered)}
        </div>
      </Panel>
    </div>
  );
};

// s15: the system funnel of funnel.json (sources to hits) with the LLM cost of each stage, then the totals of backtest.json.
const SYS = funnelJson.find((r) => r.kind === "system")!.stages;
const STAGES: [string, string][] = [["items fetched", "items fetched"], ["items read by an LLM", "items read by an LLM"], ["signals extracted", "signals"], ["predictions", "predictions"], ["hits", "hits"]];
export const Funnel: React.FC = () => {
  const f = useCurrentFrame();
  const rows = STAGES.map(([key, label]) => ({ label, ...SYS.find((s) => s.stage === key)! }));
  const top = Math.log10(rows[0].count);
  const cost = cue("s15", "cost", 0, 73), all = cue("s15", "$4.58", 0, 143), per = cue("s15", "4", 0, 220);
  const CX = 600, MAXW = 900;
  return (
    <AbsoluteFill>
      <Title at={0} title="The funnel, and what each step cost" sub="funnel.json · whole system, live playbooks" />
      {rows.map((r, i) => {
        const at = cue("s15", "funnel", 0, 13) + i * 9;
        const t = prog(f, at, 18);
        const w = Math.max(160, (Math.log10(Math.max(r.count, 1)) / top) * MAXW) * lerp(0.6, 1, t);
        const paid = r.llm_cost_usd > 0;
        return (
          <div key={r.label} style={{ position: "absolute", top: 240 + i * 112, left: 0, width: 1920, opacity: t }}>
            <div style={{ position: "absolute", left: CX - w / 2, width: w, height: 92, borderRadius: 16, background: i === rows.length - 1 ? C.accent : alpha(C.accent, 0.14 + i * 0.06),
              display: "flex", alignItems: "center", justifyContent: "center", gap: 18 }}>
              <span style={{ fontFamily: DISPLAY, fontSize: 44, fontWeight: 500, color: i === rows.length - 1 ? "#fff" : C.text }}>{n(Math.round(r.count * prog(f, at, 24)))}</span>
              <span style={{ fontFamily: TEXT, fontSize: 24, color: i === rows.length - 1 ? "#fff" : C.sub }}>{r.label}</span>
            </div>
            <div style={{ position: "absolute", left: CX + MAXW / 2 + 30, top: 22, fontFamily: MONO, fontSize: 30, fontWeight: 600,
              color: paid ? C.accent : C.sub, opacity: prog(f, cost + i * 3, 12) }}>LLM ${r.llm_cost_usd.toFixed(2)}</div>
          </div>
        );
      })}
      <div style={{ position: "absolute", left: 1340, top: 240, display: "flex", flexDirection: "column", gap: 26 }}>
        <Stat at={all} value={`$${bt.llm_cost_total_usd.toFixed(2)}`} label="all model calls" note="whole project, from the ledger" />
        <Stat at={per} value="4 cents" label="per hit" note={`$${bt.cost_per_hit_usd.toFixed(3)} = source + factory spend / ${bt.overall.hits} hits`} accent />
      </div>
    </AbsoluteFill>
  );
};

// s09: the Noodi chain as a timeline bar, from the signal public date to the tender date (chains.json).
const NOODI = (chainsJson as { chain: { chain_id: string; earliest_lead_days: number } }[]).find((c) => c.chain.chain_id === "chain:ted:FI:340043-2026")!.chain;
export const ProofBar: React.FC = () => {
  const f = useCurrentFrame();
  const a = cue("s09", "May", 0, 139), b = cue("s09", "May", 1, 271);
  const L = 150, R = 1430, t = prog(f, a, 16), grow = prog(f, a + 6, b - a - 6, inOut), end = prog(f, b, 16);
  const label = (x: number, at: number, date: string, what: string, align: "left" | "right") => (
    <div style={{ position: "absolute", top: 104, [align]: align === "left" ? x - 20 : 1580 - x - 20, textAlign: align, opacity: prog(f, at, 16) }}>
      <div style={{ fontFamily: DISPLAY, fontSize: 36, fontWeight: 500, color: C.text }}>{date}</div>
      <div style={{ fontFamily: TEXT, fontSize: 20, color: C.sub, marginTop: 2, whiteSpace: "nowrap" }}>{what}</div>
    </div>
  );
  return (
    <div style={{ position: "absolute", left: 170, top: 700, width: 1580, opacity: t, transform: `translateY(${(1 - t) * 12}px)` }}>
      <Panel style={{ height: 210, position: "relative", boxShadow: `0 30px 80px -24px rgba(28,26,51,0.45), 0 0 0 3px ${alpha(C.accent, 0.10)}` }}>
        <div style={{ position: "absolute", left: L, top: 70, width: R - L, height: 6, borderRadius: 3, background: C.line2 }} />
        <div style={{ position: "absolute", left: L, top: 66, width: (R - L) * grow, height: 14, borderRadius: 7, background: C.accent }} />
        {[[L, a], [R, b]].map(([x, at]) => (
          <div key={x} style={{ position: "absolute", left: x - 14, top: 59, width: 28, height: 28, borderRadius: 14, background: C.accent, opacity: prog(f, at, 12),
            boxShadow: `0 0 0 8px ${alpha(C.accent, 0.18)}` }} />
        ))}
        <div style={{ position: "absolute", left: (L + R) / 2 - 200, width: 400, top: 6, textAlign: "center", fontFamily: DISPLAY, fontSize: 44, fontWeight: 500, color: C.accent, opacity: end }}>
          {NOODI.earliest_lead_days} days
        </div>
        {label(L, a, "7 May 2024", "Signal public · tuni.fi press release", "left")}
        {label(R, b, "19 May 2026", "Tender · TED 340043-2026 · 16 Class II biosafety cabinets", "right")}
      </Panel>
    </div>
  );
};

// Credits (CREDITS.md, "Logos in the video"): official files, unmodified, small. Sources without a usable logo are text.
const LOGO = (file: string, h: number) => <Img src={staticFile("logos/credits/" + file)} style={{ height: h, width: "auto", display: "block" }} />;
export const BuiltFor: React.FC<{ size?: number }> = ({ size = 24 }) => (
  <div style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: 14, fontFamily: TEXT, fontSize: size, color: C.sub }}>
    <span>Built for the</span>{LOGO("viran.svg", size * 1.25)}<span>challenge at</span>{LOGO("prompthack.svg", size * 1.25)}<span>PromptHack 05</span>
  </div>
);
const Dot = () => <span style={{ color: C.dim }}>·</span>;
export const DataFrom: React.FC<{ size?: number }> = ({ size = 22 }) => (
  <div style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: 16, fontFamily: TEXT, fontSize: size, color: C.text, whiteSpace: "nowrap" }}>
    <span style={{ color: C.sub }}>Data from</span>
    <span>TED (Publications Office of the EU)</span><Dot />{LOGO("huggingface.svg", size * 1.9)}<Dot />
    <span>research.fi</span><Dot /><span>CORDIS</span><Dot /><span>OpenAlex</span>
  </div>
);
/** The "Data from" strip as a small panel at `y`, from frame `at`. */
export const DataStrip: React.FC<{ at: number; y: number }> = ({ at, y }) => {
  const f = useCurrentFrame();
  const t = prog(f, at, 16);
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: y, display: "flex", justifyContent: "center", opacity: t, transform: `translateY(${(1 - t) * 8}px)` }}>
      <Panel style={{ padding: "12px 26px", boxShadow: `0 20px 50px -18px rgba(28,26,51,0.35)` }}><DataFrom /></Panel>
    </div>
  );
};
