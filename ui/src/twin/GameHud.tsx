// HUD of the field shift game (Walk mode), in the kit look: the signal ticket, the radio call, the round minimap, the
// prompt, toasts, key hints and the win card with the supplier brief. The layout follows refs/yard-simulation (hud.ts).
import { ChevronDown, ChevronUp, HelpCircle, LogOut01, XClose } from "@untitledui/icons";
import { useCallback, useEffect, useRef, useState } from "react";
import { ExtLink } from "@/components/app/bits";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { load } from "@/lib/data";
import { date as fmtDate, days, eur, pct } from "@/lib/format";
import { cn } from "@/lib";
import type { BacktestReport, PlaybookExport, SignalCard, TwinBuilding } from "@/types/backcast";
import type { TwinEngine } from "./engine";
import { centroid } from "./model";
import { short, type Ticket } from "./tickets";
import { TouchControls } from "./TouchControls";

export interface GameApi {
  start(): Promise<void>;
  teleport(roomId: string): void;
  walkTo(roomId: string, seconds?: number): Promise<void>;
  setNight(on: boolean): void;
  state(): Record<string, unknown>;
  /** Waypoints on the current floor from the player to the ticket ring in that room, or to the lift when the ring is on another floor (for a touch test that steers). */
  route(roomId: string): { x: number; z: number }[];
}

/** Progress that outlives a mode switch: leaving the game and coming back keeps the closed tickets. */
export interface Shift {
  done: string[];
  won: boolean;
}

interface Props {
  engine: TwinEngine | null;
  building: TwinBuilding;
  tickets: Ticket[];
  day: string;
  end: string;
  setDay: (d: string) => void;
  openEvidence: (roomId: string, itemId: string) => void;
  apiRef: React.RefObject<GameApi | null>;
  miniRef: React.RefObject<HTMLCanvasElement | null>;
  shift: React.RefObject<Shift | null>;
  floorName: string;
  locked: boolean;
  onHelp: () => void;
  onExit: () => void;
  /** Phone or tablet: touch controls and the compact HUD. */
  touch: boolean;
  /** The evidence bottom sheet is open (touch layout): toasts go above it. */
  sheet: boolean;
  onPhoto: () => void;
}

const later = (a: string, b: string) => (a > b ? a : b);
const PLAYER_SUPPLIER = "sup-instruments";

