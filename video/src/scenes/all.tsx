// The Backcast scenes, one per beat in beats.json. Every element arrives on its spoken word through cue().
// Takes: public/rec (rec/takes.mjs and tapes/*.tape). Numbers on screen come from the same files as the voice.
import React from "react";
import { AbsoluteFill, Easing, Sequence, interpolate, useCurrentFrame } from "remotion";
import { C, DISPLAY, FadeUp, H, Logo, MONO, Panel, SceneFade, Stage, TEXT, alpha, cue, lerp, prog } from "../kit";
import config from "../../video.config.json";
import { Callout, Mark, Note, NumberCard, SpokenLine, Tape, Take } from "./parts";
import { DataFrom, DataStrip, BuiltFor, Funnel, LeadHistogram, ProofBar, TenderBars } from "./charts";
import bt from "../../../ui/public/data/backtest.json";
const base = Object.fromEntries(bt.baselines.map((b) => [b.baseline, b]));

type S = React.FC<{ dur: number }>;

// Part 1. The hook: the two numbers of Viran's challenge brief.
export const S01: S = ({ dur }) => (
  <SceneFade dur={dur}>
    <Stage glow={0.6}>
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", gap: 56, flexDirection: "row", marginTop: -40 }}>
        <NumberCard cardAt={cue("s01", "From", 0, 90)} at={cue("s01", "77", 0, 200)} value="77" unit="days" label="median time from a call for tenders to the contract start" w={640} />
        <NumberCard at={cue("s01", "1", 0, 260)} value="1 in 4" label="EU contracts get a single bid" w={640} accent />
      </AbsoluteFill>
      <AbsoluteFill style={{ alignItems: "center", top: 170 }}>
        <FadeUp at={cue("s01", "challenge", 0, 18)}><H size={56} weight={500}>Viran's challenge brief</H></FadeUp>
      </AbsoluteFill>
      <Note at={cue("s01", "challenge", 0, 20)} y={790}>
        Source: Viran challenge brief. Viran data: 13,406 TED calls for tenders and 1.1M TED awards with a bid count, Dec 2025 to Nov 2026.
      </Note>
    </Stage>
  </SceneFade>
);

// Part 1. When the specification is written, and when the race is over.
export const S02: S = ({ dur }) => {
  const f = useCurrentFrame();
  const a = cue("s02", "specification", 0, 30), b = cue("s02", "supplier", 0, 100), c = cue("s02", "public", 0, 190), d = cue("s02", "over", 0, 250);
  const X0 = 260, X1 = 1180, X2 = 1660, Y = 520;
  const dot = (x: number, at: number, label: string, sub: string, hot = false) => {
    const t = prog(f, at, 16);
    return (
      <div style={{ position: "absolute", left: x - 160, top: Y - 14, width: 320, textAlign: "center", opacity: t, transform: `translateY(${(1 - t) * 10}px)` }}>
        <div style={{ width: 28, height: 28, borderRadius: 14, margin: "0 auto", background: hot ? C.accent : C.text, boxShadow: hot ? `0 0 0 8px ${alpha(C.accent, 0.18)}` : undefined }} />
        <div style={{ fontFamily: DISPLAY, fontSize: 40, fontWeight: 500, color: C.text, marginTop: 26 }}>{label}</div>
        <div style={{ fontFamily: TEXT, fontSize: 26, color: C.sub, marginTop: 8 }}>{sub}</div>
      </div>
    );
  };
  const line = prog(f, a - 6, 40);
  const shade = prog(f, b, 20), late = prog(f, d - 8, 18);
  return (
    <SceneFade dur={dur}>
      <Stage glow={0.4}>
        <div style={{ position: "absolute", left: X0 - 120, top: Y - 150, width: (X1 - X0) + 120 - 60, height: 300, borderRadius: 24, background: alpha(C.accent, 0.07 * shade), border: `2px dashed ${alpha(C.accent, 0.5 * shade)}` }} />
        <div style={{ position: "absolute", left: X0 - 100, top: Y - 130, fontFamily: TEXT, fontSize: 24, color: C.accent, opacity: shade }}>The first supplier who talks to the buyer shapes the spec</div>
        <div style={{ position: "absolute", left: X1 - 30, top: Y - 150, width: X2 - X1 + 190, height: 300, borderRadius: 24, background: alpha(C.text, 0.05 * late) }} />
        <div style={{ position: "absolute", left: X1 + 10, top: Y - 130, fontFamily: TEXT, fontSize: 24, color: C.sub, opacity: late }}>The race is mostly over</div>
        <div style={{ position: "absolute", left: X0, top: Y, width: (X2 - X0) * line, height: 3, background: C.line2 }} />
        {dot(X0, a, "Specification", "months earlier", true)}
        {dot(X1, c, "Call for tenders", "the tender is public")}
        {dot(X2, c + 8, "Contract start", "77 days later")}
        {/* Spec 15.3 part 1: a real Finnish purchase that skipped the open race (cases/turku-microscope.yaml). */}
        <Callout at={cue("s02", "tender", 0, 190)} x={430} y={760} label="Real case · University of Turku · TED 318596-2026 (VEAT)"
          value="Direct award, no call for tenders" note="8 May 2026 · upgrade of a microscope system from a 2016 EU tender · BergmanLabora AB, EUR 218,026" />
      </Stage>
    </SceneFade>
  );
};

