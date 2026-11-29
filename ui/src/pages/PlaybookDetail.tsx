import Markdown from "react-markdown";
import { BookOpen01, CheckCircle, XCircle } from "@untitledui/icons";
import { Empty, ExtLink, Facts, Loaded, Quote, Section, SyntheticBadge, Table } from "@/components/app/bits";
import { Badge } from "@/components/ui/badge";
import { PageHeader } from "@/components/ui/page-header";
import { dataOr, useData } from "@/lib/data";
import { clipped, date, days, human, NA, noticeUrl, num, pct, plural, usd } from "@/lib/format";
import type { ChainExport, PlaybookExport } from "@/types/backcast";
import { statusTone } from "./Playbooks";

export function PlaybookDetail({ id }: { id: string }) {
  const state = useData("playbooks.json");
  const chains = dataOr(useData("chains.json"), []);
  const pb = state.status === "ready" ? state.data.find((p) => p.playbook.id === id) : undefined;
  if (pb) return <Detail pb={pb} chains={chains} />;
  return (
    <>
      <PageHeader icon={<BookOpen01 />} title="Playbook" crumbs={[{ label: "Playbooks", to: "/playbooks" }, { label: id }]} />
      <Loaded state={state}>{() => <Empty title="No playbook with this id" image="not-found" />}</Loaded>
    </>
  );
}

const GATE: Record<string, string> = {
  min_hits: "Distinct tenders hit",
  min_buyers: "Buyers with a hit",
  min_precision: "Precision",
  min_median_lead_days: "Median lead days",
  beats_baselines: "Beats the baselines",
  stable_two_folds: "Stable in two folds",
  max_cost_per_hit_usd: "Signal cost per hit (USD)",
};
/** A gate value as text. Objects become labelled pairs, for example "fold1: hits 10, precision 0.833". */
const show = (v: unknown): string =>
  v == null
    ? NA
    : typeof v === "number"
      ? Number.isInteger(v) ? num(v) : v.toFixed(3)
      : typeof v === "object"
        ? Object.entries(v).map(([k, x]) => `${human(k).toLowerCase()} ${show(x)}`).join(", ")
        : String(v);

