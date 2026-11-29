import { useState } from "react";
import { Zap } from "@untitledui/icons";
import { Empty, Loaded, Section, Table } from "@/components/app/bits";
import { FunnelChart, KpiTile, Meter } from "@/components/charts";
import { Label } from "@/components/ui/label";
import { PageHeader } from "@/components/ui/page-header";
import { Select } from "@/components/ui/select";
import { dataOr, useData } from "@/lib/data";
import { date, human, NA, num, pct, prose, usd } from "@/lib/format";
import type { BudgetReport, FunnelExport } from "@/types/backcast";

const safe = (f: (n: number) => string) => (n: number) => (Number.isFinite(n) ? f(n) : NA);
// Outcomes of the predictions, not narrowing steps. They stay in the table only.
const OUTCOMES = new Set(["false alarms", "pending"]);
const WORKSTREAM: Record<string, string> = {
  ws1: "Ingest and hit matcher",
  ws2: "Signals: grants, projects, minutes",
  ws3: "Signals: papers",
  ws5: "Building cascade",
  ws6: "Supplier profiles",
  detective: "Tender detective",
  factory: "Playbook factory",
  desk: "Signal desk",
};
// Development calls (smoke tests, debug runs) stay in the total but not in the table.
const isDev = (l: { workstream: string; step: string }) => l.workstream === "dev" || /smoke|debug/.test(l.step);

export function Funnel() {
  const state = useData("funnel.json");
  const budget = useData("budget.json");
  return (
    <>
      <PageHeader icon={<Zap />} title="Funnel and cost">
        <p className="text-muted-foreground max-w-3xl text-sm">
          Each run narrows the sources step by step. Cheap rules run first. An LLM reads only what passes them. Each stage shows its rule and its LLM cost.
        </p>
      </PageHeader>
      <Loaded state={state}>{(runs) => (runs.length === 0 ? <Empty title="No funnel runs yet" image="suggestions" /> : <Runs runs={runs} />)}</Loaded>
      <BudgetView budget={dataOr(budget, null)} />
    </>
  );
}

function Runs({ runs }: { runs: FunnelExport[] }) {
  const sorted = [...runs].sort((a, b) => b.created_at.localeCompare(a.created_at));
  // The system and desk runs cover the whole pipeline, so they open first.
  const [runId, setRunId] = useState((sorted.find((r) => r.kind === "system") ?? sorted.find((r) => r.kind === "desk") ?? sorted[0]!).run_id);
  const run = sorted.find((r) => r.run_id === runId) ?? sorted[0]!;
  const total = run.stages.reduce((s, x) => s + (x.llm_cost_usd ?? 0), 0);
  // Leading stages that count something else (for example "sources scanned") are smaller than the next stage. They stay in the table only.
  const steps = run.stages.filter((s) => !OUTCOMES.has(s.stage));
  const first = steps.findIndex((s, i) => i === steps.length - 1 || s.count >= steps[i + 1]!.count);
  const chart = steps.slice(Math.max(0, first));
  const preds = run.stages.find((s) => s.stage === "predictions")?.count;
  const outcomes = run.stages.filter((s) => OUTCOMES.has(s.stage));
  return (
    <>
      <div className="flex w-96 max-w-full flex-col gap-1.5">
        <Label htmlFor="run">Run</Label>
        <Select id="run" value={run.run_id} onChange={(e) => setRunId(e.target.value)}>
          {sorted.map((r) => (
            <option key={r.run_id} value={r.run_id}>
              {human(r.kind)} · {date(r.created_at)} · {r.run_id}
            </option>
          ))}
        </Select>
      </div>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiTile label="LLM cost of this run" value={total} format={safe(usd)} />
        <KpiTile label="Cost per signal" value={run.cost_per_signal_usd ?? Number.NaN} format={safe(usd)} hint={run.cost_per_signal_usd == null ? "Only for the system and desk runs" : "Backtest report: signal extraction spend / signals"} />
        <KpiTile label="Cost per hit" value={run.cost_per_hit_usd ?? Number.NaN} format={safe(usd)} hint={run.cost_per_hit_usd == null ? "Only for the system and desk runs" : "Backtest report: signal and playbook spend / hit predictions of the live playbooks"} />
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Section title="Funnel" className="glow-soft">
          {run.stages.length === 0 ? (
            <p className="text-muted-foreground text-sm">This run has no stages.</p>
          ) : (
            <>
              <FunnelChart steps={chart.map((s) => ({ label: s.llm_cost_usd ? `${s.stage} (LLM ${usd(s.llm_cost_usd)})` : s.stage, value: s.count }))} ariaLabel={`Funnel of run ${run.run_id}`} />
              {first > 0 && <p className="text-muted-foreground text-xs">The chart starts at "{chart[0]!.stage}". The stages before it count other units. The table shows all stages.</p>}
              {outcomes.length > 0 && preds ? (
                <p className="text-muted-foreground text-xs">
                  Outcomes of the {num(preds)} predictions, apart from the hits: {outcomes.map((s) => `${num(s.count)} ${s.stage} (${pct(s.count / preds)})`).join(", ")}.
                </p>
              ) : null}
            </>
          )}
        </Section>
        <Section title="Stages">
          <Table>
            <thead>
              <tr>
                <th>Stage</th>
                <th className="n">Count</th>
                <th>Rule</th>
                <th className="n">LLM cost</th>
              </tr>
            </thead>
            <tbody>
              {run.stages.map((s) => (
                <tr key={s.stage}>
                  <td className="font-medium">{s.stage}</td>
                  <td className="n">{num(s.count)}</td>
                  <td className="text-muted-foreground">{prose(s.rule)}</td>
                  <td className="n">{s.llm_cost_usd ? usd(s.llm_cost_usd) : "$0"}</td>
                </tr>
              ))}
            </tbody>
          </Table>
        </Section>
      </div>
    </>
  );
}

function BudgetView({ budget }: { budget: BudgetReport | null }) {
  if (!budget) return null;
  const lines = (budget.lines ?? []).filter((l) => !isDev(l)).sort((a, b) => b.cost_usd - a.cost_usd);
  return (
    <Section title="LLM budget for the whole project">
      <Meter label="Spent" value={budget.spent_usd} cap={budget.total_usd} warnAt={budget.total_usd ? budget.stop_usd / budget.total_usd : 0.8} format={(n) => usd(n)} />
      <p className="text-muted-foreground text-sm">
        {usd(budget.spent_usd)} spent of {usd(budget.total_usd)}. {usd(budget.remaining_usd)} left. LLM calls stop at {usd(budget.stop_usd)}. Development test calls count in the total but are not listed.
      </p>
      {lines.length > 0 && (
        <Table>
          <thead>
            <tr>
              <th>Workstream</th>
              <th>Step</th>
              <th>Model</th>
              <th className="n">Calls</th>
              <th className="n">Cost</th>
            </tr>
          </thead>
          <tbody>
            {lines.map((l, i) => (
              <tr key={i}>
                <td>{WORKSTREAM[l.workstream] ?? human(l.workstream)}</td>
                <td>{l.step}</td>
                <td className="font-mono text-xs">{l.model}</td>
                <td className="n">{num(l.calls)}</td>
                <td className="n">{usd(l.cost_usd)}</td>
              </tr>
            ))}
          </tbody>
        </Table>
      )}
    </Section>
  );
}
