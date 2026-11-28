import { Building07 } from "@untitledui/icons";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import { dataOr, useData } from "@/lib/data";

// Placeholder. A later agent builds the 3D twin here from buildings/<id>/building.json, items.json and events.json.
export function Buildings({ id }: { id?: string }) {
  const meta = dataOr(useData("meta.json"), null);
  const building = id ?? meta?.default_building ?? null;
  return (
    <>
      <PageHeader icon={<Building07 />} title="Buildings">
        <p className="text-muted-foreground max-w-3xl text-sm">
          The 3D twin shows a building from its floor plans, with the predicted items in each room and the signals behind them.
        </p>
      </PageHeader>
      <EmptyState image="queue" title="The 3D twin is not built yet">
        {building ? (
          <>
            Building <code className="font-mono">{building}</code> is selected.
          </>
        ) : (
          "No building is selected."
        )}
      </EmptyState>
    </>
  );
}