function Detail({ pb, chains }: { pb: PlaybookExport; chains: ChainExport[] }) {
  const p = pb.playbook;
  const bt = p.backtest;
  // A chain without a signal the judge accepted is no hit: it has no evidence to show.
  const examples = (pb.example_chain_ids ?? []).map((cid) => chains.find((c) => c.chain.chain_id === cid)).filter((c): c is ChainExport => !!c && c.links.some((l) => l.accepted));
  const periods = [
    ["Train", bt?.train],
    ["Test", bt?.test],
  ] as const;
  return (
    <>
      <PageHeader icon={<BookOpen01 />} title={p.name} crumbs={[{ label: "Playbooks", to: "/playbooks" }, { label: p.id }]}>
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone={statusTone(p.status)}>{human(p.status)}</Badge>
          <Badge>Origin: {human(p.origin)}</Badge>
          <Badge>{human(p.trigger.family)}</Badge>
          <Badge className="font-mono">
            {p.id} v{p.version}
          </Badge>
        </div>
      </PageHeader>
      {p.retired_reason && <p className="text-bad text-sm">Retired: {p.retired_reason}</p>}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="flex min-w-0 flex-col gap-6 lg:col-span-2">
          <Section title="Backtest">
            {/* Ten columns: the headers wrap, so the last column fits the 2/3 column at the max page width. */}
            <Table className="[&_th]:whitespace-normal [&_th]:[overflow-wrap:normal]">
              <thead>
                <tr>
                  <th>Period</th>
                  <th className="n">Hits</th>
                  <th className="n">False alarms</th>
                  <th className="n">Pending</th>
                  <th className="n">Precision</th>
                  <th className="n">Median lead</th>
                  <th className="n">Over 365 days</th>
                  <th className="n">Buyers</th>
                  <th className="n">Missed by baselines</th>
                  <th className="n">Signal cost per hit</th>
                </tr>
              </thead>
              <tbody>
                {periods.map(([label, s]) => (
                  <tr key={label}>
                    <td>{label}</td>
                    <td className="n">{num(s?.hits)}</td>
                    <td className="n">{num(s?.false_alarms)}</td>
                    <td className="n">{num(s?.pending)}</td>
                    <td className="n">{pct(s?.precision)}</td>
                    <td className="n whitespace-nowrap">{days(s?.median_lead_days)}</td>
                    <td className="n">{pct(s?.share_over_365)}</td>
                    <td className="n">{num(s?.buyers)}</td>
                    <td className="n">{num(s?.hits_missed_by_baselines)}</td>
                    <td className="n">{usd(s?.cost_per_hit_usd)}</td>
                  </tr>
                ))}
              </tbody>
            </Table>
            <p className="text-muted-foreground text-xs">Hits count predictions. The gate counts distinct tenders. Signal cost per hit is the extraction cost of the signals behind the hits.</p>
          </Section>

          <Section title="Note">
            {pb.note_md.trim() ? (
              <div className="flex flex-col gap-2 text-sm [&_a]:text-primary [&_code]:font-mono [&_code]:text-xs [&_h1]:text-lg [&_h1]:font-semibold [&_h2]:text-base [&_h2]:font-semibold [&_h3]:font-semibold [&_li]:ml-5 [&_ol]:list-decimal [&_pre]:bg-muted [&_pre]:overflow-x-auto [&_pre]:rounded-lg [&_pre]:p-2 [&_ul]:list-disc">
                <Markdown>{pb.note_md}</Markdown>
              </div>
            ) : (
              <p className="text-muted-foreground text-sm">No note.</p>
            )}
          </Section>

          <Section title="Example chains">
            {examples.length === 0 ? (
              <p className="text-muted-foreground text-sm">No example chains with accepted evidence in the export.</p>
            ) : (
              <div className="flex flex-col gap-4">
                {examples.map((c) => (
                  <ChainCard key={c.chain.chain_id} c={c} />
                ))}
              </div>
            )}
          </Section>

          <Section title="YAML">
            <pre className="bg-muted max-h-[32rem] overflow-auto rounded-lg p-3 font-mono text-xs leading-relaxed">{pb.yaml_text}</pre>
          </Section>
        </div>

        <div className="flex min-w-0 flex-col gap-6">
          <Section title="Gate checks">
            {bt?.gate?.length ? (
              <ul className="m-0 flex list-none flex-col gap-2 p-0 text-sm">
                {bt.gate.map((g) => (
                  <li key={g.name} className="flex items-start gap-2">
                    {g.passed ? <CheckCircle className="text-good mt-0.5 size-4 shrink-0" aria-label="Passed" /> : <XCircle className="text-bad mt-0.5 size-4 shrink-0" aria-label="Failed" />}
                    <div className="min-w-0">
                      <div className="font-medium">{GATE[g.name] ?? human(g.name)}</div>
                      <div className="text-muted-foreground text-xs">Value: {show(g.value)}</div>
                      <div className="text-muted-foreground text-xs">Threshold: {show(g.threshold)}</div>
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-muted-foreground text-sm">No gate checks recorded.</p>
            )}
            <p className="text-sm">{bt?.gate_passed ? "The playbook passed the gate." : "The playbook did not pass the gate."}</p>
          </Section>
          <Section title="Definition">
            <Facts
              items={[
                ["Signal kinds", p.trigger.kinds?.join(", ") || "Any"],
                ["Sources", p.trigger.sources?.join(", ") || "Any"],
                ["Countries", Array.isArray(p.countries) ? p.countries.join(", ") : "All"],
                ["Buyer types", p.fields.buyer_types?.map(human).join(", ") || "Any"],
                ["Window", `${p.window.min_days} to ${p.window.max_days} days, typical ${p.window.typical_days}`],
                ["Expected CPV", p.expected_cpv_prefixes?.join(", ") || NA],
                ["Suppliers", p.suppliers_served?.join(", ") || NA],
                ["LLM steps", p.llm_steps?.length ? p.llm_steps.map((s) => `${s.id} (${s.tier})`).join(", ") : "None"],
              ]}
            />
          </Section>
        </div>
      </div>
    </>
  );
}

function ChainCard({ c }: { c: ChainExport }) {
  // Only the signals the judge accepted are evidence. The rejected candidates stay out of the timeline.
  const accepted = new Set(c.links.filter((l) => l.accepted).map((l) => l.signal_id));
  const signals = c.signals.filter((s) => accepted.has(s.signal_id)).sort((a, b) => a.public_date.localeCompare(b.public_date));
  const rejected = c.signals.length - signals.length;
  return (
    <div className="flex flex-col gap-2 rounded-xl border p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-medium">{clipped(c.chain.tender_title)}</span>
        <Badge>{c.chain.country}</Badge>
        {c.chain.earliest_lead_days != null && <Badge tone="good">{c.chain.earliest_lead_days} days lead</Badge>}
      </div>
      <p className="text-muted-foreground text-xs">
        {c.chain.buyer_name ?? NA} · tender published {date(c.chain.tender_published)} · <ExtLink href={noticeUrl(c.chain.tender_ref)} className="font-mono">{c.chain.tender_ref}</ExtLink>
      </p>
      <ol className="m-0 flex list-none flex-col gap-2 p-0">
        {signals.map((s) => (
          <li key={s.signal_id} className="flex flex-col gap-1 border-t pt-2">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <time className="font-mono">{date(s.public_date)}</time>
              <Badge>{human(s.family)}</Badge>
              <SyntheticBadge item={s} />
              <span className="font-medium">{clipped(s.title)}</span>
            </div>
            <Quote text={s.quote} lang={s.language} en={s.quote_en} />
            <ExtLink href={s.url} className="text-xs" />
          </li>
        ))}
      </ol>
      {rejected > 0 && <p className="text-muted-foreground border-t pt-2 text-xs">The judge rejected {plural(rejected, "other candidate signal")} for this tender.</p>}
    </div>
  );
}
