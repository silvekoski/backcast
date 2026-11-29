import { AbsoluteFill, useCurrentFrame } from "remotion";
import { Logo, SceneFade, Stage, prog } from "../kit";
import { BuiltFor } from "./charts";

// Opening card: the logo, large, then one line under it. No voice.
export const S00: React.FC<{ dur: number }> = ({ dur }) => {
  const f = useCurrentFrame();
  const t = prog(f, 4, 30);
  const sub = prog(f, 22, 24);
  return (
    <SceneFade dur={dur} inF={1} outF={12}>
      <Stage glow={0.9} glowY={40}>
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center" }}>
          <div style={{ opacity: t, transform: `scale(${0.96 + 0.04 * t})`, filter: `blur(${(1 - t) * 8}px)` }}>
            <Logo name="product" h={120} />
          </div>
          <div style={{ marginTop: 44, opacity: sub }}><BuiltFor size={26} /></div>
        </AbsoluteFill>
      </Stage>
    </SceneFade>
  );
};
