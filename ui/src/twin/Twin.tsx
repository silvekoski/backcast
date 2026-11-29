import { Camera01, CursorClick01, HelpCircle, PauseCircle, PlayCircle, User01 } from "@untitledui/icons";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Spinner } from "@/components/ui/spinner";
import { dataUrl } from "@/lib/data";
import { date as fmtDate, human } from "@/lib/format";
import { asset, cn } from "@/lib";
import type { ChainExport, Signal, SupplierProfile, TwinBuilding, TwinEvent, TwinItem, TwinRoom } from "@/types/backcast";
import { C, STATE_COLOR, TwinEngine, type FloorSel } from "./engine";
import { FactsPanel, StateBadge, type FactsTab } from "./FactsPanel";
import { GameHud, PlanChip, type GameApi, type Shift } from "./GameHud";
import { dateRange, dayToMs, itemState, msToDay, RANK, roomState, type ItemState } from "./model";
import { buildTickets } from "./tickets";
import { useTouch } from "./TouchControls";

export type Mode = "replay" | "room" | "walk" | "photo";
const MODES: { id: Mode; label: string; icon: typeof User01 }[] = [
  { id: "replay", label: "Replay", icon: PlayCircle },
  { id: "room", label: "Room", icon: CursorClick01 },
  { id: "walk", label: "Walk", icon: User01 },
  { id: "photo", label: "Photo", icon: Camera01 },
];

export interface TwinParams {
  mode?: Mode;
  t?: string;
  room?: string;
  autoplay?: boolean;
  webgl?: boolean;
  floor?: FloorSel;
}

export interface TwinApi {
  ready: boolean;
  backend: string;
  setDate(d: string): void;
  setMode(m: Mode): void;
  setFloor(f: FloorSel): void;
  setView(v: "top" | "orbit"): void;
  flyTo(roomId: string): Promise<void>;
  openRoom(roomId: string, tab?: FactsTab): Promise<void>;
  playReplay(seconds?: number): Promise<void>;
  walk(keys: string[], ms: number): Promise<void>;
  look(yaw: number, pitch?: number): void;
  roomAtScreen(x: number, y: number): string | null;
  screenOfRoom(roomId: string): { x: number; y: number } | null;
  stats(): Record<string, unknown>;
  /** The field shift game in Walk mode, for scripted takes. */
  game: GameApi;
}

declare global {
  interface Window {
    __twin?: TwinApi;
  }
}

// Under the mode bar (left) and the view row (right). Under 1024 px the view row goes under the mode bar.
// A coarse pointer makes the bar buttons 44 px tall, so the bars are 12 px taller.
const BELOW_BARS = "top-16 pointer-coarse:top-[4.625rem] max-lg:top-[6.75rem] max-lg:pointer-coarse:top-[8.5rem]";

const KIND_COLOR: Record<string, string> = { award: C.good, tender: C.primary, signal: "#8f88cc", construction: C.muted, prior_info: "#8f88cc" };

interface Props {
  building: TwinBuilding;
  items: TwinItem[];
  events: TwinEvent[];
  chains: ChainExport[];
  /** The signals that the items cite (buildings/<id>/signals.json). */
  signals: Signal[];
  suppliers: SupplierProfile[];
  params: TwinParams;
}

