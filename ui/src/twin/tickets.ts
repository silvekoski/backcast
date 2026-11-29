// Field shift tickets: one ticket per building tender that has an evidence chain with accepted links. Pure data, no three.js.
import type { ChainExport, Signal, TwinBuilding, TwinItem } from "@/types/backcast";

export interface Ticket {
  id: string; // tender ref
  title: string;
  published: string;
  items: TwinItem[];
  /** The item that holds the ring. */
  item: TwinItem;
  roomId: string;
  floor: number;
  window: [string, string] | null;
  playbookId: string | null;
  leadDays: number | null;
  /** The earliest accepted signal of the chain. */
  first: Signal | null;
  /** The signal that the radio call reads when the ticket starts. */
  radio: Signal | null;
}

/** Tickets sorted by floor, then by tender date. Each radio call reads a signal that no earlier ticket read, an item-specific one first. */
export function buildTickets(building: TwinBuilding, items: TwinItem[], chains: ChainExport[], signals: Map<string, Signal>): Ticket[] {
  const out: (Ticket & { sigs: Signal[] })[] = [];
  for (const c of chains) {
    const ids = c.links.filter((l) => l.accepted).map((l) => l.signal_id);
    // A press page and its signal copy carry the same quote: keep one of them, the one in the building signals first.
    const seen = new Set<string>();
    const sigs = ids
      .map((id) => signals.get(id) ?? c.signals.find((s) => s.signal_id === id))
      .filter((s): s is Signal => !!s && !!s.public_date)
      .sort((a, b) => Number(!signals.has(a.signal_id)) - Number(!signals.has(b.signal_id)))
      .filter((s) => {
        const k = (s.quote_en || s.quote).slice(0, 60);
        return !seen.has(k) && !!seen.add(k);
      })
      .sort((a, b) => a.public_date.localeCompare(b.public_date));
    const its = items.filter((i) => i.timeline.tender_ref === c.chain.tender_ref);
    const item = its[0];
    const room = item && building.rooms.find((r) => r.room_id === item.room_id);
    if (!sigs.length || !item || !room) continue;
    out.push({
      id: c.chain.tender_ref,
      title: c.chain.tender_title,
      published: c.chain.tender_published,
      items: its,
      item,
      roomId: room.room_id,
      floor: room.floor,
      // The window of the ring item: the other items of the tender can have other class windows.
      window: item.window_start && item.window_end ? [item.window_start, item.window_end] : null,
      playbookId: item.playbook_id ?? null,
      leadDays: c.chain.earliest_lead_days ?? null,
      first: sigs[0]!,
      radio: null,
      sigs,
    });
  }
  out.sort((a, b) => a.floor - b.floor || a.published.localeCompare(b.published));
  const used = new Set<string>();
  for (const t of out) {
    const fresh = t.sigs.filter((s) => !used.has(s.url));
    const pick = fresh.find((s) => s.family !== "permits_construction") ?? fresh[0] ?? t.sigs[0]!;
    used.add(pick.url);
    t.radio = pick;
  }
  return out.map(({ sigs: _, ...t }) => t);
}

/** A quote cut at a word boundary. */
export const short = (s: string, n = 190) => (s.length <= n ? s : `${s.slice(0, s.lastIndexOf(" ", n - 1) > n * 0.6 ? s.lastIndexOf(" ", n - 1) : n).trim()}…`);
