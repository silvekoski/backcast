import { XClose } from "@untitledui/icons";
import { useMemo } from "react";
import { ExtLink, Quote } from "@/components/app/bits";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { date, human } from "@/lib/format";
import { cn } from "@/lib";
import type { ChainExport, Signal, SupplierProfile, TwinEvent, TwinItem, TwinRoom } from "@/types/backcast";
import { itemState, STATE_LABEL, type ItemState } from "./model";

export type FactsTab = "items" | "evidence" | "supplier";

export function StateBadge({ state }: { state: ItemState }) {
  const cls: Record<ItemState, string> = {
    hidden: "",
    predicted: "border-dashed border-[#8f88cc]/60 text-[#5b54a0]",
    signal: "text-primary border-primary/50 border-dashed",
    tender: "bg-primary text-primary-foreground border-primary",
    awarded: "text-good border-good/40 bg-good/5",
  };
  return <Badge className={cls[state]}>{STATE_LABEL[state]}</Badge>;
}

interface Props {
  room: TwinRoom;
  floorName: string;
  items: TwinItem[];
  events: TwinEvent[];
  day: string;
  tab: FactsTab;
  onTab: (t: FactsTab) => void;
  focusItem?: string;
  signals: Map<string, Signal>;
  chains: ChainExport[];
  suppliers: SupplierProfile[];
  onClose: () => void;
  /** A bottom sheet on a phone: full width, and the whole card scrolls, so a short landscape screen still shows the evidence. */
  sheet?: boolean;
}

const minMax = (xs: (string | null | undefined)[]) => {
  const d = xs.filter((x): x is string => !!x).sort();
  return d.length ? ([d[0]!, d[d.length - 1]!] as const) : null;
};

