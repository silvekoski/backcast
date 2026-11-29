import { BarChart07 } from "@untitledui/icons";
import { Empty, Loaded, Section, Table } from "@/components/app/bits";
import { BarChart, KpiTile, SERIES, TOKENS } from "@/components/charts";
import { niceTicks } from "@/components/charts/format";
import { TipRow, Tooltip, useTip, useWidth } from "@/components/charts/useChart";
import { PageHeader } from "@/components/ui/page-header";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { dataOr, useData } from "@/lib/data";
import { date, days, NA, num, pct, prose, usd } from "@/lib/format";
import { Link } from "@/lib/router";
import type { BacktestReport, BacktestResult, SupplierProfile } from "@/types/backcast";

// KpiTile takes a number; NaN stands for "no value".
const orNaN = (n: number | null | undefined) => (n == null ? Number.NaN : n);
const safe = (f: (n: number) => string) => (n: number) => (Number.isFinite(n) ? f(n) : NA);

export function Backtest() {
  const state = useData("backtest.json");
  const suppliers = dataOr(useData("suppliers.json"), []);
  return (
    <>
      <PageHeader icon={<BarChart07 />} title="Backtest">
        <p className="text-muted-foreground max-w-3xl text-sm">
          The playbooks run on past data as of each date. A hit is a predicted tender that the buyer later published inside the window. The test period is held out from playbook mining.
        </p>
      </PageHeader>
      <Loaded state={state}>{(r) => <Report r={r} suppliers={suppliers} />}</Loaded>
    </>
  );
}