// Part 2. Anticipate before Collect, Match and Qualify.
export const S03: S = ({ dur }) => {
  const f = useCurrentFrame();
  const steps: [string, string, number, boolean][] = [
    ["Anticipate", "Backcast", cue("s03", "anticipate", 0, 170), true],
    ["Collect", "Viran", cue("s03", "collects", 0, 20), false],
    ["Match", "Viran", cue("s03", "matches", 0, 40), false],
    ["Qualify", "Viran", cue("s03", "qualifies", 0, 60), false],
  ];
  const flash = cue("s03", "It", 0, 246) - 4;
  return (
    <SceneFade dur={dur}>
      <Stage glow={0.6}>
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", flexDirection: "row", gap: 30, marginTop: -60, opacity: 1 - prog(f, flash, 12) }}>
          {steps.map(([name, who, at, hot]) => {
            const t = prog(f, at - 3, 16);
            return (
              <div key={name} style={{ opacity: t, transform: `translateY(${(1 - t) * 14}px) scale(${hot ? lerp(0.94, 1.04, t) : 1})` }}>
                <Panel style={{ width: 340, padding: "40px 36px", textAlign: "center", background: hot ? alpha(C.accent, 0.08) : C.panel,
                  boxShadow: hot ? `0 0 0 4px ${alpha(C.accent, 0.25)}, 0 30px 80px -30px ${alpha(C.accent, 0.7)}` : undefined }}>
                  <div style={{ fontFamily: DISPLAY, fontSize: 54, fontWeight: 500, color: hot ? C.accent : C.text }}>{name}</div>
                  <div style={{ fontFamily: MONO, fontSize: 22, color: C.sub, marginTop: 12 }}>{who}</div>
                </Panel>
              </div>
            );
          })}
        </AbsoluteFill>
        {/* Gameplay flash: the first radio call types in, the ticket names the expected purchase (R12-game, live site). */}
        <Sequence from={flash} layout="none"><Take src={GAME} dur={dur - flash} cuts={[{ at: 0, from: 0.6 }]} /></Sequence>
      </Stage>
    </SceneFade>
  );
};

