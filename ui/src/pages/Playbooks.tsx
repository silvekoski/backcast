import { useState } from "react";
import { BookOpen01 } from "@untitledui/icons";
import { Empty, Loaded, Table } from "@/components/app/bits";
import { Badge } from "@/components/ui/badge";
import { PageHeader } from "@/components/ui/page-header";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useData } from "@/lib/data";
import { days, human, num, pct } from "@/lib/format";
import { Link } from "@/lib/router";
import type { PlaybookExport, Status } from "@/types/backcast";

export const statusTone = (s: Status) => (s === "live" ? "good" : s === "retired" ? "bad" : "neutral");

const FILTERS = ["all", "live", "candidate", "retired"] as const;

export function Playbooks() {
  const state = useData("playbooks.json");
  return (
    <>
      <PageHeader icon={<BookOpen01 />} title="Playbooks">
        <p className="text-muted-foreground max-w-3xl text-sm">
          A playbook is a rule that turns a public signal into a predicted tender. The factory mines and proposes playbooks. A playbook goes live only when it passes the gate on held-out data.
        </p>
      </PageHeader>
      <Loaded state={state}>{(pbs) => (pbs.length === 0 ? <Empty title="No playbooks yet" image="suggestions" /> : <PlaybookTable pbs={pbs} />)}</Loaded>
    </>
  );
}

function PlaybookTable({ pbs }: { pbs: PlaybookExport[] }) {
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("all");
  const order: Record<Status, number> = { live: 0, candidate: 1, retired: 2 };
  const rows = pbs
    .filter((p) => filter === "all" || p.playbook.status === filter)
    .sort((a, b) => order[a.playbook.status] - order[b.playbook.status] || (b.playbook.backtest?.test?.hits ?? 0) - (a.playbook.backtest?.test?.hits ?? 0));
  const count = (s: string) => (s === "all" ? pbs.length : pbs.filter((p) => p.playbook.status === s).length);
  return (
    <div className="flex flex-col gap-4">
      <Tabs value={filter} onValueChange={(v) => setFilter(v as typeof filter)}>
        <TabsList>
          {FILTERS.map((f) => (
            <TabsTrigger key={f} value={f}>
              {human(f)} ({count(f)})
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>
      {rows.length === 0 ? (
        <Empty title="No playbooks with this status" image="suggestions" />
      ) : (
        <div className="bg-card rounded-2xl border p-3">
          <Table>
            <thead>
              <tr>
                <th>Playbook</th>
                <th>Status</th>
                <th>Origin</th>
                <th>Family</th>
                <th className="n">Test hits</th>
                <th className="n">False alarms</th>
                <th className="n">Precision</th>
                <th className="n">Median lead</th>
                <th>Gate</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(({ playbook: p }) => {
                const t = p.backtest?.test;
                return (
                  <tr key={p.id} className="hover:bg-muted/60">
                    <td>
                      <Link to={`/playbooks/${encodeURIComponent(p.id)}`} className="text-primary font-medium hover:underline">
                        {p.name}
                      </Link>
                      <div className="text-muted-foreground font-mono text-xs">
                        {p.id} v{p.version}
                      </div>
                    </td>
                    <td>
                      <Badge tone={statusTone(p.status)}>{human(p.status)}</Badge>
                    </td>
                    <td>
                      <Badge>{human(p.origin)}</Badge>
                    </td>
                    <td className="text-muted-foreground">{human(p.trigger.family)}</td>
                    <td className="n">{num(t?.hits)}</td>
                    <td className="n">{num(t?.false_alarms)}</td>
                    <td className="n">{pct(t?.precision)}</td>
                    <td className="n whitespace-nowrap">{days(t?.median_lead_days)}</td>
                    <td>{p.backtest?.gate_passed ? <Badge tone="good">Passed</Badge> : <Badge tone="warn">Not passed</Badge>}</td>
                  </tr>
                );
              })}
            </tbody>
          </Table>
        </div>
      )}
    </div>
  );
}
