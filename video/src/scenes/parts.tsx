// Shared pieces of the Backcast scenes: a window that plays a real take (UI or terminal) in cuts, callouts that
// arrive on their spoken word, number cards, and a line of words that appear as the voice says them.
import React from "react";
import { AbsoluteFill, OffthreadVideo, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import { C, DISPLAY, FPS, MONO, Panel, RADIUS, TEXT, alpha, lerp, prog } from "../kit";
import timeline from "../timeline.json";
import words from "../words.json";

export const WIN_W = 1600;
export const WIN_TOP = 40;
const BAR = 34;

/** A cut: from scene frame `at`, play the take from `from` seconds at `rate`. */
export type Cut = { at: number; from: number; rate?: number };

/** Plays public/rec/<src> in cuts. Each cut runs until the next one. */
export const Cuts: React.FC<{ src: string; cuts: Cut[]; dur: number; style?: React.CSSProperties }> = ({ src, cuts, dur, style }) => (
  <>
    {cuts.map((c, i) => {
      const end = i + 1 < cuts.length ? cuts[i + 1].at : dur;
      return (
        <Sequence key={i} from={c.at} durationInFrames={Math.max(1, end - c.at)} layout="none">
          <OffthreadVideo src={staticFile("rec/" + src)} startFrom={Math.round(c.from * FPS)} playbackRate={c.rate ?? 1} muted
            style={{ width: "100%", display: "block", ...style }} />
        </Sequence>
      );
    })}
  </>
);

/** A window with a title bar. `kind` "ui" shows a browser bar with the demo address, "term" a terminal bar. */
export const Window: React.FC<{ kind: "ui" | "term"; title: string; dur: number; children: React.ReactNode; enter?: boolean }> = ({ kind, title, dur, children, enter = true }) => {
  const f = useCurrentFrame();
  const t = enter ? prog(f, 0, 18) : 1;
  const push = interpolate(f, [0, dur], [1, 1.02], { extrapolateRight: "clamp" });
  const h = Math.round((WIN_W * 9) / 16);
  return (
    <AbsoluteFill>
      <div style={{ position: "absolute", left: (1920 - WIN_W) / 2, top: WIN_TOP, width: WIN_W, opacity: t, transform: `translateY(${(1 - t) * 18}px) scale(${lerp(0.99, 1, t)})` }}>
        <div style={{ borderRadius: 12, overflow: "hidden", border: `1px solid ${C.line2}`, background: "#fff",
          boxShadow: `0 40px 100px -30px rgba(28,26,51,0.30), 0 0 0 4px ${alpha(C.accent, 0.06)}` }}>
          <div style={{ height: BAR, background: kind === "ui" ? "#F3F2FB" : "#FBFAFF", borderBottom: `1px solid ${C.line}`, display: "flex", alignItems: "center", gap: 7, padding: "0 14px" }}>
            {["#FF5F57", "#FEBC2E", "#28C840"].map((c) => <div key={c} style={{ width: 11, height: 11, borderRadius: 6, background: c }} />)}
            <div style={{ flex: 1, textAlign: "center", fontFamily: kind === "ui" ? TEXT : MONO, fontSize: 14, color: C.sub, marginRight: 50 }}>{title}</div>
          </div>
          <div style={{ height: h, overflow: "hidden", position: "relative", background: "#fff" }}>
            <div style={{ transform: `scale(${push})`, transformOrigin: "50% 30%", height: "100%" }}>{children}</div>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const DEMO = "silvekoski.github.io/backcast";

/** A zoom into a take: scale `z`, with the take pixel (x, y) (1920 wide) at the top left of the window. */
export type Zoom = { z: number; x: number; y: number };

/** A UI take (1920x1200) in the browser window, cropped to 16:9. The crop keeps the top (the app bar); `bottom` keeps
 * the bottom instead (the twin time slider and the evidence panel sit there). `zoom` (fixed or per frame) frames a part
 * of the page, for example to keep a panel with other numbers out of the shot. */
export const Take: React.FC<{ src: string; cuts: Cut[]; dur: number; enter?: boolean; bottom?: boolean; zoom?: Zoom | ((f: number) => Zoom | undefined); children?: React.ReactNode }> = ({ src, cuts, dur, enter, bottom, zoom, children }) => {
  const f = useCurrentFrame();
  const zm = typeof zoom === "function" ? zoom(f) : zoom;
  const s = WIN_W / 1920;
  return (
    <Window kind="ui" title={DEMO} dur={dur} enter={enter}>
      <div style={{ marginTop: bottom ? -Math.round(WIN_W * (1200 - 1080) / 1920) : 0, transformOrigin: "0 0",
        transform: zm ? `scale(${zm.z}) translate(${-zm.x * s}px, ${-zm.y * s}px)` : undefined }}>
        <Cuts src={src} cuts={cuts} dur={dur} />
      </div>
      {children}
    </Window>
  );
};

/** A VHS terminal take (1920x1080) in a terminal window. The .hold.mp4 copy holds the last frame, so a cut can run long. */
export const Tape: React.FC<{ name: string; cuts: Cut[]; dur: number; enter?: boolean; children?: React.ReactNode }> = ({ name, cuts, dur, enter, children }) => (
  <Window kind="term" title={`backcast · ${name}`} dur={dur} enter={enter}>
    <Cuts src={`term-${name}.hold.mp4`} cuts={cuts} dur={dur} />
    {children}
  </Window>
);

/** A highlight box over a take, in the take's own pixels (1920 wide), from frame `at`. */
export const Mark: React.FC<{ at: number; x: number; y: number; w: number; h: number; out?: number }> = ({ at, x, y, w, h, out }) => {
  const f = useCurrentFrame();
  const s = WIN_W / 1920;
  const t = prog(f, at, 12) * (out === undefined ? 1 : 1 - prog(f, out, 10));
  return <div style={{ position: "absolute", left: x * s, top: y * s, width: w * s, height: h * s, borderRadius: 10, border: `3px solid ${C.accent}`,
    background: alpha(C.accent, 0.08), boxShadow: `0 0 0 6px ${alpha(C.accent, 0.12)}`, opacity: t, transform: `scale(${lerp(1.04, 1, t)})` }} />;
};

/** A callout card that arrives on frame `at`, placed on the 1920x1080 frame. */
export const Callout: React.FC<{ at: number; x: number; y: number; label: string; value: string; note?: string; out?: number; w?: number }> = ({ at, x, y, label, value, note, out, w }) => {
  const f = useCurrentFrame();
  const t = prog(f, at, 16) * (out === undefined ? 1 : 1 - prog(f, out, 10));
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, opacity: t, transform: `translateY(${(1 - t) * 10}px)` }}>
      <Panel style={{ padding: "16px 22px", boxShadow: `0 20px 50px -18px rgba(28,26,51,0.35), 0 0 0 3px ${alpha(C.accent, 0.10)}` }}>
        <div style={{ fontFamily: TEXT, fontSize: 18, color: C.sub, fontWeight: 500 }}>{label}</div>
        <div style={{ fontFamily: DISPLAY, fontSize: 40, color: C.text, fontWeight: 500, marginTop: 2, whiteSpace: "nowrap" }}>{value}</div>
        {note && <div style={{ fontFamily: MONO, fontSize: 16, color: C.sub, marginTop: 4, whiteSpace: "nowrap" }}>{note}</div>}
      </Panel>
    </div>
  );
};

