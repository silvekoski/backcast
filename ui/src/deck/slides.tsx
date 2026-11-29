import type { ReactNode } from "react";
import { FunnelChart } from "@/components/charts";
import { TwinShot } from "@/cover/TwinShot";
import { asset, cn } from "@/lib";
import { date, daysBetween, eur, human, num, pct } from "@/lib/format";
import { copyBlocks, copyText, fill } from "./copy";
import { days, type DeckData } from "./data";
import { Big, Caption, Md, Slide } from "./Slide";

const icon = (name: string, className = "size-[96px]") => <img src={asset(`icons/${name}.png`)} alt="" className={cn("shrink-0 object-contain", className)} />;

/** Cut long source text at a word boundary, so a slide never overflows. The full text is in the app. */
const clip = (s: string | null | undefined, n: number) => {
  if (!s) return "";
  if (s.length <= n) return s;
  const cut = s.slice(0, n);
  return `${cut.slice(0, Math.max(cut.lastIndexOf(" "), n - 20)).trimEnd()}…`;
};

type P = { d: DeckData; n: number; total: number };

function copyFor(d: DeckData) {
  const b = copyBlocks("deck");
  return (key: string) => fill(b[key] ?? `{{missing copy: ${key}}}`, d.vars);
}

function TitleSlide({ d, n, total }: P) {
  const t = copyFor(d);
  const [name, sub] = copyText("title").split(/:\s*/, 2);
  return (
    <Slide n={n} total={total} className="justify-between">
      <h1>
        <img src={asset("backcast.svg")} alt={name} className="h-[150px] w-auto" />
      </h1>
      <div className="mt-auto grid grid-cols-[1.15fr_1fr] items-end gap-[96px]">
        <div>
          {sub && <p className="font-rounded text-[88px] leading-[1.02] font-medium tracking-[-0.02em]">{sub[0]!.toUpperCase() + sub.slice(1)}</p>}
          <p className="text-muted-foreground mt-[40px] font-serif text-[40px] leading-snug text-balance italic">{copyText("tagline")}</p>
        </div>
        <div className="bg-card glow rounded-[32px] border p-[48px]">
          <div className="text-primary font-mono text-[22px] font-semibold tracking-[0.08em] uppercase">The problem</div>
          <Md className="mt-[20px] text-[36px] leading-snug">{t("problem")}</Md>
        </div>
      </div>
    </Slide>
  );
}

function InsightSlide({ d, n, total }: P) {
  const t = copyFor(d);
  const rows = d.bt.baselines.flatMap((r) => (r.median_lead_days == null ? [] : [{ ...r, lead: r.median_lead_days }])).sort((a, b) => a.lead - b.lead);
  const max = Math.max(1, ...rows.map((r) => r.lead));
  return (
    <Slide n={n} total={total} title={t("insight.title")}>
      <Md className="max-w-[1400px] text-[34px] leading-snug">{t("insight.body")}</Md>
      <div className="mt-auto flex flex-col gap-[20px]">
        {rows.map((r) => {
          const us = r.baseline === "Backcast";
          const w = (r.lead / max) * 100;
          return (
            <div key={r.baseline} className="grid grid-cols-[420px_1fr] items-center gap-[32px]">
              <div className={cn("text-[28px] leading-tight", us ? "text-foreground font-semibold" : "text-muted-foreground")}>{r.name}</div>
              <div className="border-foreground/30 relative h-[56px] border-r-4">
                <div
                  className={cn("absolute top-0 right-0 h-full rounded-l-[14px]", us ? "bg-primary glow" : "bg-[#d9d6f2]")}
                  style={{ width: `${w}%` }}
                />
                <span
                  className={cn("absolute top-1/2 -translate-y-1/2 font-mono text-[28px] font-semibold whitespace-nowrap tabular-nums", us && w > 30 ? "text-white" : "text-foreground")}
                  style={w > 30 ? { right: `calc(${w}% - 220px)` } : { right: `calc(${w}% + 20px)` }}
                >
                  {days(r.lead)} days
                </span>
              </div>
            </div>
          );
        })}
        <div className="text-muted-foreground grid grid-cols-[420px_1fr] gap-[32px] text-[22px]">
          <span />
          <div className="flex justify-between">
            <span>Earlier</span>
            <span className="text-foreground font-medium">Tender published</span>
          </div>
        </div>
      </div>
      <Caption className="mt-[24px]">{t("insight.caption")}</Caption>
    </Slide>
  );
}

