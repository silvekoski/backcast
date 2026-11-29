import { useEffect, useState } from "react";
import { asset } from "@/lib";
import type {
  BacktestReport,
  BudgetReport,
  Case,
  ChainExport,
  ExportMeta,
  FunnelExport,
  PlaybookExport,
  Signal,
  SignalCard,
  SupplierProfile,
  TwinBuilding,
  TwinEvent,
  TwinItem,
} from "@/types/backcast";

/** The export files (engine/backcast/models.py EXPORT_MODELS) and their types. */
export type Files = {
  "meta.json": ExportMeta;
  "backtest.json": BacktestReport;
  "playbooks.json": PlaybookExport[];
  "cards.json": SignalCard[];
  "chains.json": ChainExport[];
  "funnel.json": FunnelExport[];
  "cases.json": Case[];
  "suppliers.json": SupplierProfile[];
  "budget.json": BudgetReport;
} & Record<`buildings/${string}/building.json`, TwinBuilding> &
  Record<`buildings/${string}/items.json`, TwinItem[]> &
  Record<`buildings/${string}/events.json`, TwinEvent[]> &
  Record<`buildings/${string}/signals.json`, Signal[]> &
  Record<`buildings/${string}/chains.json`, ChainExport[]>;

export type DataFile = keyof Files;

export type DataState<T> =
  | { status: "loading" }
  | { status: "missing"; file: string }
  | { status: "error"; file: string; message: string }
  | { status: "ready"; data: T };

const API = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/+$/, "");

/** Static JSON next to the app, or the read API (GET <api>/data/<file>) when VITE_API_URL is set. */
export const dataUrl = (file: string) => (API ? `${API}/data/${file}` : asset(`data/${file}`));

const isList = (file: string) => !/(meta|backtest|budget|building)\.json$/.test(file);

class Missing extends Error {}

const cache = new Map<string, Promise<unknown>>();

/** Load one export file. Throws `Missing` when the file is absent, Error when it is malformed. Cached per session. */
export function load<F extends DataFile>(file: F): Promise<Files[F]> {
  let p = cache.get(file);
  if (!p) {
    p = fetch(dataUrl(file), { headers: { Accept: "application/json" } }).then(async (r) => {
      // A dev server answers unknown paths with index.html, so a non-JSON body also means "missing".
      if (r.status === 404 || !(r.headers.get("content-type") ?? "").includes("json")) throw new Missing(file);
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const data: unknown = await r.json();
      // Trust boundary: check the top-level shape so a bad export shows an error, not a crash.
      if (isList(file) !== Array.isArray(data) || data === null || typeof data !== "object") throw new Error("Unexpected JSON shape");
      return data;
    });
    cache.set(file, p);
  }
  return p as Promise<Files[F]>;
}

export function useData<F extends DataFile>(file: F | null): DataState<Files[F]> {
  const [state, setState] = useState<DataState<Files[F]>>({ status: "loading" });
  useEffect(() => {
    if (!file) return;
    let live = true;
    setState({ status: "loading" });
    load(file).then(
      (data) => live && setState({ status: "ready", data }),
      (e: unknown) =>
        live && setState(e instanceof Missing ? { status: "missing", file } : { status: "error", file, message: e instanceof Error ? e.message : String(e) }),
    );
    return () => {
      live = false;
    };
  }, [file]);
  return state;
}

/** Ready data or a fallback, for optional files (names, links) that must not block a page. */
export const dataOr = <T,>(s: DataState<T>, fallback: T): T => (s.status === "ready" ? s.data : fallback);

export const isSynthetic = (x: unknown) => typeof x === "object" && x !== null && (x as { synthetic?: unknown }).synthetic === true;