function Report({ r, suppliers }: { r: BacktestReport; suppliers: SupplierProfile[] }) {
  const o = r.overall;
  const tenders = r.baselines.find((b) => b.baseline === "Backcast")?.tenders_covered;
  const company = (id: string) => suppliers.find((s) => s.supplier_id === id)?.company ?? id;
  const unmatched = suppliers.filter((s) => !r.by_supplier?.some((x) => x.slice_value === s.supplier_id)).map((s) => s.company);
  const breakdowns = [
    ["field", "Field", r.by_field],
    ["country", "Country", r.by_country],
    ["supplier", "Supplier", r.by_supplier],
    ["family", "Signal family", r.by_family],
    ["playbook", "Playbook", r.by_playbook],
  ] as const;
  return (
    <>
      <p className="text-muted-foreground text-sm">
        Run <span className="font-mono">{r.run_id}</span>. Train {date(r.train_period[0])} to {date(r.train_period[1])}. Test {date(r.test_period[0])} to {date(r.test_period[1])}.{" "}
        {num(r.n_tenders)} tenders in the dataset. {num(r.n_tenders_test)} test tenders (dataset plus TED API notices of the same buyers), {num(r.n_countries)} countries, {num(r.n_addressable)} addressable. Playbooks: {r.n_live}{" "}
        live, {r.n_proposed_live} proposed live, {r.n_candidate} candidate, {r.n_retired} retired.
      </p>

      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <KpiTile label="Hit predictions (test)" value={o.hits ?? 0} hint={`${tenders != null ? `${num(tenders)} distinct tenders. ` : ""}${num(o.false_alarms)} false alarms, ${num(o.pending)} pending`} />
        <KpiTile label="Precision" value={orNaN(o.precision)} format={safe((n) => pct(n))} />
        <KpiTile label="Recall of addressable tenders" value={orNaN(o.recall_addressable)} format={safe((n) => pct(n))} />
        <KpiTile label="Median lead time" value={orNaN(o.median_lead_days)} format={safe((n) => days(n))} hint="Of the hit predictions" />
        <KpiTile label="Hit predictions with lead over 365 days" value={orNaN(o.share_over_365)} format={safe((n) => pct(n))} />
        <KpiTile label="Hit tenders missed by all baselines" value={o.hits_missed_by_baselines ?? 0} />
        <KpiTile label="LLM cost, total" value={r.llm_cost_total_usd} format={safe(usd)} hint={`${usd(r.cost_per_signal_usd)} per signal`} />
        <KpiTile label="LLM cost per hit" value={orNaN(r.cost_per_hit_usd)} format={safe(usd)} hint={`Signal and playbook spend / hit predictions. ${usd(r.cost_per_playbook_usd)} per playbook`} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Section title="Comparison with baselines">
          {r.baselines.length === 0 ? (
            <p className="text-muted-foreground text-sm">No baseline rows.</p>
          ) : (
            <>
              <Table>
                <thead>
                  <tr>
                    <th>Method</th>
                    <th className="n">Tenders covered</th>
                    <th className="n">Median lead</th>
                    <th className="n">Over 365 days</th>
                    <th className="n">Under 180 days</th>
                  </tr>
                </thead>
                <tbody>
                  {r.baselines.map((b) => (
                    <tr key={b.baseline} className={b.baseline === "Backcast" ? "bg-primary/5 font-medium" : undefined}>
                      <td>
                        {b.baseline !== "Backcast" && <span className="font-mono text-xs">{b.baseline} </span>}
                        <span>{b.name}</span>
                      </td>
                      <td className="n">{num(b.tenders_covered)}</td>
                      <td className="n whitespace-nowrap">{days(b.median_lead_days)}</td>
                      <td className="n">{pct(b.share_over_365)}</td>
                      <td className="n">{pct(b.share_under_180)}</td>
                    </tr>
                  ))}
                </tbody>
              </Table>
              <p className="text-muted-foreground text-xs">Each row counts distinct tenders, with the best lead of each tender. The tiles above count hit predictions.</p>
              <BarChart
                orientation="horizontal"
                data={r.baselines.map((b) => ({ label: b.baseline, values: { covered: b.tenders_covered } }))}
                series={[{ key: "covered", label: "Tenders covered", color: SERIES[0] }]}
                ariaLabel="Tenders covered by each method"
              />
            </>
          )}
        </Section>

        <Section title="Lead time of each hit">
          <LeadHistogram values={r.lead_days_hist ?? []} />
        </Section>
      </div>

      <Section title="Breakdowns">
        <Tabs defaultValue="field" className="flex flex-col gap-4">
          <TabsList className="self-start">
            {breakdowns.map(([k, label, rows]) => (
              <TabsTrigger key={k} value={k}>
                {label} ({rows?.length ?? 0})
              </TabsTrigger>
            ))}
          </TabsList>
          {breakdowns.map(([k, label, rows]) => (
            <TabsContent key={k} value={k}>
              <Breakdown rows={rows ?? []} label={label} playbook={k === "playbook"} name={k === "supplier" ? company : undefined} />
              {k === "supplier" && (
                <p className="text-muted-foreground mt-3 text-xs">
                  A prediction counts for a supplier only when it matches one of its product lines.
                  {unmatched.length > 0 && ` No prediction matched a product line of ${unmatched.join(", ")}.`}
                </p>
              )}
            </TabsContent>
          ))}
        </Tabs>
        <p className="text-muted-foreground text-xs">Signal cost per hit: the extraction cost of the signals behind the hits of each row. Signals from rule-only sources cost nothing.</p>
      </Section>

      {r.known_limits && r.known_limits.length > 0 && (
        <Section title="Known limits">
          <ul className="m-0 flex list-disc flex-col gap-1 pl-5 text-sm">
            {r.known_limits.map((x, i) => (
              <li key={i}>{prose(x)}</li>
            ))}
          </ul>
        </Section>
      )}
    </>
  );
}

function Breakdown({ rows, label, playbook, name = (id) => id }: { rows: BacktestResult[]; label: string; playbook: boolean; name?: (id: string) => string }) {
  if (rows.length === 0) return <Empty title={`No breakdown by ${label.toLowerCase()}`} image="suggestions" />;
  const sorted = [...rows].sort((a, b) => (b.hits ?? 0) - (a.hits ?? 0));
  return (
    <div className="flex flex-col gap-6">
      <Table>
        <thead>
          <tr>
            <th>{label}</th>
            <th className="n">Hits</th>
            <th className="n">False alarms</th>
            <th className="n">Pending</th>
            <th className="n">Precision</th>
            <th className="n">Recall</th>
            <th className="n">Median lead</th>
            <th className="n">Over 365 days</th>
            <th className="n">Buyers</th>
            <th className="n">Signal cost per hit</th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((x) => (
            <tr key={`${x.slice_value}-${x.period}-${x.fold}`}>
              <td>
                {playbook ? (
                  <Link to={`/playbooks/${encodeURIComponent(x.slice_value)}`} className="text-primary font-mono text-xs hover:underline">
                    {x.slice_value}
                  </Link>
                ) : (
                  name(x.slice_value)
                )}
              </td>
              <td className="n">{num(x.hits)}</td>
              <td className="n">{num(x.false_alarms)}</td>
              <td className="n">{num(x.pending)}</td>
              <td className="n">{pct(x.precision)}</td>
              <td className="n">{pct(x.recall_addressable)}</td>
              <td className="n whitespace-nowrap">{days(x.median_lead_days)}</td>
              <td className="n">{pct(x.share_over_365)}</td>
              <td className="n">{num(x.buyers)}</td>
              <td className="n">{usd(x.cost_per_hit_usd)}</td>
            </tr>
          ))}
        </tbody>
      </Table>
      <BarChart
        orientation="horizontal"
        data={sorted.slice(0, 12).map((x) => ({ label: name(x.slice_value), values: { hits: x.hits ?? 0, fa: x.false_alarms ?? 0 } }))}
        series={[
          { key: "hits", label: "Hits", color: SERIES[0] },
          { key: "fa", label: "False alarms", color: SERIES[1] },
        ]}
        ariaLabel={`Hits and false alarms by ${label.toLowerCase()}`}
      />
    </div>
  );
}