const Arrow = () => <span className="text-muted-foreground font-rounded text-[56px] leading-none">→</span>;

function PictureSlide({ d, n, total }: P) {
  const t = copyFor(d);
  return (
    <Slide n={n} total={total} title={t("picture.title")}>
      <Md className="max-w-[1400px] text-[34px] leading-snug">{t("picture.body")}</Md>
      <div className="mt-auto grid grid-cols-[1.6fr_auto_1fr_auto_1fr_auto_1fr] items-stretch gap-[24px]">
        <div className="bg-card glow flex flex-col gap-[24px] rounded-[32px] border p-[40px]">
          <div className="flex items-baseline justify-between">
            <span className="font-rounded text-primary text-[52px] font-medium">Anticipate</span>
            <span className="text-primary font-mono text-[22px] font-semibold uppercase">Backcast</span>
          </div>
          <div className="flex items-center gap-[12px]">
            {icon("suggestions", "size-[88px]")}
            <span className="text-muted-foreground text-[36px]">→</span>
            {icon("pipeline", "size-[88px]")}
            <span className="text-muted-foreground text-[36px]">→</span>
            {icon("queue", "size-[88px]")}
          </div>
          <Md className="text-[28px] leading-snug">{t("picture.first")}</Md>
        </div>
        {["Collect", "Match", "Qualify"].map((s) => (
          <Step key={s} name={s} text={t(`picture.${s.toLowerCase()}`)} />
        ))}
      </div>
      <div className="text-muted-foreground mt-[24px] grid grid-cols-[1.6fr_3fr] gap-[24px] text-[24px]">
        <div className="border-primary text-primary border-t-4 pt-[12px] font-medium">Before the tender exists</div>
        <div className="border-t-4 pt-[12px]">After the tender is published</div>
      </div>
    </Slide>
  );
}

const Step = ({ name, text }: { name: string; text: string }) => (
  <>
    <div className="grid place-items-center">
      <Arrow />
    </div>
    <div className="bg-muted/70 flex flex-col justify-between rounded-[32px] border p-[36px]">
      <div>
        <div className="font-rounded text-[44px] font-medium">{name}</div>
        <Md className="text-muted-foreground mt-[12px] text-[26px] leading-snug">{text}</Md>
      </div>
      <span className="text-muted-foreground font-mono text-[22px] uppercase">Viran</span>
    </div>
  </>
);

function StepsSlide({ d, n, total }: P) {
  const t = copyFor(d);
  const icons = ["meetings", "pipeline", "suggestions", "answers"];
  return (
    <Slide n={n} total={total} title={t("steps.title")}>
      <ol className="mt-auto mb-auto grid grid-cols-4 gap-[32px]">
        {icons.map((ic, i) => (
          <li key={ic} className={cn("bg-card glow-soft flex flex-col gap-[28px] rounded-[32px] border p-[40px]", i === 1 && "glow")}>
            <div className="flex items-center justify-between">
              <span className="text-primary font-mono text-[64px] leading-none font-semibold">{i + 1}</span>
              {icon(ic, "size-[112px]")}
            </div>
            <Md className="text-[30px] leading-snug">{t(`steps.${i + 1}`)}</Md>
          </li>
        ))}
      </ol>
    </Slide>
  );
}