// Parts 2 and 8. The pitch line, word by word.
const Pitch: React.FC<{ id: string; dur: number }> = ({ id, dur }) => (
  <SceneFade dur={dur}>
    <Stage glow={0.9} glowY={50}>
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", marginTop: -40 }}>
        <SpokenLine id={id} size={92} strong={["built", "machine", "proves"]} breakAfter={[5]} />
      </AbsoluteFill>
    </Stage>
  </SceneFade>
);
export const S04: S = ({ dur }) => <Pitch id="s04" dur={dur} />;
// Part 8: the About page (page 8 of spec 10.4) opens with the pitch line. The second sentence goes full screen.
export const S25: S = ({ dur }) => {
  const f = useCurrentFrame();
  const cut = cue("s25", "We", 1, 90);
  return f < cut
    ? <SceneFade dur={dur} outF={1}><Stage glow={0.3}><Take src="R8-about.hold.mp4" dur={dur} cuts={[{ at: 0, from: 0.3 }]} /></Stage></SceneFade>
    : <AbsoluteFill style={{ opacity: prog(f, cut, 8) }}><Pitch id="s25" dur={dur} /></AbsoluteFill>;
};

// Part 3. The machine, in the terminal (VHS takes, tapes/*.tape).
export const S05: S = ({ dur }) => (
  <SceneFade dur={dur}><Stage glow={0.3}><Tape name="banner" dur={dur} cuts={[{ at: 0, from: 0 }]} /></Stage></SceneFade>
);

export const S06: S = ({ dur }) => {
  const out = cue("s06", "searches", 0, 260);
  return (
    <SceneFade dur={dur}>
      <Stage glow={0.3}>
        <Tape name="detect" dur={dur} cuts={[{ at: 0, from: 0 }, { at: out, from: 48.3 }]}>
          <Mark at={cue("s06", "742", 0, 330)} x={78} y={540} w={330} h={48} />
        </Tape>
        <Callout at={cue("s06", "742", 0, 330)} x={1240} y={840} label="tender detective: first signal" value="742 days earlier" note="public 2024-05-07 · tender 2026-05-19" />
      </Stage>
    </SceneFade>
  );
};

export const S07: S = ({ dur }) => (
  <SceneFade dur={dur}>
    <Stage glow={0.3}>
      {/* The table (proposals 0: a dry run makes none) arrives on "dry", after the line about new angles. The banner holds. */}
      <Tape name="factory" dur={dur} cuts={[{ at: 0, from: 0 }, { at: 115, from: 4.0, rate: 0.2 }, { at: cue("s07", "dry", 0, 208) - 6, from: 5.6 }]}>
        <Mark at={cue("s07", "cost", 0, 250)} x={78} y={822} w={400} h={48} />
      </Tape>
    </Stage>
  </SceneFade>
);

// The backtest take (tapes/backtest.tape): `backcast backtest --report` prints the published run bt-20261129-050905 of
// backtest.json (a full run takes more than 15 minutes). The marks sit on the test period, the 26 tested, the 5 live.
export const S08: S = ({ dur }) => (
  <SceneFade dur={dur}>
    <Stage glow={0.3}>
      <Tape name="backtest" dur={dur} cuts={[{ at: 0, from: 0 }]}>
        <Mark at={cue("s08", "saw", 0, 128)} x={78} y={492} w={780} h={48} />
        <Mark at={cue("s08", "26", 0, 160)} x={78} y={539} w={780} h={48} />
        <Mark at={cue("s08", "5", 0, 203)} x={78} y={586} w={780} h={48} />
      </Tape>
      <Callout at={cue("s08", "5", 0, 220)} x={1240} y={690} label="playbooks tested" value="26 → 5 live" note="the rest stay candidate" />
    </Stage>
  </SceneFade>
);

// Part 4. Proof: the Noodi replay with the dated proof, the playbook page, the backtest, the funnel and cost.
export const S09: S = ({ dur }) => (
  <SceneFade dur={dur}>
    <Stage glow={0.3}>
      {/* The zoom keeps the Facts panel (lead time from the first event, 991 days) out of the shot. It pans down to the
          event list after the Replay click (2.2 s), and again as the replay scrolls the page (6.5 to 8.5 s of the take). */}
      <Take src="R7-cases.hold.mp4" dur={dur} cuts={[{ at: 0, from: 0 }]}
        zoom={(f) => ({ z: 1.5, x: 0, y: interpolate(f, [70, 115, 195, 255], [0, 360, 360, 600], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.inOut(Easing.cubic) }) })} />
      <ProofBar />
    </Stage>
  </SceneFade>
);