const BIN = 30;
const REFS = [180, 365];

/** Histogram of lead days in 30-day bins, with reference lines at 180 and 365 days. The kit charts have no reference lines. */
function LeadHistogram({ values }: { values: number[] }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const { tip, show, hide } = useTip();
  if (values.length === 0) return <p className="text-muted-foreground text-sm">No hits with a lead time yet.</p>;
  const maxDay = Math.max(400, ...values);
  const nBins = Math.ceil((maxDay + 1) / BIN);
  const bins = Array.from({ length: nBins }, () => 0);
  for (const v of values) bins[Math.min(nBins - 1, Math.max(0, Math.floor(v / BIN)))]! += 1;
  // At least 4 so the count axis has whole-number steps.
  const ticks = niceTicks(Math.max(4, ...bins));
  const top = ticks[ticks.length - 1]!;
  const h = 220;
  const padL = 32, padR = 8, padT = 16, padB = 28;
  const plotW = width - padL - padR;
  const plotH = h - padT - padB;
  const xDay = (d: number) => padL + (d / (nBins * BIN)) * plotW;
  const y = (v: number) => padT + plotH - (v / top) * plotH;
  const bw = plotW / nBins;
  const under180 = values.filter((v) => v < 180).length / values.length;
  const over365 = values.filter((v) => v > 365).length / values.length;
  return (
    <div className="flex flex-col gap-2">
      <figure ref={ref} className="relative m-0 w-full">
        <svg role="img" aria-label="Lead time distribution of hits, in days" viewBox={`0 0 ${width} ${h}`} width="100%" height={h} className="block overflow-visible">
          {ticks.map((t) => (
            <g key={t}>
              <line x1={padL} x2={width - padR} y1={y(t)} y2={y(t)} stroke={TOKENS.border} />
              <text x={padL - 6} y={y(t)} dy="0.32em" textAnchor="end" fontSize={11} fill={TOKENS.mutedFg}>
                {t}
              </text>
            </g>
          ))}
          {bins.map((c, i) => (
            <rect
              key={i}
              x={padL + i * bw + 1}
              y={y(c)}
              width={Math.max(1, bw - 2)}
              height={Math.max(0, padT + plotH - y(c))}
              rx={2}
              fill={TOKENS.chart}
              onMouseEnter={() => show(padL + i * bw + bw / 2, y(c), <TipRow value={String(c)} label={`hits at ${i * BIN} to ${(i + 1) * BIN - 1} days`} />)}
              onMouseLeave={hide}
            />
          ))}
          {REFS.map((d) => (
            <g key={d}>
              <line x1={xDay(d)} x2={xDay(d)} y1={padT - 8} y2={padT + plotH} stroke={TOKENS.fg} strokeDasharray="4 3" />
              <text x={xDay(d) + 4} y={padT - 2} fontSize={11} fill={TOKENS.fg}>
                {d} days
              </text>
            </g>
          ))}
          {Array.from({ length: Math.floor((nBins * BIN) / 90) + 1 }, (_, i) => i * 90).map((d) => (
            <text key={d} x={xDay(d)} y={h - 8} textAnchor="middle" fontSize={11} fill={TOKENS.mutedFg}>
              {d}
            </text>
          ))}
        </svg>
        <Tooltip tip={tip} width={width} />
      </figure>
      <p className="text-muted-foreground text-xs">
        {values.length} hits. {pct(under180)} under 180 days, {pct(over365)} over 365 days. X axis: days from the first signal to the tender.
      </p>
    </div>
  );
}
