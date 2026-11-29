// Lays the scenes, the voice clips, the sound effects, the rail and the music on one timeline.
// You edit scenes in src/scenes/, narration and sounds in script.json, extras in src/cues.ts. Not this file, usually.
import { AbsoluteFill, Audio, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import config from "../video.config.json";
import script from "../script.json";
import { AUDIO, C, DISPLAY, H, Label, MONO, Rail, SceneFade, Stage, TEXT, prog } from "./kit";
import { RAIL, SFX, STAGES } from "./cues";
import { SCENES } from "./scenes";
import timeline from "./timeline.json";
import captions from "./captions.json";

const FPS = config.fps;
const END = timeline[timeline.length - 1].from + timeline[timeline.length - 1].frames;
const at = (id: string) => {
  const t = timeline.find((t) => t.id === id);
  if (!t) throw new Error(`Scene "${id}" is in src/cues.ts but not in timeline.json: run npm run timeline`);
  return t;
};

/** Stands in for a scene that has no component yet: shows its id and narration. */
const Placeholder: React.FC<{ id: string; dur: number }> = ({ id, dur }) => {
  const text = (script as { id: string; text?: string }[]).find((s) => s.id === id)?.text ?? "";
  return (
    <SceneFade dur={dur}>
      <Stage glow={0.3}>
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", padding: 240, textAlign: "center" }}>
          <Label style={{ fontFamily: MONO }}>{id} · no scene in src/scenes yet</Label>
          <H size={48} weight={480} style={{ marginTop: 24, fontFamily: DISPLAY }}>{text}</H>
        </AbsoluteFill>
      </Stage>
    </SceneFade>
  );
};

const RailLayer = () => {
  const f = useCurrentFrame();
  const scene = [...timeline].reverse().find((t) => f >= t.from)!;
  const active = RAIL[scene.id];
  if (active === undefined || STAGES.length === 0) return null;
  // Fade in at the first rail scene, out at the end of the last one.
  const ids = timeline.filter((t) => RAIL[t.id] !== undefined);
  const first = ids[0], last = ids[ids.length - 1];
  const o = Math.min(prog(f, first.from, 16), 1 - prog(f, last.from + last.frames - 14, 14));
  return <Rail stages={STAGES} active={active} opacity={o} />;
};

// The music ducks to `music.duck` of its volume while the voice speaks (spec 15.3).
const VOICE = timeline.filter((t) => t.vo > 0).map((t) => [t.from + t.voAt, t.from + t.voAt + Math.round(t.vo * FPS)]);
const DUCK = (config.music as { duck?: number } | null)?.duck ?? 1;
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const speaking = (fr: number) => Math.max(0, ...VOICE.map(([a, b]) => interpolate(fr, [a - 8, a, b, b + 12], [0, 1, 1, 0], clamp)));

// Burned-in captions from the voice word timings (vo/captions.py writes src/captions.json and out/backcast.srt).
const Captions = () => {
  const f = useCurrentFrame();
  const c = (captions as { from: number; to: number; text: string }[]).find((c) => f >= c.from && f < c.to);
  if (!c) return null;
  const o = Math.min(interpolate(f, [c.from, c.from + 4], [0, 1], clamp), interpolate(f, [c.to - 3, c.to], [1, 0], clamp));
  return (
    <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: 26, pointerEvents: "none" }}>
      <div style={{ opacity: o, maxWidth: 1500, padding: "10px 26px", borderRadius: 14, background: "rgba(28,26,51,0.86)", color: "#FFFFFF",
        fontFamily: TEXT, fontSize: 38, fontWeight: 500, lineHeight: 1.25, letterSpacing: "-0.005em", textAlign: "center" }}>{c.text}</div>
    </AbsoluteFill>
  );
};

const Music = () => {
  const m = AUDIO.music;
  if (!m) return null;
  // The fade ends 70 frames before the video ends, or 10 frames before the bed ends when the video is longer.
  const out = Math.min(END - 70, m.seconds ? Math.floor(m.seconds * FPS) - 10 : END);
  return <Audio src={staticFile(m.file)} volume={(fr) => interpolate(fr, [0, 60, out - 130, out], [0, m.volume, m.volume, 0], clamp) * (1 - (1 - DUCK) * speaking(fr))} />;
};

export const Video = () => (
  <AbsoluteFill style={{ background: C.bg }}>
    {timeline.map((t) => {
      const Scene = SCENES[t.id];
      return (
        <Sequence key={t.id} from={t.from} durationInFrames={t.frames} name={t.id}>
          {Scene ? <Scene dur={t.frames} /> : <Placeholder id={t.id} dur={t.frames} />}
        </Sequence>
      );
    })}
    <RailLayer />
    {timeline.filter((t) => t.vo > 0).map((t) => (
      <Sequence key={"vo" + t.id} from={t.from + t.voAt} name={"vo " + t.id}>
        <Audio src={staticFile(`vo/${t.id}.${t.voExt}`)} />
      </Sequence>
    ))}
    {AUDIO.cues.map((c, i) => (
      <Sequence key={"cue" + i} from={c.frame} durationInFrames={4 * FPS} name={"sfx " + c.sound}>
        <Audio src={staticFile(`sfx/${c.sound}.mp3`)} volume={c.volume} />
      </Sequence>
    ))}
    {SFX.map(([id, sec, name, vol], i) => (
      <Sequence key={"sfx" + i} from={at(id).from + Math.round(sec * FPS)} durationInFrames={4 * FPS} name={"sfx " + name}>
        <Audio src={staticFile(`sfx/${name}.mp3`)} volume={vol} />
      </Sequence>
    ))}
    <Captions />
    <Music />
  </AbsoluteFill>
);