export const S10: S = ({ dur }) => (
  <SceneFade dur={dur}>
    <Stage glow={0.3}>
      <Take src="R7-cases.hold.mp4" dur={dur} enter={false} cuts={[{ at: 0, from: 12.2, rate: 1.7 }]} />
      <DataStrip at={cue("s10", "public", 0, 70)} y={880} />
    </Stage>
  </SceneFade>
);

// R3b-playbook (16:9 take): the click on the playbook row at 2.2 s, the page top holds, the scroll to the YAML at 10.47 s
// (rec/takes.mjs marks). The zoom shows the page top down to the note's rule, above its empty "Example chains" line.
export const R3B = { click: 2.2, opened: 2.24, yaml: 10.47 };
const PB_TOP = { z: 1.314, x: 0, y: 0 };
export const S11: S = ({ dur }) => (
  <SceneFade dur={dur}>
    <Stage glow={0.3}>
      <Take src="R3b-playbook.hold.mp4" dur={dur} zoom={PB_TOP} cuts={[{ at: 0, from: 0 }]} />
      <Callout at={cue("s11", "machine", 0, 150)} x={1240} y={700} label="origin" value="proposed" note="written by the playbook factory" />
    </Stage>
  </SceneFade>
);

export const S12: S = ({ dur }) => {
  const yaml = cue("s12", "expect", 0, 188) - 6;
  return (
  <SceneFade dur={dur}>
    <Stage glow={0.3}>
      {/* The page top holds (the take is static there), then it zooms out while it scrolls past the empty example chains
          block to the YAML and the definition. */}
      <Take src="R3b-playbook.hold.mp4" dur={dur} enter={false} cuts={[{ at: 0, from: R3B.opened + 0.8 }, { at: yaml, from: R3B.yaml }]}
        zoom={(f) => ({ ...PB_TOP, z: interpolate(f, [yaml, yaml + 42], [PB_TOP.z, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.inOut(Easing.cubic) }) })} />
      <Callout at={cue("s12", "three", 0, 40)} x={1160} y={430} w={600} label="trigger · fleet at one buyer" value="3+ instruments" note="details.fleet_count >= 3" />
      <Callout at={cue("s12", "seven", 0, 138)} x={1160} y={580} w={600} label="trigger · age at the signal" value="7+ years" note="details.age_at_signal_years >= 7" />
      <Callout at={cue("s12", "180", 0, 250)} x={1160} y={730} w={600} label="window · expected tender" value="180 to 720 days" note="window.min_days 180, max_days 720" />
    </Stage>
  </SceneFade>
  );
};

// s13: the lead time histogram of the 55 hits, with counters for hits, tenders and precision (charts.tsx).
export const S13: S = ({ dur }) => <SceneFade dur={dur}><Stage glow={0.3}><LeadHistogram /></Stage></SceneFade>;

export const S14: S = ({ dur }) => (
  <SceneFade dur={dur}>
    <Stage glow={0.3}>
      {/* R4-backtest: the baseline table and the chart are in view from 8.0 s to 10.2 s (rec/takes.mjs). The take scrolls
          there before "504.5" (the Breakdowns table, with other lead times, is in view only in the scroll) and nearly stops. */}
      <Take src="R4-backtest.hold.mp4" dur={dur} enter={false} cuts={[{ at: 0, from: 2.0, rate: 6.2 / ((cue("s14", "504.5", 0, 95) - 4) / 30) },
        { at: cue("s14", "504.5", 0, 95) - 4, from: 8.2, rate: 0.1 }]} />
      {/* All three are per tender (the best lead of each tender). The UI table rounds Backcast's 504.5 to 505 days, the voice and the chart say 504.5. */}
      <TenderBars />
    </Stage>
  </SceneFade>
);

// s15: the system funnel with the LLM cost of each stage, then all model calls ($4.58) and the cost per hit (charts.tsx).
export const S15: S = ({ dur }) => <SceneFade dur={dur}><Stage glow={0.3}><Funnel /></Stage></SceneFade>;