/** A large number card. With `cardAt` the card and its label arrive first, and the number arrives on its word (`at`). */
export const NumberCard: React.FC<{ at: number; cardAt?: number; value: string; unit?: string; label: string; w?: number; accent?: boolean }> = ({ at, cardAt, value, unit, label, w = 520, accent }) => {
  const f = useCurrentFrame();
  const t = prog(f, cardAt ?? at, 18);
  const v = prog(f, at, 14);
  return (
    <div style={{ width: w, opacity: t, transform: `translateY(${(1 - t) * 16}px)` }}>
      <Panel style={{ padding: "44px 48px", minHeight: 300, boxShadow: accent ? `0 0 0 4px ${alpha(C.accent, 0.12)}, 0 30px 70px -30px ${alpha(C.accent, 0.55)}` : undefined }}>
        <div style={{ fontFamily: DISPLAY, fontSize: 150, fontWeight: 500, color: accent ? C.accent : C.text, lineHeight: 1, letterSpacing: "-0.02em", opacity: v, transform: `scale(${lerp(0.94, 1, v)})`, transformOrigin: "0% 50%" }}>
          {value}{unit && <span style={{ fontSize: 64, marginLeft: 14, color: C.sub }}>{unit}</span>}
        </div>
        <div style={{ fontFamily: TEXT, fontSize: 30, color: C.sub, marginTop: 26, lineHeight: 1.3 }}>{label}</div>
      </Panel>
    </div>
  );
};

/** The words of a scene's voice in order, with their start frame in the scene. */
export const spoken = (id: string) => {
  const row = timeline.find((t) => t.id === id)!;
  return ((words as unknown as Record<string, [string, number][]>)[id] ?? []).map(([w, s]) => ({ w, at: Math.round(row.voAt + s * FPS) }));
};

/** The narration as large text, each word appearing as it is spoken. `strong` words get the accent. */
export const SpokenLine: React.FC<{ id: string; size?: number; strong?: string[]; breakAfter?: number[] }> = ({ id, size = 84, strong = [], breakAfter = [] }) => {
  const f = useCurrentFrame();
  const ws = spoken(id);
  return (
    <div style={{ fontFamily: DISPLAY, fontSize: size, fontWeight: 500, color: C.text, lineHeight: 1.18, letterSpacing: "-0.015em", textAlign: "center", maxWidth: 1500 }}>
      {ws.map(({ w, at }, i) => {
        const t = prog(f, at - 2, 10);
        const hot = strong.includes(w.toLowerCase().replace(/[^a-z]/g, ""));
        return (
          <React.Fragment key={i}>
            <span style={{ opacity: lerp(0.12, 1, t), color: hot && t > 0.5 ? C.accent : C.text }}>{w} </span>
            {breakAfter.includes(i) && <br />}
          </React.Fragment>
        );
      })}
    </div>
  );
};

export const Note: React.FC<{ at: number; children: React.ReactNode; y?: number }> = ({ at, children, y = 880 }) => {
  const f = useCurrentFrame();
  const t = prog(f, at, 18);
  return <div style={{ position: "absolute", left: 0, right: 0, top: y, textAlign: "center", fontFamily: TEXT, fontSize: 22, color: C.sub, opacity: t }}>{children}</div>;
};

export { RADIUS };