export function Twin({ building, items, events, chains, signals: itemSignals, suppliers, params }: Props) {
  const hostRef = useRef<HTMLDivElement>(null);
  const labelsRef = useRef<HTMLDivElement>(null);
  const tipRef = useRef<HTMLDivElement>(null);
  const miniRef = useRef<HTMLCanvasElement>(null);
  const engineRef = useRef<TwinEngine | null>(null);
  const [range] = useState(() => dateRange(items, events));
  const [day, setDay] = useState(() => (params.t && /^\d{4}-\d{2}-\d{2}$/.test(params.t) ? params.t : params.autoplay ? range[0] : range[1]));
  const [mode, setModeState] = useState<Mode>(params.mode ?? "replay");
  const [view, setView] = useState<"top" | "orbit">("top");
  const [floor, setFloor] = useState<FloorSel>(() => {
    const r = building.rooms.find((x) => x.room_id === params.room);
    if (r) return r.floor;
    if (params.floor === "all" || building.floors.some((f) => f.floor === params.floor)) return params.floor!;
    // Start on the floor with the most published tenders.
    const count = new Map<number, number>();
    for (const i of items) {
      const f = building.rooms.find((x) => x.room_id === i.room_id)?.floor;
      if (f != null && i.timeline.tender_published) count.set(f, (count.get(f) ?? 0) + 1);
    }
    return [...count].sort((a, b) => b[1] - a[1])[0]?.[0] ?? building.floors[0]?.floor ?? 1;
  });
  const [selected, setSelected] = useState<{ roomId: string; itemId?: string; tab: FactsTab } | null>(null);
  const setHover = useRef<(room: TwinRoom | null) => void>(() => undefined);
  const [status, setStatus] = useState<{ ready: boolean; backend?: string; error?: string }>({ ready: false });
  const [help, setHelp] = useState(false);
  const [locked, setLocked] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [webgl, setWebgl] = useState(!!params.webgl);
  const touch = useTouch();
  const prevMode = useRef<Mode>("replay");
  const [exitHint, setExitHint] = useState(false);
  const hintTimer = useRef(0);
  // Photo mode hides every control: a tap or a key that enters it shows the way out for 2 s. Scripts and the URL get a clean frame.
  const showExitHint = useCallback(() => {
    setExitHint(true);
    window.clearTimeout(hintTimer.current);
    hintTimer.current = window.setTimeout(() => setExitHint(false), 2000);
  }, []);
  const exitPhoto = useCallback(() => setModeState((m) => (m === "photo" ? (prevMode.current === "photo" ? "replay" : prevMode.current) : m)), []);
  const play = useRef<{ stop: boolean } | null>(null);

  const byRoom = useMemo(() => {
    const m = new Map<string, TwinItem[]>();
    for (const i of items) m.set(i.room_id, [...(m.get(i.room_id) ?? []), i]);
    return m;
  }, [items]);
  const signals = useMemo(() => {
    const m = new Map<string, Signal>();
    for (const s of itemSignals) m.set(s.signal_id, s);
    for (const c of chains) for (const s of c.signals) m.set(s.signal_id, s);
    return m;
  }, [chains, itemSignals]);
  const rState = useCallback((id: string): ItemState => roomState(byRoom.get(id) ?? [], day), [byRoom, day]);
  const tickets = useMemo(() => buildTickets(building, items, chains, signals), [building, items, chains, signals]);
  const gameApi = useRef<GameApi | null>(null);
  const shift = useRef<Shift | null>(null);

  const openRoom = useCallback((room: TwinRoom, itemId?: string, tab: FactsTab = "items") => {
    setSelected({ roomId: room.room_id, itemId, tab });
  }, []);

  // ---------- engine ----------
  useEffect(() => {
    const host = hostRef.current;
    const labels = labelsRef.current;
    if (!host || !labels) return;
    setStatus({ ready: false });
    const engine = new TwinEngine(host, labels, building, items, (f) => dataUrl(`buildings/${building.building_id}/${f}`), {
      hover: (room, x, y) => {
        setHover.current(room);
        if (tipRef.current) tipRef.current.style.transform = `translate(${x + 14}px, ${y + 14}px)`;
      },
      select: (room, itemId, tab) => openRoom(room, itemId, tab),
      lock: setLocked,
      lost: () => setWebgl(true),
      floor: (f) => setFloor(f),
    }, { webgl, floor, day });
    engineRef.current = engine;
    // A disposed engine (StrictMode runs this effect twice in dev) also settles: only the current one sets the status.
    engine.ready.then(
      () => engineRef.current === engine && setStatus({ ready: true, backend: engine.backend }),
      (e: unknown) => engineRef.current === engine && setStatus({ ready: false, error: e instanceof Error ? e.message : String(e) }),
    );
    return () => {
      engine.dispose();
      engineRef.current = null;
    };
    // The engine is built once per building. Later changes go through its methods.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [building, items, webgl]);

  useEffect(() => {
    engineRef.current?.setDate(day);
  }, [day, status.ready]);
  useEffect(() => {
    if (status.ready) engineRef.current?.setFloor(floor);
  }, [floor, status.ready]);
  useEffect(() => {
    engineRef.current?.setSelected(selected?.roomId ?? null);
  }, [selected?.roomId, status.ready]);
  // A room opened on another floor brings its floor up (the engine shows it too), so the floor buttons stay true.
  useEffect(() => {
    const f = building.rooms.find((r) => r.room_id === selected?.roomId)?.floor;
    if (f != null) setFloor((cur) => (cur === "all" || cur === f ? cur : f));
  }, [selected?.roomId, building.rooms]);
  // A floor change closes the facts of a room on another floor.
  useEffect(() => {
    setSelected((s) => {
      const f = s && building.rooms.find((r) => r.room_id === s.roomId)?.floor;
      return s && floor !== "all" && f !== floor ? null : s;
    });
  }, [floor, building.rooms]);
  useEffect(() => {
    // 22rem panel plus its 0.75rem margin.
    engineRef.current?.setInset(selected && mode !== "walk" && mode !== "photo" ? 364 : 0);
  }, [selected, mode, status.ready]);
  useEffect(() => {
    const e = engineRef.current;
    if (!e || !status.ready) return;
    if (mode === "walk") {
      e.minimap = miniRef.current;
      e.setView("walk");
    } else if (mode === "photo") {
      // Wait for the full-screen layout, then frame the shot.
      const t = setTimeout(() => void e.photo().then(() => setView("orbit")), 80);
      return () => clearTimeout(t);
    } else e.setView(view);
  }, [mode, view, status.ready]);

  const setMode = useCallback(
    (m: Mode) => {
      setModeState((cur) => {
        if (m === "photo" && cur !== "photo") prevMode.current = cur;
        return m;
      });
      setHelp(false);
      if (m === "room" && !selected) {
        // Open the room with the highest state and the most items.
        const best = [...building.rooms].sort((a, b) => RANK[rState(b.room_id)] - RANK[rState(a.room_id)] || (byRoom.get(b.room_id)?.length ?? 0) - (byRoom.get(a.room_id)?.length ?? 0))[0];
        if (best) {
          openRoom(best);
          void engineRef.current?.flyTo(best.room_id);
        }
      }
    },
    [selected, building.rooms, rState, byRoom, openRoom],
  );

  const playReplay = useCallback(
    (seconds = 16) =>
      new Promise<void>((done) => {
        if (play.current) play.current.stop = true;
        const token = { stop: false };
        play.current = token;
        setPlaying(true);
        const a = dayToMs(range[0]);
        const b = dayToMs(range[1]);
        const t0 = performance.now();
        const tick = () => {
          if (token.stop) return done();
          const t = Math.min(1, (performance.now() - t0) / (seconds * 1000));
          setDay(msToDay(a + (b - a) * t));
          if (t < 1) requestAnimationFrame(tick);
          else {
            play.current = null;
            setPlaying(false);
            done();
          }
        };
        requestAnimationFrame(tick);
      }),
    [range],
  );
  const stopReplay = () => {
    if (play.current) play.current.stop = true;
    play.current = null;
    setPlaying(false);
  };

  // URL params and the scripting API, once the engine is ready.
  const api = useRef<TwinApi | null>(null);
  api.current = {
    ready: status.ready,
    backend: status.backend ?? "",
    setDate: (d) => setDay(d),
    setMode,
    setFloor,
    setView: (v) => {
      setView(v);
      if (mode === "walk" || mode === "photo") setModeState("replay");
    },
    flyTo: (id) => engineRef.current?.flyTo(id) ?? Promise.resolve(),
    openRoom: (id, tab = "items") => {
      const room = building.rooms.find((r) => r.room_id === id);
      if (!room) return Promise.resolve();
      openRoom(room, undefined, tab);
      return engineRef.current?.flyTo(id) ?? Promise.resolve();
    },
    playReplay,
    walk: (keys, ms) => engineRef.current?.hold(keys, ms) ?? Promise.resolve(),
    look: (yaw, pitch) => engineRef.current?.look(yaw, pitch),
    roomAtScreen: (x, y) => engineRef.current?.roomAtScreen(x, y) ?? null,
    screenOfRoom: (id) => engineRef.current?.screenOfRoom(id) ?? null,
    stats: () => engineRef.current?.stats() ?? {},
    game: {
      start: async () => {
        setMode("walk");
        await until(() => gameApi.current?.state().floor !== undefined);
        await gameApi.current?.start();
      },
      teleport: (id) => gameApi.current?.teleport(id),
      walkTo: (id, s) => gameApi.current?.walkTo(id, s) ?? Promise.resolve(),
      setNight: (on) => gameApi.current?.setNight(on),
      state: () => gameApi.current?.state() ?? {},
      route: (id) => gameApi.current?.route(id) ?? [],
    },
  };
  const applied = useRef(false);
  useEffect(() => {
    if (!status.ready || applied.current) return;
    applied.current = true; // a WebGL 2 rebuild keeps the current state, it does not replay the URL
    const room = building.rooms.find((r) => r.room_id === params.room);
    if (room) {
      if (params.mode !== "walk") openRoom(room);
      void engineRef.current?.flyTo(room.room_id, false);
    } else if (params.mode === "room") setMode("room");
    if (params.autoplay) void playReplay();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status.ready]);
  useEffect(() => {
    // A proxy keeps window.__twin on the latest callbacks without re-binding.
    window.__twin = new Proxy({} as TwinApi, { get: (_, k) => api.current?.[k as keyof TwinApi] });
    return () => {
      delete window.__twin;
    };
  }, []);

  // ---------- keys ----------
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement | null)?.closest?.("input, textarea, select")) return;
      if (e.code === "F1") {
        e.preventDefault();
        setHelp((h) => !h);
      } else if (e.code === "KeyP" && !e.metaKey && !e.ctrlKey) {
        setModeState((m) => {
          if (m === "photo") return prevMode.current === "photo" ? "replay" : prevMode.current;
          prevMode.current = m;
          showExitHint();
          return "photo";
        });
      } else if (e.code === "Escape") {
        exitPhoto();
        setHelp(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [exitPhoto, showExitHint]);

  // On a phone the page behind the full-screen game must not scroll or bounce.
  useEffect(() => {
    if (!touch || (mode !== "walk" && mode !== "photo")) return;
    const html = document.documentElement.style;
    html.overflow = "hidden";
    html.overscrollBehavior = "none";
    return () => {
      html.overflow = "";
      html.overscrollBehavior = "";
    };
  }, [touch, mode]);

  const room = selected ? building.rooms.find((r) => r.room_id === selected.roomId) : undefined;
  const floorName = (f: number) => building.floors.find((x) => x.floor === f)?.name ?? `Floor ${f}`;
  const photo = mode === "photo";
  const walk = mode === "walk";
  const span = dayToMs(range[1]) - dayToMs(range[0]) || 1;
  const pos = (d: string) => Math.max(0, Math.min(1, (dayToMs(d) - dayToMs(range[0])) / span));
  const totalDays = Math.round(span / 86_400_000);
  const dayIndex = Math.round(pos(day) * totalDays);
  const counts = useMemo(() => {
    const c: Record<ItemState, number> = { hidden: 0, predicted: 0, signal: 0, tender: 0, awarded: 0 };
    for (const i of items) c[itemState(i, day)]++;
    return c;
  }, [items, day]);

  return (
    <div
      className={cn(
        "relative overflow-hidden bg-[#eeecf8] select-none",
        photo || walk ? "fixed inset-0 z-[60] touch-none [-webkit-touch-callout:none]" : "h-[calc(100dvh-12.5rem)] min-h-[520px] rounded-2xl border",
      )}
      onPointerDown={photo ? showExitHint : undefined}
    >
      <div ref={hostRef} className="absolute inset-0" />
      <div ref={labelsRef} className={cn("pointer-events-none absolute inset-0 overflow-hidden", photo && "hidden")} />

      {!status.ready && (
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-4 bg-[#eeecf8]">
          <img src={asset("backcast.svg")} alt="Backcast" className="h-7 w-auto" />
          {status.error ? (
            <div className="flex max-w-md flex-col items-center gap-1 text-center text-sm">
              <p className="text-bad">The 3D view needs WebGPU or WebGL 2, and this browser did not start either.</p>
              <details className="text-muted-foreground text-xs">
                <summary className="cursor-pointer">Technical details</summary>
                <code className="font-mono">{status.error}</code>
              </details>
            </div>
          ) : (
            <div className="text-muted-foreground flex items-center gap-2 text-sm">
              <Spinner /> Loading the floor plans
            </div>
          )}
        </div>
      )}

      {/* Plan attribution: inside the frame, and in photo mode, because the deck and cover shots carry the plan. The touch game HUD has its own. */}
      {status.ready && !(walk && touch) && <PlanChip building={building} className={cn("absolute right-3 z-20 pointer-coarse:min-h-11", photo || walk ? "bottom-3" : "bottom-[5.75rem]", photo && touch && "right-(--sr) bottom-(--sb)")} />}
      {/* A phone has no P or Esc key: on touch the way out stays on screen. */}
      {photo && (
        <button
          onClick={exitPhoto}
          aria-hidden={!(exitHint || touch)}
          tabIndex={exitHint || touch ? 0 : -1}
          className={cn(
            "absolute top-3 left-1/2 z-30 -translate-x-1/2 cursor-pointer rounded-xl border bg-white/90 px-3 py-1.5 text-sm shadow-sm transition-opacity duration-300",
            touch && "top-(--st) py-3",
            exitHint || touch ? "opacity-100" : "pointer-events-none opacity-0",
          )}
        >
          {touch ? "Exit photo mode" : "Exit photo mode (P or Esc)"}
        </button>
      )}

      {status.ready && !photo && (
        <>
          <HoverTip bind={setHover} tipRef={tipRef} walk={mode === "walk"} rState={rState} />

          {/* Modes */}
          <div className={cn("absolute top-3 left-3 z-30 flex flex-wrap items-center gap-2", walk && "hidden")}>
            <div role="tablist" aria-label="Twin mode" className="flex gap-1 rounded-xl border bg-white/90 p-1 shadow-sm backdrop-blur">
              {MODES.map((m) => (
                <button
                  key={m.id}
                  role="tab"
                  aria-selected={mode === m.id}
                  onClick={() => {
                    setMode(m.id);
                    if (m.id === "photo") showExitHint();
                  }}
                  title={m.id === "photo" ? "Photo mode (P)" : undefined}
                  className={cn(
                    "text-muted-foreground hover:text-foreground flex h-8 cursor-pointer items-center gap-1.5 rounded-lg px-2.5 text-sm font-medium whitespace-nowrap pointer-coarse:h-11 [&_svg]:size-4 max-sm:[&_svg]:hidden",
                    mode === m.id && "bg-primary hover:text-primary-foreground text-white shadow-sm",
                  )}
                >
                  <m.icon aria-hidden />
                  {m.label}
                </button>
              ))}
            </div>
          </div>

          {/* View and floors */}
          {/* Under 1024 px the mode bar and this row may not fit on one line (iPhone SE landscape is 667 px, and a notch inset narrows a wider phone), so this row goes under it. */}
          <div className={cn("absolute top-3 right-3 z-30 flex items-center gap-2 max-lg:top-[3.75rem] max-lg:pointer-coarse:top-[4.625rem]", walk && "hidden")}>
            {mode !== "walk" && (
              <div className="flex gap-1 rounded-xl border bg-white/90 p-1 shadow-sm backdrop-blur" aria-label="Camera">
                {(["top", "orbit"] as const).map((v) => (
                  <button
                    key={v}
                    aria-pressed={view === v}
                    onClick={() => setView(v)}
                    className={cn("text-muted-foreground hover:text-foreground h-8 cursor-pointer rounded-lg px-2.5 text-sm font-medium pointer-coarse:h-11 pointer-coarse:min-w-11", view === v && "bg-muted text-foreground")}
                  >
                    {v === "top" ? "Top" : "3D"}
                  </button>
                ))}
              </div>
            )}
            <div className="flex gap-1 rounded-xl border bg-white/90 p-1 shadow-sm backdrop-blur" aria-label="Floors">
              {(mode === "walk" ? [] : (["all"] as FloorSel[])).concat(building.floors.map((f) => f.floor)).map((f) => (
                <button
                  key={String(f)}
                  aria-pressed={floor === f}
                  title={f === "all" ? "All floors, spread apart" : floorName(f)}
                  onClick={() => setFloor(f)}
                  className={cn("text-muted-foreground hover:text-foreground h-8 min-w-8 cursor-pointer rounded-lg px-2 text-sm font-medium pointer-coarse:h-11 pointer-coarse:min-w-11", floor === f && "bg-muted text-foreground")}
                >
                  {f === "all" ? "All" : f}
                </button>
              ))}
            </div>
            <Button variant="outline" size="icon" className="size-10 bg-white/90 pointer-coarse:size-11" onClick={() => setHelp((h) => !h)} aria-label="Controls (F1)" title="Controls (F1)">
              <HelpCircle />
            </Button>
          </div>

          {/* Room facts */}
          {room && (
            <div className={cn("absolute z-30 flex", walk && touch ? "inset-x-0 bottom-0 z-40 mx-auto h-[60%] max-w-[42rem]" : walk ? "top-[16.5rem] bottom-16 right-3" : cn("bottom-28 right-3", BELOW_BARS))}>
              <FactsPanel
                key={`${room.room_id}:${selected?.itemId ?? ""}`}
                room={room}
                floorName={floorName(room.floor)}
                items={byRoom.get(room.room_id) ?? []}
                events={events}
                day={day}
                tab={selected!.tab}
                onTab={(tab) => setSelected((s) => s && { ...s, tab })}
                focusItem={selected?.itemId}
                signals={signals}
                chains={chains}
                suppliers={suppliers}
                onClose={() => setSelected(null)}
                sheet={walk && touch}
              />
            </div>
          )}

          {/* Field shift game HUD */}
          {walk && (
            <GameHud
              engine={engineRef.current}
              building={building}
              tickets={tickets}
              day={day}
              end={range[1]}
              setDay={setDay}
              openEvidence={(roomId, itemId) => {
                const r = building.rooms.find((x) => x.room_id === roomId);
                if (r) openRoom(r, itemId, "evidence");
              }}
              apiRef={gameApi}
              miniRef={miniRef}
              shift={shift}
              floorName={floorName(typeof floor === "number" ? floor : 1)}
              locked={locked}
              onHelp={() => setHelp((h) => !h)}
              onExit={() => setMode("replay")}
              touch={touch}
              sheet={!!room}
              onPhoto={() => {
                setMode("photo");
                showExitHint();
              }}
            />
          )}
          {mode !== "walk" && view === "top" && !room && (
            <div className={cn("text-muted-foreground pointer-events-none absolute left-3 z-20 rounded-lg bg-white/80 px-2 py-1 text-xs", BELOW_BARS)}>
              {touch ? "Drag to pan. Pinch to zoom. Tap a room for its facts." : "Drag to pan. Wheel to zoom. Click a room for its facts."}
            </div>
          )}

          {/* Controls overlay (F1) */}
          {help && (
            <div className="absolute inset-0 z-40 flex items-center justify-center bg-[#1c1a33]/20" onClick={() => setHelp(false)}>
              <Card className="max-h-[90%] w-[26rem] max-w-[90%] overflow-y-auto overscroll-contain p-5" onClick={(e) => e.stopPropagation()}>
                <h3 className="font-rounded mb-3 text-lg font-medium">Controls</h3>
                <dl className="grid grid-cols-[8rem_1fr] gap-x-3 gap-y-1.5 text-sm">
                  {(walk ? (touch ? TOUCH_KEYS : GAME_KEYS) : VIEW_KEYS).map(([k, v]) => (
                    <div key={k} className="contents">
                      <dt className="font-mono text-xs leading-5">{k}</dt>
                      <dd>{v}</dd>
                    </div>
                  ))}
                </dl>
                {walk && (
                  <p className="text-muted-foreground mt-3 border-t pt-2 text-xs">
                    3D assets: "Spruce" by randum (CC BY 4.0), the Microsoft Rocketbox technician (MIT), Poly Haven textures (CC0). See CREDITS.md.
                  </p>
                )}
              </Card>
            </div>
          )}

          {/* Legend */}
          <div className={cn("absolute bottom-[5.75rem] left-3 z-20 flex flex-wrap gap-x-3 gap-y-1 rounded-lg bg-white/85 px-2.5 py-1.5 text-xs shadow-sm", walk && "hidden")}>
            {(["predicted", "signal", "tender", "awarded"] as const).map((s) => (
              <span key={s} className="flex items-center gap-1.5">
                <span
                  className={cn("size-2.5 rounded-sm", s === "predicted" && "opacity-50", s === "signal" && "border-2 bg-transparent")}
                  style={s === "signal" ? { borderColor: STATE_COLOR[s] } : { background: STATE_COLOR[s] }}
                />
                {human(STATE_LABEL_SHORT[s])} <span className="text-muted-foreground font-mono">{counts[s]}</span>
              </span>
            ))}
          </div>

          {/* Time slider and event strip */}
          <div className={cn("absolute right-3 bottom-3 left-3 z-30 flex items-center gap-3 rounded-2xl border bg-white/92 px-3 py-2 shadow-sm backdrop-blur", walk && "hidden")}>
            <Button
              variant="outline"
              size="icon"
              className="size-10 pointer-coarse:size-11"
              onClick={() => (playing ? stopReplay() : void playReplay())}
              aria-label={playing ? "Pause the replay" : "Play the replay"}
            >
              {playing ? <PauseCircle /> : <PlayCircle />}
            </Button>
            <div className="w-28 shrink-0">
              <div className="font-mono text-sm font-medium tabular-nums">{day}</div>
              <div className="text-muted-foreground text-[11px]">{fmtDate(day)}</div>
            </div>
            <div className="relative min-w-0 flex-1 pt-4">
              <div className="absolute inset-x-0 top-0 h-4">
                {events.map((e, k) => (
                  <button
                    key={k}
                    title={`${e.date}: ${e.title}`}
                    aria-label={`${e.date}: ${e.title}`}
                    onClick={() => setDay(e.date)}
                    className={cn("absolute top-0 h-3.5 w-1.5 -translate-x-1/2 cursor-pointer rounded-full transition-opacity", e.date > day && "opacity-30")}
                    style={{ left: `${pos(e.date) * 100}%`, background: KIND_COLOR[e.kind] ?? C.muted }}
                  />
                ))}
              </div>
              <input
                type="range"
                min={0}
                max={totalDays}
                value={dayIndex}
                onChange={(e) => {
                  stopReplay();
                  setDay(msToDay(dayToMs(range[0]) + Number(e.target.value) * 86_400_000));
                }}
                aria-label="Date"
                className="accent-primary block w-full cursor-pointer"
              />
              <div className="text-muted-foreground flex justify-between font-mono text-[10px]">
                <span>{range[0]}</span>
                <span>{range[1]}</span>
              </div>
            </div>
            <Badge className="hidden shrink-0 lg:inline-flex" title="Graphics backend">
              {status.backend}
            </Badge>
          </div>
        </>
      )}
    </div>
  );
}

/** The hovered room. It keeps its own state, so a hover change re-renders only this tip and not the whole twin. */
function HoverTip({ bind, tipRef, walk, rState }: { bind: React.RefObject<(room: TwinRoom | null) => void>; tipRef: React.RefObject<HTMLDivElement | null>; walk: boolean; rState: (id: string) => ItemState }) {
  const [hover, setHover] = useState<TwinRoom | null>(null);
  useEffect(() => {
    bind.current = (room) => setHover((h) => (h?.room_id === room?.room_id ? h : room));
    return () => {
      bind.current = () => undefined;
    };
  }, [bind]);
  return (
    <div ref={tipRef} className={cn("pointer-events-none absolute top-0 left-0 z-20 rounded-lg border bg-white/95 px-2.5 py-1.5 text-sm shadow-md", (!hover || walk) && "hidden")}>
      {hover && (
        <>
          <div className="font-medium">{hover.label}</div>
          <div className="text-muted-foreground flex items-center gap-1.5 text-xs">
            {human(hover.room_type)}
            {rState(hover.room_id) !== "hidden" && <StateBadge state={rState(hover.room_id)} />}
          </div>
        </>
      )}
    </div>
  );
}

const VIEW_KEYS = [
  ["Drag", "Pan from above, orbit in 3D"],
  ["Right drag", "Turn from above, pan in 3D"],
  ["Wheel", "Zoom at the pointer"],
  ["Click a room", "Open its facts"],
  ["P", "Photo mode (hides the controls)"],
  ["F1", "This overlay"],
] as const;

// The field shift game (yard-simulation controls table).
const GAME_KEYS = [
  ["W A S D", "Move (up and down arrows too)"],
  ["Left, right", "Turn the view (no mouse needed)"],
  ["Mouse", "Look (click to capture, Esc to release)"],
  ["Shift", "Sprint"],
  ["Space", "Jump (small)"],
  ["E", "Open the evidence in a ring, else inspect the item in front"],
  ["Blue ring", "Stand still in it to open the evidence chain of the ticket"],
  ["Lavender ring", "Lift to the floor of the ticket, or the next floor"],
  ["T", "Day or night"],
  ["L", "Flashlight"],
  ["P", "Photo mode (hides the HUD)"],
  ["F1", "This overlay"],
] as const;

// The same game with the touch controls (TouchControls.tsx).
const TOUCH_KEYS = [
  ["Left stick", "Walk. Push it to the rim to run."],
  ["Drag right side", "Turn and tilt the camera"],
  ["Pinch", "Camera distance"],
  ["E", "Open the evidence in a ring, else inspect the item in front"],
  ["Jump", "Jump (small)"],
  ["Bulb", "Flashlight"],
  ["Moon", "Day or night"],
  ["Camera", "Photo mode (tap Exit photo mode at the top to leave)"],
  ["Blue ring", "Stand still in it to open the evidence chain of the ticket"],
  ["Lavender ring", "Lift to the floor of the ticket, or the next floor"],
  ["Ticket", "Tap it for the details"],
] as const;

/** Resolves when `ok()` holds, or after 15 s. */
const until = (ok: () => boolean) =>
  new Promise<void>((done) => {
    const t0 = performance.now();
    const tick = () => (ok() || performance.now() - t0 > 15000 ? done() : setTimeout(tick, 50));
    tick();
  });

const STATE_LABEL_SHORT: Record<Exclude<ItemState, "hidden">, string> = {
  predicted: "predicted",
  signal: "signal public",
  tender: "tender published",
  awarded: "awarded",
};