// Part 5. The building: the 3D twin of Sähkötalo and Noodi, mostly as the Walk mode game.
// R12-game (rec/takes.mjs, recorded from the live site, 1920x1080, no crop): the radio call types from 1.0 s, the walk
// starts at 4.6 s, the entrance at about 8 s, night and the flashlight from 11.6 s, ticket 1 ring at 19.0 s and E at
// 19.15 s (evidence panel, toast "742 days lead time"), ticket 3 from 34.3 s, the lift ring at 51.5 s, floor 2 at 52.4 s,
// the win card at 57.5 s.
export const GAME = "R12-game.mp4";
/** Plays a take only from scene frame `from` to `to`, for scenes that cut between two takes. */
const Part: React.FC<{ from: number; to: number; children: React.ReactNode }> = ({ from, to, children }) => <Sequence from={from} durationInFrames={to - from} layout="none">{children}</Sequence>;
export const S16: S = ({ dur }) => <SceneFade dur={dur}><Stage glow={0.3}><Take src={GAME} dur={dur} cuts={[{ at: 0, from: 4.6 }]} /></Stage></SceneFade>;
// The from-above replay on the floor plan and the 3D model, then the game at night: the rooms with their expected items.
export const S17: S = ({ dur }) => {
  const g = cue("s17", "Each", 0, 138) - 6;
  return (
    <SceneFade dur={dur}>
      <Stage glow={0.3}>
        <Part from={0} to={g}><Take src="R9-twin-replay.hold.mp4" bottom dur={g} cuts={[{ at: 0, from: 0.6, rate: 2.2 }]} /></Part>
        <Part from={g} to={dur}><Take src={GAME} dur={dur - g} enter={false} cuts={[{ at: 0, from: 11.4 }]} /></Part>
      </Stage>
    </SceneFade>
  );
};
// The take clicks the room at 4.41 s (rec/takes.mjs marks). A short room click, then the game: the technician steps into
// the ticket ring, E opens the evidence, and the toast gives the tender date and the 742-day lead time.
export const R10_CLICK = 4.41;
export const S18: S = ({ dur }) => {
  const at = cue("s18", "Click", 0, 8), g = at + 50;
  return (
    <SceneFade dur={dur}>
      <Stage glow={0.3}>
        <Part from={0} to={g}><Take src="R10-twin-room.hold.mp4" bottom dur={g} cuts={[{ at: 0, from: Math.max(0, R10_CLICK - 0.4 - at / 30) }]} /></Part>
        <Part from={g} to={dur}><Take src={GAME} dur={dur - g} enter={false} cuts={[{ at: 0, from: 18.0 }]} /></Part>
      </Stage>
    </SceneFade>
  );
};
// Ticket 3 (an anechoic RF chamber on floor 2): its ticket after the toast of ticket 2 is gone, the walk to the lift
// and the floor-2 ring that still waits. It ends at take 52.87 s, before the evidence opens (52.9 s), so no win card.
// The second cut skips the 0.43 s page freeze of the lift and the lift fade (take 52.03 to 52.5 s). A short fade-out keeps the ring visible.
export const S19: S = ({ dur }) => (
  <SceneFade dur={dur} outF={4}>
    <Stage glow={0.3}>
      <Take src={GAME} dur={dur} cuts={[{ at: 0, from: 37.0 }, { at: 36, from: 48.53 }, { at: dur - 12, from: 52.5 }]} />
    </Stage>
  </SceneFade>
);