export function GameHud({ engine, building, tickets, day, end, setDay, openEvidence, apiRef, miniRef, shift, floorName, locked, onHelp, onExit, touch, sheet, onPhoto }: Props) {
  const [done, setDone] = useState<string[]>(() => shift.current?.done ?? []);
  const [won, setWon] = useState(() => shift.current?.won ?? false);
  const [radio, setRadio] = useState<{ key: number; source: string; date: string; text: string; url: string } | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [prompt, setPrompt] = useState<string | null>(null);
  const [brief, setBrief] = useState<{ card: SignalCard | null; bt: BacktestReport | null; playbooks: Map<string, string> }>({ card: null, bt: null, playbooks: new Map() });
  const doneRef = useRef(done);
  doneRef.current = done;
  const dayRef = useRef(day);
  dayRef.current = day;
  const timers = useRef<number[]>([]);
  const toastTimer = useRef(0);
  const holdRef = useRef(false); // touch: the evidence sheet or a toast is up, so the next radio call waits (they share the top band)
  const [game, setGame] = useState(engine?.game ?? null);
  const [hint, setHint] = useState(true);
  useEffect(() => {
    const t = window.setTimeout(() => setHint(false), 7000);
    return () => clearTimeout(t);
  }, []);
  const active = tickets.find((t) => !done.includes(t.id)) ?? null;
  const index = active ? tickets.indexOf(active) + 1 : tickets.length;
  // Touch layout: the ticket is one line with the distance to its ring (tap to open), and a portrait hint.
  const [open, setOpen] = useState(false);
  const [dist, setDist] = useState("");
  const [turnHint, setTurnHint] = useState(true);
  useEffect(() => {
    if (!touch || !game || !active) return setDist("");
    const id = window.setInterval(() => {
      const t = game.targetPoint(active.id);
      setDist(t ? `${t.viaLift ? "lift · " : ""}${t.m} m` : "");
    }, 300);
    return () => clearInterval(id);
  }, [touch, game, active]);

  useEffect(() => {
    shift.current = { done, won };
  }, [done, won, shift]);

  // The engine builds the game when it enters walk mode, after this effect: wait for it.
  useEffect(() => {
    let id = 0;
    const poll = () => {
      if (engine?.game && engine.currentView === "walk") setGame(engine.game);
      else id = requestAnimationFrame(poll);
    };
    poll();
    return () => cancelAnimationFrame(id);
  }, [engine]);

  // The supplier brief and the backtest numbers for the win card load in the background (cards.json is 2.3 MB).
  useEffect(() => {
    let live = true;
    // The player is a field engineer of the instrument supplier. Another export falls back to the most common item supplier.
    const supplier = PLAYER_SUPPLIER;
    const buyer = tickets.map((t) => t.first?.buyer_id).find(Boolean);
    void Promise.all([load("cards.json").catch(() => []), load("backtest.json").catch(() => null), load("playbooks.json").catch(() => [] as PlaybookExport[])]).then(([cards, bt, pbs]) => {
      if (!live) return;
      const pick = (sup: string | null) =>
        cards
          .filter((c) => c.brief && c.buyer_id === buyer && (!sup || c.supplier_id === sup) && c.status !== "removed")
          .sort((a, b) => a.rank - b.rank)[0] ?? null;
      const card = pick(supplier) ?? pick(mostCommon(tickets.flatMap((t) => t.items.map((i) => i.supplier_id).filter((x): x is string => !!x)))) ?? pick(null);
      setBrief({ card, bt, playbooks: new Map(pbs.map((p) => [p.playbook.id, p.playbook.name])) });
    });
    return () => {
      live = false;
    };
  }, [tickets]);

  const later_ = useCallback((ms: number, fn: () => void) => {
    timers.current.push(window.setTimeout(fn, ms));
  }, []);
  useEffect(() => () => timers.current.forEach(clearTimeout), []);

  const say = useCallback((text: string, ms = 6500) => {
    setToast(text);
    window.clearTimeout(toastTimer.current);
    toastTimer.current = window.setTimeout(() => setToast(null), ms);
  }, []);
  const hold = touch && (sheet || !!toast);
  holdRef.current = hold;

  const call = useCallback(
    (t: Ticket) => {
      const s = t.radio;
      if (!s) return;
      setDay(later(dayRef.current, s.public_date));
      setRadio({ key: Date.now(), source: s.source, date: s.public_date, text: `"${short(s.quote_en || s.quote)}"`, url: s.url });
    },
    [setDay],
  );

  const start = useCallback(() => {
    timers.current.forEach(clearTimeout);
    timers.current = [];
    setDone([]);
    setWon(false);
    setToast(null);
    game?.reset();
    const first = tickets[0];
    if (first?.radio) setDay(first.radio.public_date);
    if (first) later_(900, () => call(first));
  }, [game, tickets, setDay, call, later_]);

  const ring = useCallback(
    (id: string) => {
      const t = tickets.find((x) => x.id === id);
      if (!t) return;
      openEvidence(t.roomId, t.item.item_id);
      if (document.pointerLockElement) document.exitPointerLock(); // the links in the panel need the mouse
      if (doneRef.current.includes(id)) return;
      const next = [...doneRef.current, id];
      setDone(next);
      setDay(later(dayRef.current, t.published));
      const first = t.first;
      say(
        first
          ? `Signal public ${first.public_date}. Tender published ${t.published}. ${t.leadDays ?? Math.round((Date.parse(t.published) - Date.parse(first.public_date)) / 86_400_000)} days lead time.${t.window && t.published > t.window[1] ? ` The tender came after the window (end ${t.window[1]}).` : t.window && t.published >= t.window[0] ? " Inside the predicted window." : ""}`
          : `Tender published ${t.published}.`,
        8000,
      );
      const upcoming = tickets.find((x) => !next.includes(x.id));
      const radioNext = () => (holdRef.current ? later_(500, radioNext) : call(upcoming!));
      if (upcoming) later_(5000, radioNext);
      else
        later_(4500, () => {
          setWon(true);
          setDay(end);
        });
    },
    [tickets, openEvidence, setDay, say, call, later_, end],
  );

  // Hand the callbacks to the game, and the ring states to its rings and minimap.
  useEffect(() => {
    if (!game || !engine) return;
    game.onRing = ring;
    game.onPrompt = setPrompt;
  }, [game, engine, ring]);
  useEffect(() => {
    if (!game || !engine) return;
    game.setTickets(tickets.map((t) => ({ id: t.id, itemId: t.item.item_id, done: done.includes(t.id), active: t === active })));
    engine.gameTarget = active ? { id: active.id } : null;
  }, [game, engine, tickets, done, active]);
  // A new shift starts when the game first opens. A mode switch back keeps the progress.
  const started = useRef(false);
  const fresh = useRef(!shift.current); // read on the first render, before the effect above stores the progress
  useEffect(() => {
    if (!game || started.current) return;
    started.current = true;
    if (fresh.current) start();
    else if (active) call(active);
  }, [game, start, call, active]);

  apiRef.current = {
    start: async () => start(),
    teleport: (roomId) => {
      const room = building.rooms.find((r) => r.room_id === roomId);
      if (room) game?.teleport(room);
    },
    walkTo: (roomId, seconds = 6) => {
      const room = building.rooms.find((r) => r.room_id === roomId);
      const fo = room && engine?.floors.find((f) => f.f.floor === room.floor);
      if (!game || !room || !fo) return Promise.resolve();
      // The ring of the open ticket in that room, else any ticket ring there, else the room center.
      const t = tickets.find((x) => x.roomId === roomId && x === active) ?? tickets.find((x) => x.roomId === roomId);
      const r = t && game.ringOf(t.id);
      const [u, v] = centroid(room.polygon);
      return game.walkTo(fo, r ? r.x : (u - 0.5) * fo.w, r ? r.z : (v - 0.5) * fo.h, seconds);
    },
    setNight: (on) => game?.setNight(on),
    route: (roomId) => {
      // The same ticket as walkTo. targetPoint is the lift when the ring is on another floor.
      const t = tickets.find((x) => x.roomId === roomId && x === active) ?? tickets.find((x) => x.roomId === roomId);
      const p = t && game?.targetPoint(t.id);
      return (p && game?.path(game.floor, game.pos.x, game.pos.z, p.x, p.z)) || [];
    },
    state: () => ({ ...(game?.state() ?? {}), tickets: tickets.map((t) => ({ id: t.id, room: t.roomId, done: done.includes(t.id) })), active: active?.id ?? null, won, day }),
  };

  const items = active ? [...new Set(active.items.map((i) => i.label))].join(", ") : "";
  const room = active && building.rooms.find((r) => r.room_id === active.roomId);

  const ticketBody = (
    <>
      <div className="font-mono text-[11px] font-semibold tracking-wider text-[#4a90f0] uppercase">
        Signal ticket {Math.min(index, tickets.length)}/{tickets.length}
      </div>
      {active ? (
        <>
          <div className="font-rounded text-lg leading-snug font-medium">Expected purchase: {items}</div>
          <dl className="grid grid-cols-[4.5rem_1fr] gap-x-2 gap-y-0.5 text-[13px]">
            <dt className="text-muted-foreground">Buyer</dt>
            <dd>{building.buyer_name}</dd>
            <dt className="text-muted-foreground">Room</dt>
            <dd>
              {room?.label} <span className="text-muted-foreground">· floor {active.floor}</span>
            </dd>
            <dt className="text-muted-foreground">Window</dt>
            <dd className="font-mono text-xs leading-5">{active.window ? `${active.window[0]} to ${active.window[1]}` : "none"}</dd>
            <dt className="text-muted-foreground">Playbook</dt>
            <dd className="leading-snug">{(active.playbookId && brief.playbooks.get(active.playbookId)) ?? active.playbookId ?? "none"}</dd>
          </dl>
          <div className="text-muted-foreground mt-1 text-xs">Walk to the blue ring in that room and stand still to open the evidence.</div>
        </>
      ) : (
        <div className="font-rounded text-lg font-medium">All signals proven</div>
      )}
      <div className="text-muted-foreground mt-1 flex items-center justify-between border-t pt-1.5 font-mono text-[11px]">
        <span>Twin date {day}</span>
        <span>{floorName}</span>
      </div>
    </>
  );

  return (
    <>
      {/* Signal ticket */}
      {touch ? (
        <div className="absolute top-(--st) left-(--sl) z-30 flex w-[min(21rem,calc(100%-var(--sl)-var(--sr)-8.5rem))] flex-col items-start gap-2">
          {open ? (
            <Card className="relative max-h-[calc(100dvh-var(--st)-var(--sb))] w-full gap-1.5 overflow-y-auto border-l-4 border-l-[#4a90f0] p-3 shadow-lg" onClick={() => setOpen(false)} aria-label="Signal ticket: tap to close">
              <ChevronUp className="text-muted-foreground absolute top-2.5 right-2.5 size-5" aria-hidden />
              {ticketBody}
            </Card>
          ) : (
            <button className="flex h-11 w-full min-w-0 items-center gap-2 rounded-xl border border-l-4 border-l-[#4a90f0] bg-white/95 px-3 text-left text-sm shadow-lg" onClick={() => setOpen(true)} aria-expanded={false} aria-label="Signal ticket: tap for the details">
              <span className="shrink-0 font-mono text-[11px] font-semibold text-[#4a90f0]">
                {Math.min(index, tickets.length)}/{tickets.length}
              </span>
              <span className="min-w-0 flex-1 truncate font-medium">{active ? items : "All signals proven"}</span>
              {dist && <span className="text-muted-foreground shrink-0 font-mono text-xs">{dist}</span>}
              <ChevronDown className="text-muted-foreground size-4 shrink-0" />
            </button>
          )}
          {/* The open ticket covers the stick zone in landscape: the radio and the hint hide under it, and keep their state. */}
          {radio && (
            <div className={open ? "hidden" : "contents"}>
              <Radio key={radio.key} source={radio.source} date={radio.date} text={radio.text} url={radio.url} compact hold={hold} />
            </div>
          )}
          {turnHint && !open && (
            <div className="flex items-center gap-1 rounded-lg bg-white/90 py-0.5 pr-0.5 pl-2.5 text-xs shadow-sm landscape:hidden">
              Turn the screen sideways for a wider view
              <button className="flex size-11 shrink-0 items-center justify-center" onClick={() => setTurnHint(false)} aria-label="Hide this hint">
                <XClose className="size-4" />
              </button>
            </div>
          )}
        </div>
      ) : (
      <Card className="absolute top-3 left-3 z-30 w-[22rem] max-w-[calc(100%-1.5rem)] gap-1.5 border-l-4 border-l-[#4a90f0] p-4 shadow-lg">
        {ticketBody}
      </Card>
      )}

      {/* Radio call */}
      {radio && !touch && <Radio key={radio.key} source={radio.source} date={radio.date} text={radio.text} url={radio.url} />}

      {/* Minimap and buttons. On touch the minimap is smaller and Help is a round button. */}
      <div className={cn("absolute z-30 flex flex-col items-end gap-2", touch ? "top-(--st) right-(--sr)" : "top-3 right-3")}>
        <canvas ref={miniRef} width={touch ? 120 : 196} height={touch ? 120 : 196} className={cn("block rounded-full shadow-lg", touch ? "size-[120px]" : "size-[196px]")} aria-label="Minimap: rooms by state, the ticket marker and its distance" />
        <div className="flex gap-1.5">
          {!touch && (
            <Button variant="outline" size="icon" className="size-9 bg-white/90" onClick={onHelp} aria-label="Controls (F1)" title="Controls (F1)">
              <HelpCircle />
            </Button>
          )}
          {/* On touch the sheet covers this corner in landscape: Leave and the plan chip hide while it is open. */}
          <Button variant="outline" size="sm" className={cn("h-9 bg-white/90", touch && "h-11", touch && sheet && "invisible")} onClick={onExit} title="Leave the game">
            <LogOut01 /> Leave
          </Button>
        </div>
        {/* Touch: the plan chip flows under Leave in portrait. In landscape it sits left of the minimap, where no toast goes. */}
        {touch && <PlanChip building={building} className={cn("min-h-11 max-w-[120px] text-right landscape:absolute landscape:top-0 landscape:right-[calc(100%+0.5rem)] landscape:max-w-none landscape:whitespace-nowrap", sheet && "invisible")} />}
      </div>

      {!locked && !won && hint && (
        <div className="pointer-events-none absolute top-1/2 left-1/2 z-20 -translate-1/2 rounded-xl border bg-white/90 px-3 py-2 text-center text-sm font-medium shadow-sm">
          {touch ? "Left thumb: walk. Right side: drag to look." : "Click the view to look around with the mouse"}
        </div>
      )}

      {/* Prompt and toast, bottom centre. Under 1536 px they sit above the key hints (bottom left), which they would cover.
          On touch they sit above the touch controls, or above the evidence sheet when it is open. */}
      <div
        className={cn(
          "pointer-events-none absolute left-1/2 z-30 flex -translate-x-1/2 flex-col items-center gap-2",
          // Landscape on touch: the toast stops 0.75rem short of the 120 px minimap column on both sides.
          !touch ? "bottom-4 md:max-2xl:bottom-20" : "w-[calc(100%-1.5rem)] max-w-[34rem] landscape:max-w-[calc(100%-2*var(--sr)-16.5rem)]",
          touch && (sheet ? "bottom-[calc(60%+0.5rem)] z-50" : "bottom-[calc(var(--sb)+9rem)]"),
        )}
      >
        {prompt && !(touch && sheet) && <div className="rounded-lg bg-[#4a90f0] px-3 py-1.5 text-sm font-semibold text-white shadow-md">{prompt}</div>}
        {toast && <div role="status" className={cn("max-w-[34rem] rounded-xl border bg-white/95 px-4 py-2 text-center text-sm font-medium shadow-lg", touch && "px-3 text-[13px] leading-snug")}>{toast}</div>}
      </div>

      {/* The sheet covers the action buttons and the stick: the controls hide while it is open. */}
      {touch && engine && !won && !sheet && <TouchControls engine={engine} onPhoto={onPhoto} onHelp={onHelp} />}

      {/* Key hints */}
      {!touch && <div className="absolute bottom-3 left-3 z-20 hidden max-w-[30rem] flex-wrap items-center gap-x-1.5 gap-y-1 rounded-xl border bg-white/90 px-3 py-2 text-xs shadow-sm md:flex">
        {(
          [
            [["W", "A", "S", "D"], "move"],
            [["Shift"], "sprint"],
            [["Space"], "jump"],
            [["E"], "interact"],
            [["T"], "day or night"],
            [["L"], "flashlight"],
            [["P"], "photo"],
            [["F1"], "all controls"],
          ] as const
        ).map(([keys, what]) => (
          <span key={what} className="flex items-center gap-1">
            {keys.map((k) => (
              <kbd key={k} className="rounded border bg-[#f4f3fb] px-1 font-mono text-[11px] leading-4">
                {k}
              </kbd>
            ))}
            <span className="text-muted-foreground mr-1">{what}</span>
          </span>
        ))}
      </div>}

      {won && <WinCard tickets={tickets} brief={brief} onAgain={start} onExit={onExit} onClose={() => setWon(false)} touch={touch} />}
    </>
  );
}

