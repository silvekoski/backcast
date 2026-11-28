import { asset } from "@/lib";

// Placeholder for the slide deck route (#/deck). A later agent builds it.
export function Deck() {
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center gap-4 p-6">
      <img src={asset("backcast.svg")} alt="Backcast" className="h-10 w-auto" />
      <p className="text-muted-foreground text-sm">Deck placeholder.</p>
    </main>
  );
}