// Part 6. The supplier wins: the signal desk and one brief.
export const S20: S = ({ dur }) => (
  <SceneFade dur={dur}>
    <Stage glow={0.3}>
      <Take src="R1-signals.hold.mp4" dur={dur} cuts={[{ at: 0, from: 0.3 }]} />
      <Callout at={cue("s20", "20", 0, 150)} x={1260} y={720} w={460} label="signal desk cap" value="20 a week" note="config.yaml desk.cap_per_supplier_week" />
    </Stage>
  </SceneFade>
);
// R2-signal: the card click at 2.25 s, then one scroll per brief section (rec/takes.mjs marks): the named contacts at
// 4.17 s, price intel 6.84 s, installed base 9.47 s, talking points 12.12 s (the Questions list sits under them). Each
// cut starts its scroll on its phrase. The last scroll (0.8 s) ends on "questions", where the mark arrives.
export const R2 = { contacts: 4.17, price: 6.84, installed: 9.47, talking: 12.12 };
export const S21: S = ({ dur }) => (
  <SceneFade dur={dur}>
    <Stage glow={0.3}>
      <Take src="R2-signal.hold.mp4" dur={dur} cuts={[{ at: 0, from: 1.6 }, { at: cue("s21", "contact", 0, 47) - 10, from: R2.contacts },
        { at: cue("s21", "past", 0, 80) - 6, from: R2.price }, { at: cue("s21", "instruments", 0, 138) - 6, from: R2.installed },
        { at: cue("s21", "questions", 0, 220) - 20, from: R2.talking }]}>
        <Mark at={cue("s21", "questions", 0, 220)} x={44} y={684} w={600} h={362} />
      </Take>
    </Stage>
  </SceneFade>
);

// Part 7. Viran's Claude through MCP (VHS take of Claude Code with the backcast server).
// The MCP take (term-mcp.mp4): the claude command is typed from 0.6 s, the first question from 8.3 s. The tool call
// lines: list_playbooks at 12.0 s (its input at 12.23 s), explain_signal at 53.12 s, Claude's explanation with the
// sources and the 742-day chain at 58.42 s, the third question from 96 s, the budget_status result and "Budget is fine"
// at 101.6 s (its call line scrolls off under its long result in the same frame), run_playbook at 102.65 s, the answer
// at 126 s. The cuts nearly stop on each call line (about 1.5 s each).
const S22_CALL = cue("s22", "server", 0, 254) + 6;
const S22_RATE = (12.0 - 7.5) / ((S22_CALL - 90) / 30); // take 7.5 s to 12.0 s between frame 90 and the call line
export const MCP_TYPING: [string, number][] = [["s22", 0.25], ["s22", 1.9], ["s22", 3 + (8.3 - 7.5) / S22_RATE]];
export const MCP_CUTS = {
  s22: [{ at: 0, from: 0, rate: 2.5 }, { at: 90, from: 7.5, rate: S22_RATE }, { at: S22_CALL, from: 12.0, rate: 0.4 }],
  s23: [{ at: 0, from: 12.24, rate: 0.05 }, { at: 50, from: 15.5 }, { at: 66, from: 53.12, rate: 0.1 }, { at: 111, from: 58.42, rate: 0.12 },
    { at: 156, from: 98.0, rate: 2 }, { at: 192, from: 101.6 }, { at: 222, from: 102.65, rate: 0.25 }, { at: 282, from: 126 }],
};
export const S22: S = ({ dur }) => <SceneFade dur={dur}><Stage glow={0.3}><Tape name="mcp" dur={dur} cuts={MCP_CUTS.s22} /></Stage></SceneFade>;
export const S23: S = ({ dur }) => (
  <SceneFade dur={dur}>
    <Stage glow={0.3}>
      <Tape name="mcp" dur={dur} enter={false} cuts={MCP_CUTS.s23} />
      <Callout at={cue("s23", "tool", 0, 190)} x={1070} y={800} w={680} label="tool calls on screen" value="4 MCP tools" note="list_playbooks · explain_signal · budget_status · run_playbook" />
    </Stage>
  </SceneFade>
);