/** Room facts: predicted items, tender window, evidence chain with quotes and links, matched supplier and product. */
export function FactsPanel({ room, floorName, items, events, day, tab, onTab, focusItem, signals, chains, suppliers, onClose, sheet }: Props) {
  const sigIds = useMemo(() => [...new Set(items.flatMap((i) => i.signal_ids ?? []))], [items]);
  const refs = useMemo(() => new Set(items.map((i) => i.timeline.tender_ref).filter(Boolean)), [items]);
  // Only the chains to this room's own tenders: every room cites the same building-wide signals, so a signal match is no room match.
  // Each chain keeps its accepted links, one per quote (a press page and its signal copy carry the same quote), and links to its source.
  const roomChains = useMemo(
    () =>
      chains
        .filter((c) => refs.has(c.chain.tender_ref))
        .map((c) => {
          const seen = new Set<string>();
          const links = c.links.filter((l) => l.accepted && !seen.has(l.quote) && !!seen.add(l.quote));
          return { c, links, urls: new Map(c.signals.map((s) => [s.signal_id, s.url])) };
        })
        .filter((x) => x.links.length > 0),
    [chains, refs],
  );
  // The chain to the focused item's tender (a game ring, a clicked item) goes first in the Evidence tab, above the room timeline.
  const focusRef = items.find((i) => i.item_id === focusItem)?.timeline.tender_ref;
  const lead = roomChains.find((x) => x.c.chain.tender_ref === focusRef);
  const chainCard = ({ c, links, urls }: (typeof roomChains)[number]) => {
    const future = c.chain.tender_published > day;
    return (
      <div key={c.chain.chain_id} className={cn("flex flex-col gap-1.5 rounded-xl border p-2.5 text-sm", future && "opacity-45", c === lead?.c && "glow")}>
        <div className="text-xs">
          Chain to <span className="font-medium">{c.chain.tender_title}</span> ({date(c.chain.tender_published)})
          {future && <span className="text-muted-foreground"> later</span>}
        </div>
        {links.map((l) => (
          <div key={l.signal_id} className="flex flex-col gap-1">
            <Quote text={l.quote} />
            <span className="text-muted-foreground flex flex-wrap items-center gap-x-2 text-xs">
              {l.lead_days} days before the tender
              <ExtLink href={urls.get(l.signal_id)} />
            </span>
          </div>
        ))}
      </div>
    );
  };
  // TwinEvent has no quote field: a signal event takes the quote of the signal row with the same URL (signals.json).
  const byUrl = useMemo(() => new Map([...signals.values()].map((s) => [s.url, s])), [signals]);
  const roomEvents = useMemo(() => events.filter((e) => e.room_ids?.includes(room.room_id)).sort((a, b) => a.date.localeCompare(b.date)), [events, room.room_id]);
  const start = minMax(items.map((i) => i.window_start));
  const end = minMax(items.map((i) => i.window_end));
  const published = minMax(items.map((i) => i.timeline.tender_published).filter((d) => d && d <= day));
  const matched = items.filter((i) => i.supplier_id);
  const winners = items.filter((i) => i.timeline.winner && i.timeline.awarded_at && i.timeline.awarded_at <= day);

  const meta = (
    <>
      <div className="flex flex-wrap gap-1">
        <Badge>{human(room.room_type)}</Badge>
        <Badge>{floorName}</Badge>
        {room.area_m2 != null && <Badge>{room.area_m2} m²</Badge>}
      </div>
      {room.department && <p className="text-muted-foreground text-xs">{room.department}</p>}
    </>
  );

  return (
    <Card className={cn("flex max-h-full w-[22rem] flex-col gap-3 overflow-hidden p-0 shadow-lg", sheet && "h-full w-full overflow-y-auto overscroll-contain rounded-b-none pb-[env(safe-area-inset-bottom)]")} role="dialog" aria-label={`Facts for ${room.label}`}>
      {/* In the sheet only the title row with the close button stays on top: a landscape phone keeps most of the sheet for the evidence. */}
      <div className={cn("flex items-start justify-between gap-2 px-4 pt-4", sheet && "sticky top-0 z-10 -mb-3 items-center bg-white pt-2 pb-2")}>
        <div className="flex min-w-0 flex-col gap-1.5">
          <CardTitle className={cn("leading-snug", sheet && "truncate")}>{room.label}</CardTitle>
          {!sheet && meta}
        </div>
        <Button variant="ghost" size="icon" className={sheet ? "bg-muted size-11 shrink-0" : "size-8 pointer-coarse:size-11"} onClick={onClose} aria-label="Close the room facts">
          <XClose />
        </Button>
      </div>
      {sheet && <div className="flex flex-col gap-1.5 px-4 pt-1">{meta}</div>}
      <div className="bg-muted mx-4 rounded-xl px-3 py-2 text-sm">
        <span className="text-muted-foreground">Tender window: </span>
        {start && end ? (
          <span className="font-mono text-xs">
            {date(start[0])} to {date(end[1])}
          </span>
        ) : (
          "not predicted"
        )}
        {published && (
          <div className="text-xs">
            <span className="text-muted-foreground">Published tenders: </span>
            <span className="font-mono">{published[0] === published[1] ? date(published[0]) : `${date(published[0])} to ${date(published[1])}`}</span>
          </div>
        )}
      </div>
      <Tabs value={tab} onValueChange={(v) => onTab(v as FactsTab)} className={cn("flex min-h-0 flex-1 flex-col gap-2", sheet && "flex-none")}>
        <TabsList className="mx-4">
          <TabsTrigger value="items" className={cn("pointer-coarse:h-11", sheet && "h-11")}>
            Items ({items.length})
          </TabsTrigger>
          <TabsTrigger value="evidence" className={cn("pointer-coarse:h-11", sheet && "h-11")}>
            Evidence ({roomEvents.length + sigIds.length})
          </TabsTrigger>
          <TabsTrigger value="supplier" className={cn("pointer-coarse:h-11", sheet && "h-11")}>
            Supplier
          </TabsTrigger>
        </TabsList>
        <div className={cn("min-h-0 flex-1 overflow-y-auto px-4 pb-4", sheet && "flex-none overflow-visible")}>
          <TabsContent value="items" className="flex flex-col gap-2">
            {items.length === 0 && <p className="text-muted-foreground text-sm">No predicted items for this room.</p>}
            {items.map((i) => {
              const st = itemState(i, day);
              return (
                <div key={i.item_id} className={cn("flex flex-col gap-1 rounded-xl border p-2.5 text-sm", i.item_id === focusItem && "glow")}>
                  <div className="flex items-start justify-between gap-2">
                    <span className="font-medium">{i.label}</span>
                    {st !== "hidden" && <StateBadge state={st} />}
                  </div>
                  <div className="text-muted-foreground flex flex-wrap gap-x-3 text-xs">
                    <span>{human(i.item_class)}</span>
                    {i.window_start && (
                      <span className="font-mono">
                        {i.window_start} to {i.window_end ?? "open"}
                      </span>
                    )}
                    {i.playbook_id && <span className="font-mono">{i.playbook_id}</span>}
                  </div>
                  {i.timeline.tender_ref && (i.timeline.tender_published ?? "") <= day && (
                    <div className="text-xs">
                      Tender {i.timeline.tender_published && `(${date(i.timeline.tender_published)})`}:{" "}
                      <ExtLink href={i.timeline.tender_url}>{i.timeline.tender_ref}</ExtLink>
                    </div>
                  )}
                  {i.timeline.winner && i.timeline.awarded_at && i.timeline.awarded_at <= day && (
                    <div className="text-good text-xs font-medium">
                      Awarded {date(i.timeline.awarded_at)} to {i.timeline.winner}
                    </div>
                  )}
                </div>
              );
            })}
          </TabsContent>
          <TabsContent value="evidence" className="flex flex-col gap-3">
            {roomEvents.length === 0 && sigIds.length === 0 && <p className="text-muted-foreground text-sm">No evidence is linked to this room.</p>}
            {lead && chainCard(lead)}
            {roomEvents.length > 0 && (
              <ol className="flex flex-col gap-2.5 border-l pl-3">
                {roomEvents.map((e, k) => {
                  const future = e.date > day;
                  const s = byUrl.get(e.url);
                  return (
                    <li key={k} className={cn("relative flex flex-col gap-0.5 text-sm", future && "opacity-45")}>
                      <span className={cn("absolute top-1.5 -left-[17px] size-2 rounded-full", e.kind === "award" ? "bg-good" : e.kind === "tender" ? "bg-primary" : "bg-muted-foreground")} />
                      <div className="flex items-center gap-1.5 text-xs">
                        <span className="font-mono">{e.date}</span>
                        <Badge>{human(e.kind)}</Badge>
                        {future && <span className="text-muted-foreground">later</span>}
                      </div>
                      <span>{e.title}</span>
                      {s && <Quote text={s.quote} en={s.quote_en} lang={s.language} />}
                      <ExtLink href={e.url} className="text-xs" />
                    </li>
                  );
                })}
              </ol>
            )}
            {sigIds.length > 0 && (
              <div className="flex flex-col gap-2">
                <h3 className="text-muted-foreground text-xs font-medium">Signals behind the prediction</h3>
                {sigIds.map((id) => {
                  const s = signals.get(id);
                  return s ? (
                    <div key={id} className="flex flex-col gap-1.5 rounded-xl border p-2.5">
                      <div className="text-xs">
                        <span className="font-mono">{s.public_date}</span> {s.title}
                      </div>
                      <Quote text={s.quote} en={s.quote_en} lang={s.language} />
                      <ExtLink href={s.url} className="text-xs" />
                    </div>
                  ) : (
                    <div key={id} className="text-muted-foreground rounded-xl border border-dashed p-2.5 text-xs">
                      Signal <code className="font-mono">{id}</code>. The quote is not in this export.
                    </div>
                  );
                })}
              </div>
            )}
            {roomChains.filter((x) => x !== lead).map(chainCard)}
          </TabsContent>
          <TabsContent value="supplier" className="flex flex-col gap-2 text-sm">
            {matched.length === 0 && <p className="text-muted-foreground">No supplier profile matches the items in this room yet.</p>}
            {matched.map((i) => {
              const sp = suppliers.find((s) => s.supplier_id === i.supplier_id);
              const line = sp?.product_lines.find((l) => l.line_id === i.product_line_id);
              return (
                <div key={i.item_id} className="flex flex-col gap-0.5 rounded-xl border p-2.5">
                  <span className="font-medium">{sp?.company ?? i.supplier_id}</span>
                  <span className="text-muted-foreground text-xs">
                    {line ? line.name : (i.product_line_id ?? "No product line")} for {i.label}
                  </span>
                </div>
              );
            })}
            {winners.length > 0 && (
              <div className="flex flex-col gap-1.5">
                <h3 className="text-muted-foreground text-xs font-medium">Winners so far (the incumbents)</h3>
                {winners.map((i) => (
                  <div key={i.item_id} className="flex flex-col gap-0.5 rounded-xl border p-2.5">
                    <span className="text-good font-medium">{i.timeline.winner}</span>
                    <span className="text-muted-foreground text-xs">
                      {i.label}, {date(i.timeline.awarded_at)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </TabsContent>
        </div>
      </Tabs>
    </Card>
  );
}