function FactorySlide({ d, n, total }: P) {
  const t = copyFor(d);
  const live = d.playbooks
    .filter((p) => p.playbook.status === "live")
    .sort((a, b) => (b.playbook.backtest?.test?.hits ?? 0) - (a.playbook.backtest?.test?.hits ?? 0))
    .slice(0, 5);
  return (
    <Slide n={n} total={total} title={t("factory.title")}>
      <div className="grid min-h-0 flex-1 grid-cols-[1fr_1.1fr] gap-[80px]">
        <div className="flex flex-col gap-[32px]">
          <Md className="text-[32px] leading-snug">{t("factory.body")}</Md>
          <Md className="text-primary text-[34px] leading-snug font-medium">{t("factory.live")}</Md>
        </div>
        <div className="flex min-h-0 flex-col gap-[28px]">
          <div className="grid grid-cols-3 gap-[24px]">
            <Big value={num(d.bt.n_candidate)} label="Candidates" />
            <Big value={num(d.bt.n_live)} label="Live" accent />
            <Big value={num(d.bt.n_retired)} label="Retired" />
          </div>
          {live.length > 0 && (
            <div className="bg-card glow-soft flex flex-col rounded-[24px] border px-[32px] py-[16px]">
              <div className="text-muted-foreground grid grid-cols-[1fr_150px_140px_150px] gap-[16px] border-b py-[12px] text-[20px]">
                <span>Live playbook</span>
                <span className="text-right">Test hits</span>
                <span className="text-right">Precision</span>
                <span className="text-right">Median lead</span>
              </div>
              {live.map((p) => {
                const s = p.playbook.backtest?.test;
                return (
                  <div key={p.playbook.id} className="grid grid-cols-[1fr_150px_140px_150px] items-center gap-[16px] border-b py-[14px] text-[24px] last:border-b-0">
                    <span className="flex min-w-0 items-center gap-[12px]">
                      <span className="min-w-0 leading-tight">{clip(p.playbook.name, 60)}</span>
                      {p.playbook.origin === "proposed" && (
                        <span className="text-primary border-primary/40 shrink-0 rounded-md border px-[8px] text-[18px]">proposed</span>
                      )}
                    </span>
                    <span className="text-right font-mono tabular-nums">{num(s?.hits)}</span>
                    <span className="text-right font-mono tabular-nums">{pct(s?.precision)}</span>
                    <span className="text-right font-mono tabular-nums">{days(s?.median_lead_days)} d</span>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </Slide>
  );
}

const KIND: Record<string, string> = {
  signal: "Signal",
  tender: "Tender",
  award: "Award",
  construction: "Construction",
  prior_info: "Early notice",
  grant: "Grant",
  paper: "Paper",
  press: "Press",
};

function ProofSlide({ d, n, total }: P) {
  const t = copyFor(d);
  // The case with the longest lead from its first event to its first tender. lead_days wins when the export has it.
  const chains = d.cases.flatMap((x) => {
    const ev = [...x.events].sort((a, b) => a.date.localeCompare(b.date));
    const tender = ev.find((e) => e.kind === "tender");
    return tender && ev[0] !== tender ? [{ c: x, events: ev, lead: x.lead_days ?? daysBetween(ev[0]!.date, tender.date) }] : [];
  });
  const best = chains.sort((a, b) => b.lead - a.lead)[0];
  const c = best?.c;
  const events = best?.events ?? [];
  // Keep the first signals and the tender: the chain reads from left to right in time.
  const shown = events.length > 6 ? [...events.slice(0, 5), events.find((e) => e.kind === "tender") ?? events[events.length - 1]!] : events;
  const o = d.bt.overall;
  return (
    <Slide n={n} total={total} title={t("proof.title")}>
      <div className="grid min-h-0 flex-1 grid-cols-[1.45fr_1fr] gap-[64px]">
        <div className="bg-card glow-soft flex min-h-0 flex-col rounded-[32px] border p-[40px]">
          {c && best ? (
            <>
              <div className="flex items-baseline justify-between gap-[24px]">
                <span className="font-rounded text-[40px] leading-tight font-medium">{clip(c.title.split(": ").pop(), 60)}</span>
                <span className="text-primary shrink-0 font-mono text-[30px] font-semibold tabular-nums">{num(best.lead)} days</span>
              </div>
              <div className="text-muted-foreground mt-[4px] text-[22px]">
                {clip(c.buyer_name, 70)}, {c.country}
              </div>
              <ol className="mt-[24px] flex flex-col gap-[16px] border-l-4 pl-[28px]">
                {shown.map((e, i) => (
                  <li key={i} className="relative">
                    <span className={cn("absolute top-[10px] -left-[40px] size-[20px] rounded-full border-4 border-white", e.kind === "tender" ? "bg-primary" : "bg-[#b9b3e6]")} />
                    <div className="flex items-baseline gap-[16px] text-[26px]">
                      <span className="text-muted-foreground w-[170px] shrink-0 font-mono text-[22px] tabular-nums">{date(e.date)}</span>
                      <span className={cn("shrink-0 font-semibold", e.kind === "tender" && "text-primary")}>{KIND[e.kind] ?? human(e.kind)}</span>
                      <span className="min-w-0 leading-tight">{clip(e.title, 40)}</span>
                    </div>
                    {e.quote && <p className="text-muted-foreground mt-[2px] ml-[186px] font-serif text-[22px] leading-snug italic">"{clip(e.quote, 64)}"</p>}
                  </li>
                ))}
              </ol>
            </>
          ) : (
            <p className="text-muted-foreground text-[28px]">cases.json has no case with a chain.</p>
          )}
        </div>
        <div className="flex flex-col gap-[24px]">
          <Md className="text-[30px] leading-snug">{t("proof.body")}</Md>
          <div className="mt-auto grid grid-cols-2 gap-[24px]">
            <Big value={num(o.hits)} label="Hits in the test period" accent />
            <Big value={pct(o.precision)} label="Precision" />
            <Big value={`${d.vars.median_lead_days} d`} label="Median lead time" />
            <Big value={pct(o.share_over_365)} label="Hits a year or more ahead" />
          </div>
          <Caption>{t("proof.caption")}</Caption>
        </div>
      </div>
    </Slide>
  );
}

function TwinSlide({ d, n, total }: P) {
  const t = copyFor(d);
  const b = d.building;
  const tendered = d.items.filter((i) => i.timeline.tender_published).length;
  return (
    <Slide n={n} total={total} title={t("twin.title")}>
      <div className="grid min-h-0 flex-1 grid-cols-[1.75fr_1fr] gap-[56px]">
        <TwinShot className="bg-muted rounded-[32px] border" />
        <div className="flex flex-col gap-[28px]">
          {b && (
            <div>
              <div className="font-rounded text-[40px] leading-tight font-medium">{clip(b.name, 60)}</div>
              <div className="text-muted-foreground mt-[4px] text-[24px]">
                {clip(b.buyer_name, 60)}
                {b.city ? `, ${b.city}` : ""}
              </div>
            </div>
          )}
          <Md className="text-[30px] leading-snug">{t("twin.body")}</Md>
          {b && (
            <div className="mt-auto grid grid-cols-3 gap-[16px]">
              <Big value={num(b.rooms.length)} label="Rooms" className="p-[24px]" />
              <Big value={num(d.items.length)} label="Predicted items" accent className="p-[24px]" />
              <Big value={num(tendered)} label="Already tendered" className="p-[24px]" />
            </div>
          )}
          {b && <Caption className="text-[20px]">Floor plan: {clip(b.plan_license.split(/(?<=\.)\s/)[0], 220)}</Caption>}
        </div>
      </div>
    </Slide>
  );
}

function FunnelSlide({ d, n, total }: P) {
  const t = copyFor(d);
  const run = d.funnel.find((f) => f.kind === "desk") ?? d.funnel[0];
  // A first stage that counts sources, not items, is smaller than the next one. It goes to a line under the chart.
  const stages = run?.stages ?? [];
  const lead = stages.findIndex((s, i) => !(s.count < (stages[i + 1]?.count ?? 0)));
  const head = stages.slice(0, Math.max(0, lead));
  return (
    <Slide n={n} total={total} title={t("funnel.title")}>
      <div className="grid min-h-0 flex-1 grid-cols-[1.25fr_1fr] gap-[72px]">
        <div className="bg-card glow-soft rounded-[32px] border p-[32px]">
          {run ? (
            <>
              <div style={{ zoom: stages.length - head.length > 5 ? 1.7 : 2 }}>
                <FunnelChart ariaLabel="Funnel of the signal desk run" steps={stages.slice(head.length).map((s) => ({ label: s.stage, value: s.count }))} />
              </div>
              {head.length > 0 && <Caption className="mt-[16px] text-center">{head.map((s) => `${s.stage}: ${num(s.count)}`).join(". ")}</Caption>}
            </>
          ) : (
            <p className="text-muted-foreground text-[28px]">funnel.json is missing.</p>
          )}
        </div>
        <div className="flex flex-col gap-[28px]">
          <Md className="text-[30px] leading-snug">{t("funnel.body")}</Md>
          <div className="mt-auto grid grid-cols-2 gap-[24px]">
            <Big value={d.vars.cost_per_signal} label="LLM cost per signal" />
            <Big value={d.vars.cost_per_hit} label="LLM cost per hit" accent />
          </div>
          {d.budget && <Md className="text-[26px] leading-snug">{t("funnel.budget")}</Md>}
        </div>
      </div>
    </Slide>
  );
}

function List({ title, items, n }: { title: string; items?: string[] | null; n: number }) {
  if (!items?.length) return null;
  return (
    <div>
      <div className="text-muted-foreground text-[20px] font-semibold tracking-[0.06em] uppercase">{title}</div>
      <ul className="mt-[6px] ml-[1.1em] list-disc text-[24px] leading-snug">
        {items.slice(0, n).map((s, i) => (
          <li key={i}>{clip(s, 110)}</li>
        ))}
      </ul>
    </div>
  );
}

function BriefSlide({ d, n, total }: P) {
  const t = copyFor(d);
  const c = d.cards.filter((x) => x.brief && x.status !== "removed").sort((a, b) => Number(!b.brief?.talking_points?.length) - Number(!a.brief?.talking_points?.length) || a.rank - b.rank)[0];
  const br = c?.brief;
  const roles = [...new Set((br?.contacts ?? []).map((x) => x.role))];
  return (
    <Slide n={n} total={total} title={t("brief.title")}>
      <div className="grid min-h-0 flex-1 grid-cols-[1fr_1.35fr] gap-[56px]">
        <div className="flex flex-col gap-[28px]">
          <Md className="text-[30px] leading-snug">{t("brief.body")}</Md>
          {c && (
            <div className="bg-card glow mt-auto flex flex-col gap-[12px] rounded-[32px] border p-[36px]">
              <div className="font-rounded text-[34px] leading-tight font-medium">{clip(c.title, 70)}</div>
              <div className="text-muted-foreground text-[22px]">
                {clip([c.buyer_name, c.org_unit, c.country].filter(Boolean).join(", "), 90)}
              </div>
              <div className="text-[24px]">
                <span className="text-muted-foreground">Expected: </span>
                {clip(c.expected_purchase, 60)}
              </div>
              <div className="font-mono text-[22px] tabular-nums">
                {date(c.window_start)} to {date(c.window_end)}
              </div>
              <div className="text-muted-foreground bg-muted rounded-[12px] px-[16px] py-[10px] font-mono text-[19px] leading-snug">{clip(c.rule_text, 110)}</div>
            </div>
          )}
        </div>
        {br ? (
          <div className="bg-card glow-soft flex min-h-0 flex-col gap-[22px] rounded-[32px] border p-[40px]">
            {roles.length > 0 && <List title="Who to contact (roles)" items={roles} n={3} />}
            <List title="Talking points" items={br.talking_points} n={3} />
            <List title="Specification gaps" items={br.spec_gaps} n={2} />
            <List title="Questions for pre-market dialogue" items={br.questions} n={2} />
            {br.price_intel && (br.price_intel.incumbent || br.price_intel.p50_eur != null) && (
              <div className="mt-auto flex gap-[40px] border-t pt-[18px] text-[24px]">
                {br.price_intel.incumbent && (
                  <span>
                    <span className="text-muted-foreground">Incumbent: </span>
                    {clip(br.price_intel.incumbent, 40)}
                  </span>
                )}
                {br.price_intel.p50_eur != null && (
                  <span>
                    <span className="text-muted-foreground">Median past award: </span>
                    <span className="font-mono">{eur(br.price_intel.p50_eur)}</span>
                  </span>
                )}
              </div>
            )}
          </div>
        ) : (
          <p className="text-muted-foreground text-[28px]">cards.json has no card with a brief.</p>
        )}
      </div>
    </Slide>
  );
}

function McpSlide({ d, n, total }: P) {
  const t = copyFor(d);
  return (
    <Slide n={n} total={total} title={t("mcp.title")}>
      <div className="grid min-h-0 flex-1 grid-cols-[1fr_1fr] gap-[80px]">
        <div className="flex flex-col gap-[32px]">
          <Md className="text-[32px] leading-snug">{t("mcp.body")}</Md>
          <div className="bg-card glow mt-auto flex items-start gap-[24px] rounded-[32px] border p-[36px]">
            {icon("answers", "size-[88px]")}
            <Md className="text-[28px] leading-snug">{t("mcp.explain")}</Md>
          </div>
        </div>
        <div className="bg-card glow-soft rounded-[32px] border p-[40px]">
          <div className="text-muted-foreground mb-[16px] text-[20px] font-semibold tracking-[0.06em] uppercase">MCP tools</div>
          <Md className="text-[25px] leading-[1.35] [&_li]:ml-0 [&_li]:list-none [&_ul]:flex [&_ul]:list-none [&_ul]:flex-col [&_ul]:gap-[6px]">{t("mcp.tools")}</Md>
        </div>
      </div>
    </Slide>
  );
}

function ResultsSlide({ d, n, total }: P) {
  const t = copyFor(d);
  const rows = d.bt.baselines;
  const limits = d.bt.known_limits ?? [];
  const cols = "grid-cols-[1fr_220px_240px_260px_220px]";
  return (
    <Slide n={n} total={total} title={t("results.title")}>
      <Md className="max-w-[1500px] text-[32px] leading-snug">{t("results.body")}</Md>
      <div className="bg-card glow-soft mt-[36px] flex flex-col rounded-[32px] border px-[40px] py-[16px]">
        <div className={cn("text-muted-foreground grid gap-[24px] border-b py-[14px] text-[22px]", cols)}>
          <span>Method</span>
          <span className="text-right">Tenders covered</span>
          <span className="text-right">Median lead time</span>
          <span className="text-right">A year or more ahead</span>
          <span className="text-right">Under six months</span>
        </div>
        {rows.map((r) => {
          const us = r.baseline === "Backcast";
          return (
            <div key={r.baseline} className={cn("grid items-center gap-[24px] border-b py-[16px] text-[28px] last:border-b-0", cols, us && "text-primary font-semibold")}>
              <span className="leading-tight">{r.name}</span>
              <span className="text-right font-mono tabular-nums">{num(r.tenders_covered)}</span>
              <span className="text-right font-mono tabular-nums">{days(r.median_lead_days)} days</span>
              <span className="text-right font-mono tabular-nums">{pct(r.share_over_365)}</span>
              <span className="text-right font-mono tabular-nums">{pct(r.share_under_180)}</span>
            </div>
          );
        })}
      </div>
      <div className="mt-auto flex flex-col gap-[6px]">
        {limits.length > 0 && <Caption className="text-[22px] not-italic">Known limits: {limits.slice(0, 2).map((l) => clip(l, 150)).join(" ")}</Caption>}
        <Caption>{t("results.caption")}</Caption>
      </div>
    </Slide>
  );
}

function CloseSlide({ d, n, total }: P) {
  const t = copyFor(d);
  const links = Object.entries(d.meta?.links ?? {});
  const team = t("team");
  return (
    <Slide n={n} total={total} title={t("close.title")}>
      <div className="grid min-h-0 flex-1 grid-cols-[1.1fr_1fr] gap-[96px]">
        <div className="flex flex-col gap-[36px]">
          <p className="font-rounded text-[56px] leading-[1.1] font-medium">{copyText("tagline")}</p>
          <Md className="text-muted-foreground text-[30px] leading-snug">{t("close.body")}</Md>
          {team ? (
            <Md className="mt-auto text-[32px] leading-snug">{team}</Md>
          ) : (
            <div data-team-slot className="border-primary/50 text-primary mt-auto rounded-[24px] border-4 border-dashed p-[28px] text-[26px]">
              Slot: team names. Add them under <code className="font-mono">### team</code> in the deck copy file.
            </div>
          )}
        </div>
        <div className="bg-card glow flex flex-col gap-[24px] self-start rounded-[32px] border p-[48px]">
          <img src={asset("backcast.svg")} alt="Backcast" className="h-[56px] w-auto self-start" />
          {links.length ? (
            <ul className="flex flex-col gap-[18px]">
              {links.map(([k, url]) => (
                <li key={k}>
                  <div className="text-muted-foreground text-[22px]">{human(k)}</div>
                  <div className="text-primary font-mono text-[26px] leading-snug break-all">{url.replace(/^https?:\/\//, "")}</div>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-muted-foreground text-[26px]">meta.json has no links.</p>
          )}
        </div>
      </div>
    </Slide>
  );
}

export const SLIDES: ((p: P) => ReactNode)[] = [
  TitleSlide,
  InsightSlide,
  PictureSlide,
  StepsSlide,
  FactorySlide,
  ProofSlide,
  TwinSlide,
  FunnelSlide,
  BriefSlide,
  McpSlide,
  ResultsSlide,
  CloseSlide,
];