// Part 8. Close: three result numbers, the pitch line, the end card.
// s24: five KPI tiles (backtest.json), each on its word. Precision arrives with the hits, the cost per hit with the days.
export const S24: S = ({ dur }) => {
  const f = useCurrentFrame();
  const tile = (at: number, value: string, label: string, note: string, accent = false, unit?: string) => {
    const t = prog(f, at, 16);
    return (
      <div style={{ width: 330, opacity: t, transform: `translateY(${(1 - t) * 14}px)` }}>
        <Panel style={{ padding: "34px 30px", minHeight: 250, boxShadow: accent ? `0 0 0 4px ${alpha(C.accent, 0.12)}, 0 30px 70px -30px ${alpha(C.accent, 0.55)}` : undefined }}>
          <div style={{ fontFamily: DISPLAY, fontSize: 96, fontWeight: 500, lineHeight: 1, color: accent ? C.accent : C.text, letterSpacing: "-0.02em", whiteSpace: "nowrap" }}>
            {value}{unit && <span style={{ fontSize: 40, marginLeft: 8, color: C.sub }}>{unit}</span>}
          </div>
          <div style={{ fontFamily: TEXT, fontSize: 26, color: C.text, marginTop: 18, lineHeight: 1.25 }}>{label}</div>
          <div style={{ fontFamily: TEXT, fontSize: 20, color: C.sub, marginTop: 6, lineHeight: 1.3 }}>{note}</div>
        </Panel>
      </div>
    );
  };
  const p = cue("s24", "hits", 0, 85), d = cue("s24", "days", 0, 200);
  return (
    <SceneFade dur={dur}>
      <Stage glow={0.7}>
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", flexDirection: "row", gap: 24, marginTop: -40 }}>
          {tile(cue("s24", "5", 0, 6), String(bt.n_live), "live playbooks", `${bt.n_proposed_live} proposed by the machine`)}
          {tile(cue("s24", "55", 0, 62), String(bt.overall.hits), `hits on ${base.Backcast.tenders_covered} tenders`, "real tenders in their window")}
          {tile(p, `${(bt.overall.precision * 100).toFixed(1)}%`, "precision", `${bt.overall.hits} hits, ${bt.overall.false_alarms} false alarms`)}
          {tile(cue("s24", "471", 0, 158), String(bt.overall.median_lead_days), "median per hit", "lead time before the tender", true, "days")}
          {tile(d, `$${bt.cost_per_hit_usd.toFixed(2)}`, "LLM cost per hit", "source + factory spend / hits")}
        </AbsoluteFill>
        <Note at={cue("s24", "471", 0, 158) + 10} y={800}>Test period 1 Jun 2026 to 26 Nov 2026 · docs/BACKTEST.md</Note>
      </Stage>
    </SceneFade>
  );
};

export const S26: S = ({ dur }) => {
  const f = useCurrentFrame();
  const t = prog(f, 0, 24);
  const rows: [string, string][] = [["Demo", config.url], ["Code", config.repo], ["Backtest", config.repo + "/blob/main/docs/BACKTEST.md"], ["Video", config.url + "/video"]];
  return (
    <SceneFade dur={dur} outF={20}>
      <Stage glow={0.9} glowY={50}>
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", textAlign: "center", opacity: t, marginTop: -40 }}>
          <Logo name="product" h={110} />
          <div style={{ marginTop: 60, display: "grid", gridTemplateColumns: "auto auto", columnGap: 28, rowGap: 18, alignItems: "baseline" }}>
            {rows.map(([k, v], i) => (
              <React.Fragment key={k}>
                <div style={{ fontFamily: TEXT, fontSize: 26, color: C.sub, textAlign: "right", opacity: prog(f, 10 + i * 8, 16) }}>{k}</div>
                <div style={{ fontFamily: MONO, fontSize: 32, color: C.text, textAlign: "left", opacity: prog(f, 10 + i * 8, 16) }}>{v}</div>
              </React.Fragment>
            ))}
          </div>
          <div style={{ marginTop: 50, opacity: prog(f, 40, 16) }}><BuiltFor size={24} /></div>
          <div style={{ marginTop: 22, opacity: prog(f, 48, 16) }}><DataFrom size={20} /></div>
        </AbsoluteFill>
      </Stage>
    </SceneFade>
  );
};
