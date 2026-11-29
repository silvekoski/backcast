import { Building07 } from "@untitledui/icons";
import { lazy, Suspense, useEffect, useState } from "react";
import { ExtLink, Loaded } from "@/components/app/bits";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import { Spinner } from "@/components/ui/spinner";
import { dataOr, dataUrl, useData } from "@/lib/data";
import { useRoute } from "@/lib/router";
import type { Mode, TwinParams } from "@/twin/Twin";

// three.js is large, so the twin loads only on this page.
const Twin = lazy(() => import("@/twin/Twin").then((m) => ({ default: m.Twin })));

const MODES = ["replay", "room", "walk", "photo"];
const NONE: never[] = []; // stable empty list, so a missing file does not rebuild the engine on each render

/** Building id: ?b=, then the route segment, then meta.json default_building, then buildings/index.json. */
function useBuildingId(fromRoute: string | undefined, fromQuery: string | null) {
  const meta = useData("meta.json");
  const [index, setIndex] = useState<string[] | null>(null);
  const direct = fromQuery ?? fromRoute ?? (meta.status === "ready" ? meta.data.default_building : null) ?? null;
  const needIndex = !direct && meta.status !== "loading";
  useEffect(() => {
    if (!needIndex) return;
    fetch(dataUrl("buildings/index.json"), { headers: { Accept: "application/json" } })
      .then((r) => ((r.headers.get("content-type") ?? "").includes("json") ? r.json() : []))
      .then((x: unknown) => setIndex(Array.isArray(x) ? x.map(String) : []))
      .catch(() => setIndex([]));
  }, [needIndex]);
  return { id: direct ?? index?.[0] ?? null, settled: !!direct || index !== null };
}

export function Buildings({ id }: { id?: string }) {
  const q = new URLSearchParams(useRoute().split("?")[1] ?? "");
  const { id: building, settled } = useBuildingId(id, q.get("b"));
  const base = `buildings/${building ?? "_"}` as const;
  const b = useData(building ? (`${base}/building.json` as const) : null);
  const itemsS = useData(building ? (`${base}/items.json` as const) : null);
  const eventsS = useData(building ? (`${base}/events.json` as const) : null);
  const items = dataOr(itemsS, NONE);
  const events = dataOr(eventsS, NONE);
  // Only the chains and signals that this building cites (export.py building_evidence), not all of chains.json and cards.json.
  const chains = dataOr(useData(building ? (`${base}/chains.json` as const) : null), NONE);
  const signals = dataOr(useData(building ? (`${base}/signals.json` as const) : null), NONE);
  const suppliers = dataOr(useData("suppliers.json"), NONE);
  const mode = q.get("mode");
  const params: TwinParams = {
    mode: MODES.includes(mode ?? "") ? (mode as Mode) : undefined,
    t: q.get("t") ?? undefined,
    room: q.get("room") ?? undefined,
    autoplay: q.get("autoplay") === "1",
    webgl: q.get("renderer") === "webgl",
    floor: q.get("floor") === "all" ? "all" : q.get("floor") ? Number(q.get("floor")) : undefined,
  };

  return (
    <>
      <PageHeader icon={<Building07 />} title="Buildings">
        <p className="text-muted-foreground max-w-3xl text-sm">
          {b.status === "ready"
            ? `${b.data.name}, ${b.data.buyer_name}. The floor plans with the predicted items in each room, and the signals and tenders behind them.`
            : "The 3D twin shows a building from its floor plans, with the predicted items in each room and the signals behind them."}
        </p>
      </PageHeader>
      {!building ? (
        settled ? (
          <EmptyState image="queue" title="No building yet">
            No building is in the export. Run <code className="font-mono">backcast export ui</code> to write one.
          </EmptyState>
        ) : (
          <div className="flex justify-center py-16">
            <Spinner />
          </div>
        )
      ) : (
        <Loaded state={b}>
          {(data) =>
            itemsS.status === "loading" || eventsS.status === "loading" ? (
              <div className="flex justify-center py-16">
                <Spinner />
              </div>
            ) : (
            <>
              <Suspense
                fallback={
                  <div className="flex h-[calc(100dvh-12.5rem)] min-h-[520px] items-center justify-center rounded-2xl border bg-[#eeecf8]">
                    <Spinner />
                  </div>
                }
              >
                <Twin key={data.building_id} building={data} items={items} events={events} chains={chains} signals={signals} suppliers={suppliers} params={params} />
              </Suspense>
              <p className="text-muted-foreground -mt-2 text-xs">
                Plan source: <ExtLink href={data.plan_source_url} />. {data.plan_license}
              </p>
            </>
            )
          }
        </Loaded>
      )}
    </>
  );
}
