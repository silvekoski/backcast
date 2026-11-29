import { useState } from "react";
import { Inbox01 } from "@untitledui/icons";
import { Empty, Loaded, SyntheticBadge } from "@/components/app/bits";
import { Badge } from "@/components/ui/badge";
import { Label } from "@/components/ui/label";
import { PageHeader } from "@/components/ui/page-header";
import { Select } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { dataOr, useData } from "@/lib/data";
import { date, human, plural } from "@/lib/format";
import { Link } from "@/lib/router";
import type { SignalCard, SupplierProfile } from "@/types/backcast";

/** R6: at most 20 cards per supplier per week. */
export const CAP = 20;

export function Signals() {
  const state = useData("cards.json");
  const suppliers = dataOr(useData("suppliers.json"), []);
  return (
    <>
      <PageHeader icon={<Inbox01 />} title="Signals">
        <p className="text-muted-foreground max-w-3xl text-sm">
          The weekly inbox for one supplier. Cards are ranked by score. The inbox shows at most {CAP} cards. The review pass moves clear noise to Removed and records why.
        </p>
      </PageHeader>
      <Loaded state={state}>{(cards) => (cards.length === 0 ? <Empty title="No signal cards yet" /> : <Inbox cards={cards} suppliers={suppliers} />)}</Loaded>
    </>
  );
}

const uniq = (xs: string[]) => [...new Set(xs)];
const query = () => new URLSearchParams(window.location.hash.split("?")[1] ?? "");

/** The queue of one supplier and week in rank order. The review pass keeps the rank of a removed card, so the UI numbers the queue itself. */
export const queueOf = (cards: SignalCard[], supplier: string, week: string) =>
  cards.filter((c) => c.supplier_id === supplier && c.week === week && c.status !== "removed").sort((a, b) => a.rank - b.rank);

function Inbox({ cards, suppliers }: { cards: SignalCard[]; suppliers: SupplierProfile[] }) {
  const ids = uniq(cards.map((c) => c.supplier_id)).sort();
  const weeks = uniq(cards.map((c) => c.week)).sort().reverse();
  // The choice lives in the URL, so the way back from a card keeps it.
  const [supplier, setSupplierState] = useState(() => ids.find((x) => x === query().get("supplier")) ?? ids[0]!);
  const [week, setWeekState] = useState(() => weeks.find((x) => x === query().get("week")) ?? weeks[0]!);
  const keep = (s: string, w: string) => history.replaceState(null, "", `#/signals?supplier=${encodeURIComponent(s)}&week=${encodeURIComponent(w)}`);
  const setSupplier = (s: string) => (setSupplierState(s), keep(s, week));
  const setWeek = (w: string) => (setWeekState(w), keep(supplier, w));
  const name = (id: string) => suppliers.find((s) => s.supplier_id === id)?.company ?? id;

  const mine = cards.filter((c) => c.supplier_id === supplier && c.week === week).sort((a, b) => a.rank - b.rank);
  const queue = queueOf(cards, supplier, week);
  const removed = mine.filter((c) => c.status === "removed");
  const profile = suppliers.find((s) => s.supplier_id === supplier);

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end gap-4">
        <div className="flex max-w-full min-w-72 flex-col gap-1.5">
          <Label htmlFor="supplier">Supplier</Label>
          <Select id="supplier" className="w-auto max-w-full" value={supplier} onChange={(e) => setSupplier(e.target.value)}>
            {ids.map((id) => (
              <option key={id} value={id}>
                {name(id)}
              </option>
            ))}
          </Select>
        </div>
        <div className="flex w-44 flex-col gap-1.5">
          <Label htmlFor="week">Week</Label>
          <Select id="week" value={week} onChange={(e) => setWeek(e.target.value)}>
            {weeks.map((w) => (
              <option key={w} value={w}>
                {w}
              </option>
            ))}
          </Select>
        </div>
        {profile && <SyntheticBadge item={profile} />}
      </div>

      <Tabs defaultValue="queue" className="flex flex-col gap-4">
        <TabsList className="self-start">
          <TabsTrigger value="queue">Queue ({Math.min(queue.length, CAP)})</TabsTrigger>
          <TabsTrigger value="removed">Removed ({removed.length})</TabsTrigger>
        </TabsList>
        <TabsContent value="queue" className="flex flex-col gap-3">
          {queue.length === 0 ? (
            <Empty title="No cards for this supplier and week" />
          ) : (
            <>
              <CardList cards={queue.slice(0, CAP)} numbered />
              {queue.length > CAP && (
                <p className="text-muted-foreground text-sm">
                  {queue.length - CAP} more cards stay in the queue. The cap is {CAP} cards per supplier per week.
                </p>
              )}
            </>
          )}
        </TabsContent>
        <TabsContent value="removed" className="flex flex-col gap-3">
          {removed.length === 0 ? <Empty title="The review pass removed no cards" image="answers" /> : <CardList cards={removed} />}
        </TabsContent>
      </Tabs>
    </div>
  );
}

function CardList({ cards, numbered = false }: { cards: SignalCard[]; numbered?: boolean }) {
  return (
    <ol className="m-0 flex list-none flex-col gap-2 p-0">
      {cards.map((c, i) => (
        <li key={c.card_id}>
          <Link
            to={`/signals/${encodeURIComponent(c.card_id)}`}
            className="bg-card hover:border-primary/40 flex gap-4 rounded-2xl border p-4 shadow-[0_1px_2px_rgb(16_24_40/0.05)] transition-colors"
          >
            <span className="text-muted-foreground w-6 shrink-0 pt-0.5 text-right font-mono text-sm tabular-nums">{numbered ? i + 1 : ""}</span>
            <div className="flex min-w-0 flex-1 flex-col gap-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium">{c.title}</span>
                {c.status === "sent" && <Badge tone="good">Sent</Badge>}
                {(c.signals ?? []).some((s) => s.synthetic) && <SyntheticBadge item={{ synthetic: true }} />}
              </div>
              <p className="text-muted-foreground text-sm">
                {[c.buyer_name, c.org_unit, c.country].filter(Boolean).join(" · ")}
              </p>
              <p className="text-sm">
                Expected purchase: {c.expected_purchase}. Window {date(c.window_start)} to {date(c.window_end)}.
              </p>
              {c.status === "removed" && c.removed_reason && <p className="text-warn text-sm">Removed: {c.removed_reason}</p>}
              <div className="flex flex-wrap items-center gap-1.5">
                <Badge className="font-mono">{c.playbook_id}</Badge>
                <Badge>Value {c.value_tier}</Badge>
                {c.product_line_id && <Badge>Product {c.product_line_id}</Badge>}
                <Badge>{plural((c.signals ?? []).length, "signal")}</Badge>
                {c.signals?.[0] && <Badge>{human(c.signals[0].family)}</Badge>}
              </div>
            </div>
            <div className="shrink-0 text-right">
              <div className="font-mono text-lg font-semibold tabular-nums">{c.score.toFixed(2)}</div>
              <div className="text-muted-foreground text-xs">score</div>
            </div>
          </Link>
        </li>
      ))}
    </ol>
  );
}
