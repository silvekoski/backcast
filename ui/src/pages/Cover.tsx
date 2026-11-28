import { asset } from "@/lib";

// Placeholder for the cover image route (#/cover). A later agent builds it.
export function Cover() {
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center gap-4 p-6">
      <img src={asset("backcast.svg")} alt="Backcast" className="h-12 w-auto" />
      <p className="text-muted-foreground text-sm">Cover placeholder.</p>
    </main>
  );
}
