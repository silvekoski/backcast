import { AbsoluteFill, useCurrentFrame } from "remotion";
import config from "../../video.config.json";
import { C, Logo, MONO, SceneFade, Stage, TEXT, prog } from "../kit";

// End card: the SVG logo, the demo address and the repo address.
export const S04: React.FC<{ dur: number }> = ({ dur }) => {
  const f = useCurrentFrame();
  const t = prog(f, 0, 24);
  return (
    <SceneFade dur={dur} outF={20}>
      <Stage glow={0.9} glowY={50}>
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", textAlign: "center", opacity: t }}>
          <Logo name="product" h={110} />
          <div style={{ fontFamily: MONO, fontSize: 36, color: C.text, marginTop: 50 }}>{config.url}</div>
          <div style={{ fontFamily: MONO, fontSize: 30, color: C.sub, marginTop: 22 }}>{config.repo}</div>
          <div style={{ fontFamily: TEXT, fontSize: 26, color: C.sub, marginTop: 40 }}>PromptHack 05 · Viran challenge</div>
        </AbsoluteFill>
      </Stage>
    </SceneFade>
  );
};