/** Types out the real signal, as the radio call of the yard game. On touch it is a short banner that hides after a few seconds (tap to read again).
 *  `hold`: the evidence sheet or a toast is up and shares the top band, so the banner stays a chip. */
function Radio({ source, date, text, url, compact, hold }: { source: string; date: string; text: string; url: string; compact?: boolean; hold?: boolean }) {
  const [n, setN] = useState(() => (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ? text.length : 0));
  const [shown, setShown] = useState(true);
  useEffect(() => {
    if (!shown) return;
    if (n >= text.length) {
      const t = window.setTimeout(() => setShown(false), compact ? 6000 : 11000);
      return () => clearTimeout(t);
    }
    const t = window.setTimeout(() => setN((x) => x + 2), 22);
    return () => clearTimeout(t);
  }, [n, text.length, shown, compact]);
  const head = `Radio call · new signal · ${source} · public ${date}`;
  if (compact)
    return shown && !hold ? (
      <div className="w-full rounded-xl border-t-4 border-t-[#4a90f0] bg-white/95 px-3 py-2 shadow-lg" role="status" onClick={() => setShown(false)}>
        <div className="truncate font-mono text-[10px] font-semibold tracking-wider text-[#4a90f0] uppercase">
          Radio · {source} · {date}
        </div>
        <p className="mt-0.5 line-clamp-3 font-mono text-xs leading-snug">{text.slice(0, n)}</p>
        {n >= text.length && (
          <div className="-mb-2 text-xs" onClick={(e) => e.stopPropagation()}>
            <ExtLink href={url} className="min-h-11 pr-3">
              Source
            </ExtLink>
          </div>
        )}
      </div>
    ) : (
      <button className="flex h-11 items-center gap-1.5 rounded-lg bg-white/95 px-3 font-mono text-[11px] font-semibold text-[#4a90f0] uppercase shadow-sm disabled:opacity-60" onClick={() => setShown(true)} disabled={hold} aria-label="Read the radio call again">
        Radio call
      </button>
    );
  if (!shown) return null;
  return (
    <div className="absolute top-3 left-1/2 z-30 hidden w-[min(34rem,calc(100%-48rem))] min-w-[22rem] -translate-x-1/2 rounded-xl border-t-4 border-t-[#4a90f0] bg-white/95 px-4 py-3 shadow-lg lg:block" role="status">
      <div className="font-mono text-[11px] font-semibold tracking-wider text-[#4a90f0] uppercase">{head}</div>
      <p className="mt-1 font-mono text-[13px] leading-snug">{text.slice(0, n)}</p>
      {n >= text.length && (
        <div className="mt-1 text-xs">
          <ExtLink href={url}>Source</ExtLink>
        </div>
      )}
    </div>
  );
}

