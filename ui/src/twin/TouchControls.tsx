// Touch controls of the field shift game: a joystick on the left half, a look area on the right half (pinch zooms),
// and round action buttons at the bottom right. Pointer events, so it works in mobile Safari and Chrome and on touch laptops.
import { Camera01, HelpCircle, Lightbulb02, Moon01 } from "@untitledui/icons";
import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib";
import type { TwinEngine } from "./engine";

/** True on a phone or a tablet, and on a touch laptop after its first touch. */
export function useTouch() {
  const [touch, setTouch] = useState(() => matchMedia("(pointer: coarse)").matches);
  useEffect(() => {
    if (touch) return;
    const on = (e: PointerEvent) => e.pointerType === "touch" && setTouch(true);
    window.addEventListener("pointerdown", on);
    return () => window.removeEventListener("pointerdown", on);
  }, [touch]);
  return touch;
}

const TRAVEL = 52; // px from the stick center to its rim
const LOOK = 1.7; // touch drags turn faster than the mouse

type Down = React.PointerEvent<HTMLElement>;

/** Fires on pointer down, so a tap works while the other thumb holds the stick. A keyboard or screen reader click (detail 0) fires too. */
const press = (fn: () => void) => ({
  onPointerDown: (e: Down) => {
    e.preventDefault();
    fn();
  },
  onClick: (e: React.MouseEvent) => e.detail === 0 && fn(),
});

export function TouchControls({ engine, onPhoto, onHelp }: { engine: TwinEngine; onPhoto: () => void; onHelp: () => void }) {
  const base = useRef<HTMLDivElement>(null);
  const knob = useRef<HTMLDivElement>(null);
  const stick = useRef<{ id: number; cx: number; cy: number } | null>(null);
  const looks = useRef(new Map<number, { x: number; y: number }>());

  useEffect(
    () => () => {
      if (engine.game) engine.game.stick = { x: 0, y: 0 };
    },
    [engine],
  );

  const stickMove = (e: Down) => {
    const s = stick.current;
    if (!s || e.pointerId !== s.id) return;
    let dx = e.clientX - s.cx;
    let dy = e.clientY - s.cy;
    const d = Math.hypot(dx, dy);
    if (d > TRAVEL) {
      dx *= TRAVEL / d;
      dy *= TRAVEL / d;
    }
    knob.current!.style.transform = `translate(${dx}px, ${dy}px)`;
    knob.current!.dataset.run = String(d >= TRAVEL * 0.9);
    if (engine.game) engine.game.stick = { x: dx / TRAVEL, y: dy / TRAVEL };
  };
  const stickDown = (e: Down) => {
    if (stick.current) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    const b = base.current!;
    const r = b.getBoundingClientRect();
    let cx = r.left + r.width / 2;
    let cy = r.top + r.height / 2;
    // A thumb off the resting stick brings the stick to the thumb.
    if (Math.hypot(e.clientX - cx, e.clientY - cy) > r.width / 2) {
      const z = e.currentTarget.getBoundingClientRect();
      cx = e.clientX;
      cy = e.clientY;
      Object.assign(b.style, { left: `${cx - z.left - r.width / 2}px`, top: `${cy - z.top - r.height / 2}px`, bottom: "auto" });
    }
    stick.current = { id: e.pointerId, cx, cy };
    stickMove(e);
  };
  const stickUp = (e: Down) => {
    if (stick.current?.id !== e.pointerId) return;
    stick.current = null;
    knob.current!.style.transform = "";
    knob.current!.dataset.run = "false";
    Object.assign(base.current!.style, { left: "", top: "", bottom: "" });
    if (engine.game) engine.game.stick = { x: 0, y: 0 };
  };

  const lookDown = (e: Down) => {
    e.currentTarget.setPointerCapture(e.pointerId);
    looks.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
  };
  const lookMove = (e: Down) => {
    const pts = looks.current;
    const p = pts.get(e.pointerId);
    if (!p) return;
    const spread = () => {
      const [a, b] = [...pts.values()];
      return Math.hypot(a!.x - b!.x, a!.y - b!.y);
    };
    if (pts.size === 2) {
      const before = spread();
      Object.assign(p, { x: e.clientX, y: e.clientY });
      engine.game?.zoom(before / Math.max(1, spread())); // fingers apart: the camera comes closer
      return;
    }
    if (pts.size === 1) engine.game?.look((e.clientX - p.x) * LOOK, (e.clientY - p.y) * LOOK);
    Object.assign(p, { x: e.clientX, y: e.clientY });
  };
  const lookUp = (e: Down) => looks.current.delete(e.pointerId);

  const round = "flex items-center justify-center rounded-full border border-white/60 bg-white/80 font-semibold text-[#1c1a33] shadow-md backdrop-blur active:bg-[#4a90f0] active:text-white [&_svg]:size-5";
  return (
    <div className="touch-none select-none [-webkit-touch-callout:none]">
      {/* Joystick zone: the left half. The stick rests at the bottom left. */}
      <div className="absolute inset-y-0 left-0 z-10 w-1/2" onPointerDown={stickDown} onPointerMove={stickMove} onPointerUp={stickUp} onPointerCancel={stickUp} aria-label="Joystick: walk, push to the rim to run">
        <div ref={base} className="absolute bottom-[calc(var(--sb)+0.5rem)] left-[calc(var(--sl)+0.5rem)] size-[132px] rounded-full border-2 border-white/70 bg-[#1c1a33]/20 shadow-inner">
          <div ref={knob} data-run="false" className="absolute top-1/2 left-1/2 -mt-7 -ml-7 size-14 rounded-full border-2 border-white bg-white/85 shadow-md data-[run=true]:bg-[#4a90f0]" />
        </div>
      </div>
      {/* Look zone: the right half. One finger turns and tilts the camera, two fingers pinch the camera distance. */}
      <div className="absolute inset-y-0 right-0 z-10 w-1/2" onPointerDown={lookDown} onPointerMove={lookMove} onPointerUp={lookUp} onPointerCancel={lookUp} aria-label="Look area: drag to turn the camera, pinch to zoom" />
      {/* Action buttons */}
      <div className="absolute right-[calc(var(--sr)+0.25rem)] bottom-[calc(var(--sb)+0.25rem)] z-30 flex flex-col items-end gap-2.5">
        <div className="flex gap-2">
          <button className={cn(round, "size-11")} aria-label="Flashlight" {...press(() => engine.game?.toggleFlashlight())}>
            <Lightbulb02 />
          </button>
          <button className={cn(round, "size-11")} aria-label="Day or night" {...press(() => engine.game?.setNight(engine.game.night < 0.5))}>
            <Moon01 />
          </button>
          {/* Photo and Help open a layer: on pointer down, the click that follows would land on that layer and close it. */}
          <button className={cn(round, "size-11")} aria-label="Photo mode" onClick={onPhoto}>
            <Camera01 />
          </button>
          <button className={cn(round, "size-11")} aria-label="Controls" onClick={onHelp}>
            <HelpCircle />
          </button>
        </div>
        <div className="flex items-end gap-3">
          <button className={cn(round, "size-14 text-sm")} aria-label="Jump" {...press(() => void engine.hold(["Space"], 120))}>
            Jump
          </button>
          <button className={cn(round, "size-[4.25rem] border-[#4a90f0] bg-[#4a90f0]/90 text-xl text-white")} aria-label="Interact: open the evidence in a ring, else inspect the item in front" {...press(() => engine.inspect())}>
            E
          </button>
        </div>
      </div>
    </div>
  );
}
