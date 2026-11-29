import { useEffect, useRef, useState } from "react";
import { asset, cn } from "@/lib";

// The photo mode of the 3D twin (ws5). The query string keeps the frame URL apart from the parent URL,
// because browsers block a frame whose URL matches an ancestor's URL without the hash.
const PHOTO = "?frame=twin#/buildings?mode=photo";
// The export scripts set this. They render the twin in its own page and put the shot into the slot,
// because a live WebGL frame on software rendering slows the whole export page down.
const exporting = () => "__twinExport" in window;

/**
 * The twin photo mode render, live in a frame. It counts as ready when the route draws a canvas.
 * Until then it shows the logo on a soft card. The export scripts get a marked slot, so a missing render is plain to see.
 */
export function TwinShot({ className, label = "3D twin" }: { className?: string; label?: string }) {
  const ref = useRef<HTMLIFrameElement>(null);
  const [live, setLive] = useState(false);
  useEffect(() => {
    let n = 0;
    const t = window.setInterval(() => {
      if (ref.current?.contentDocument?.querySelector("canvas")) {
        setLive(true);
        window.clearInterval(t);
      } else if (++n > 60) window.clearInterval(t);
    }, 250);
    return () => window.clearInterval(t);
  }, []);
  return (
    <div className={cn("relative overflow-hidden", className)} data-twin={live ? "live" : "slot"}>
      {!live &&
        (exporting() ? (
          <div data-twin-slot className="border-primary/50 bg-primary/5 text-primary absolute inset-0 grid place-items-center rounded-[inherit] border-4 border-dashed p-8 text-center">
            <div>
              <div className="font-rounded text-[40px] font-medium">Slot: {label} photo mode render</div>
              <div className="text-muted-foreground mt-2 font-mono text-[22px]">#/buildings?mode=photo is not ready yet</div>
            </div>
          </div>
        ) : (
          <div className="absolute inset-0 grid place-items-center">
            <img src={asset("backcast.svg")} alt="" className="w-1/4 max-w-[240px] opacity-20 motion-safe:animate-pulse" />
          </div>
        ))}
      {!exporting() && (
        <iframe
          ref={ref}
          src={PHOTO}
          title={`${label}, photo mode`}
          tabIndex={-1}
          aria-hidden={!live}
          className={cn("pointer-events-none absolute inset-0 size-full border-0", !live && "invisible")}
        />
      )}
    </div>
  );
}