function WinCard({ tickets, brief, onAgain, onExit, onClose, touch }: { tickets: Ticket[]; brief: { card: SignalCard | null; bt: BacktestReport | null }; onAgain: () => void; onExit: () => void; onClose: () => void; touch: boolean }) {
  const b = brief.card?.brief;
  const o = brief.bt?.overall;
  const roles = [...new Set((b?.contacts ?? []).map((c) => c.role))].slice(0, 4);
  const p = b?.price_intel;
  return (
    <div className={cn("absolute inset-0 z-50 flex items-center justify-center bg-[#1c1a33]/35", touch ? "pt-(--st) pr-(--sr) pb-(--sb) pl-(--sl)" : "p-4")} onClick={onClose}>
      <Card className={cn("max-h-full w-[44rem] max-w-full gap-4 overflow-auto p-6 shadow-2xl", touch && "gap-3 overscroll-contain p-4")} onClick={(e) => e.stopPropagation()} role="dialog" aria-label="Shift complete">
        <div>
          <div className="font-mono text-[11px] font-semibold tracking-wider text-[#4a90f0] uppercase">Shift complete · {tickets.length} of {tickets.length} signals proven</div>
          <h2 className={cn("font-rounded mt-1 text-2xl font-medium", touch && "text-xl")}>Each tender had a public signal first</h2>
          <ul className="mt-2 space-y-0.5 text-sm">
            {tickets.map((t) => (
              <li key={t.id} className="flex justify-between gap-3">
                <span className="truncate">{t.title}</span>
                <span className="text-muted-foreground shrink-0 font-mono text-xs leading-5">{days(t.leadDays)} early</span>
              </li>
            ))}
          </ul>
        </div>
        {o && (
          <div className="grid grid-cols-3 gap-3">
            {(
              [
                [days(o.median_lead_days), "median lead time per hit"],
                [pct(o.precision), "precision of the live playbooks"],
                [String(o.hits), "hits in the backtest test period"],
              ] as const
            ).map(([v, l]) => (
              <div key={l} className={cn("rounded-xl border bg-[#f4f3fb] p-3", touch && "p-2")}>
                <div className={cn("font-rounded text-2xl font-medium text-[#4a90f0]", touch && "text-xl")}>{v}</div>
                <div className="text-muted-foreground text-xs">{l}</div>
              </div>
            ))}
          </div>
        )}
        {brief.card && b && (
          <div className="rounded-xl border p-4">
            <div className="font-mono text-[11px] font-semibold tracking-wider text-[#4a90f0] uppercase">
              Supplier brief · {brief.card.week} · rank {brief.card.rank}
            </div>
            <div className="mt-0.5 font-medium">{brief.card.title}</div>
            <div className="mt-3 grid gap-4 text-sm sm:grid-cols-2">
              <div>
                <div className="text-muted-foreground mb-1 text-xs font-medium">Roles to contact</div>
                <ul className="list-disc space-y-0.5 pl-4">
                  {roles.map((r) => (
                    <li key={r}>{r}</li>
                  ))}
                </ul>
              </div>
              <div>
                <div className="text-muted-foreground mb-1 text-xs font-medium">Price intel</div>
                {p && p.p50_eur != null ? (
                  <p>
                    {eur(p.p25_eur)} to {eur(p.p75_eur)}, median {eur(p.p50_eur)}.{p.incumbent ? ` Incumbent: ${p.incumbent}.` : ""}
                  </p>
                ) : (
                  <p className="text-muted-foreground">{p?.note ?? "No price data."}</p>
                )}
              </div>
            </div>
            {!!b.talking_points?.length && (
              <div className="mt-3 text-sm">
                <div className="text-muted-foreground mb-1 text-xs font-medium">Talking points</div>
                <ul className="list-disc space-y-1 pl-4">
                  {b.talking_points.slice(0, 2).map((t) => (
                    <li key={t}>{t}</li>
                  ))}
                </ul>
              </div>
            )}
            <div className="mt-3 text-xs">
              <a className={cn("text-primary underline-offset-2 hover:underline", touch && "inline-flex min-h-11 items-center")} href={`#/signals/${encodeURIComponent(brief.card.card_id)}`}>
                Open the full signal card
              </a>
              <span className="text-muted-foreground"> · window {fmtDate(brief.card.window_start)} to {fmtDate(brief.card.window_end)}</span>
            </div>
          </div>
        )}
        {/* On touch the card scrolls on a short screen: the two buttons stay at its bottom edge. */}
        <div className={cn("flex flex-wrap justify-end gap-2", touch && "bg-card sticky -bottom-4 -mx-4 -mb-4 border-t px-4 py-2")}>
          <Button variant="outline" className={cn(touch && "h-11")} onClick={onExit}>
            Leave the game
          </Button>
          <Button className={cn(touch && "h-11")} onClick={onAgain}>
            Play again
          </Button>
        </div>
      </Card>
    </div>
  );
}

/** The plan source and license, in the frame (Twin) and in the touch HUD. */
export function PlanChip({ building, className }: { building: TwinBuilding; className?: string }) {
  return (
    // The link stretches to the chip height, so a taller chip on touch is a taller target.
    <div className={cn("flex rounded-md bg-white/85 text-[11px] shadow-sm", className)} title={building.plan_license}>
      <ExtLink href={building.plan_source_url} className="px-2 py-0.5">
        <span className="text-muted-foreground">Plan: </span>
        {hostOf(building.plan_source_url)}
      </ExtLink>
    </div>
  );
}

const hostOf = (u: string) => {
  try {
    return new URL(u).hostname;
  } catch {
    return u;
  }
};

const mostCommon = (xs: string[]) => {
  const m = new Map<string, number>();
  for (const x of xs) m.set(x, (m.get(x) ?? 0) + 1);
  return [...m].sort((a, b) => b[1] - a[1])[0]?.[0] ?? null;
};
