import { useEffect, useState } from "react";
import { Spinner } from "@/components/ui/spinner";
import { useDeckData } from "@/deck/data";
import { Fit } from "@/deck/Fit";
import { H, Slide, W } from "@/deck/Slide";
import { SLIDES } from "@/deck/slides";
import { useRoute } from "@/lib/router";

/**
 * The slide deck (spec 15.4) at #/deck. Arrow keys, Page Up/Down, space, Home and End move between slides.
 * #/deck?slide=3 opens slide 3. #/deck?print=1 stacks all slides at full size for the PDF export.
 */
export function Deck() {
  const state = useDeckData();
  const total = SLIDES.length;
  const q = new URLSearchParams(useRoute().split("?")[1] ?? "");
  const print = q.has("print");
  const clamp = (k: number) => Math.min(total - 1, Math.max(0, k));
  const [i, setI] = useState(() => clamp((Number(q.get("slide")) || 1) - 1));

  useEffect(() => {
    const on = (e: KeyboardEvent) => {
      const step = { ArrowRight: 1, ArrowDown: 1, PageDown: 1, " ": 1, ArrowLeft: -1, ArrowUp: -1, PageUp: -1 }[e.key];
      const to = e.key === "Home" ? 0 : e.key === "End" ? total - 1 : step === undefined ? null : i + step;
      if (to === null) return;
      e.preventDefault();
      setI(clamp(to));
      // replaceState keeps the slide in the URL for a reload, without a hashchange that re-routes the app.
      window.history.replaceState(null, "", `#/deck?slide=${clamp(to) + 1}`);
    };
    window.addEventListener("keydown", on);
    return () => window.removeEventListener("keydown", on);
  }, [i, total]);

  const ready = state.status !== "loading";
  const render = (k: number) => {
    if (state.status === "ready") {
      const S = SLIDES[k]!;
      return <S d={state.data} n={k + 1} total={total} />;
    }
    return (
      <Slide n={k + 1} total={total} className="items-center justify-center">
        {state.status === "loading" ? (
          <Spinner />
        ) : (
          <p className="text-muted-foreground m-auto max-w-[1200px] text-center text-[36px]">
            {state.status === "missing" ? `${state.file} is missing. Run "backcast export ui" first.` : `${state.file} has an error: ${state.message}`}
          </p>
        )}
      </Slide>
    );
  };

  if (print) {
    return (
      <div data-ready={ready || undefined} data-status={state.status} className="deck-print">
        <style>{`@page { size: ${W}px ${H}px; margin: 0 } html, body { background: #fff } .deck-print > * { break-after: page }`}</style>
        {SLIDES.map((_, k) => (
          <div key={k}>{render(k)}</div>
        ))}
      </div>
    );
  }
  return (
    <div data-ready={ready || undefined} data-status={state.status}>
      <Fit w={W} h={H}>
        {render(i)}
      </Fit>
    </div>
  );
}
