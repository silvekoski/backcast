// One component per scene id in script.json (made from beats.json by npm run bind).
import type React from "react";
import { S00 } from "./S00";
import * as A from "./all";

export const SCENES: Record<string, React.FC<{ dur: number }>> = {
  s00: S00, s01: A.S01, s02: A.S02, s03: A.S03, s04: A.S04, s05: A.S05, s06: A.S06, s07: A.S07, s08: A.S08, s09: A.S09,
  s10: A.S10, s11: A.S11, s12: A.S12, s13: A.S13, s14: A.S14, s15: A.S15, s16: A.S16, s17: A.S17, s18: A.S18, s19: A.S19,
  s20: A.S20, s21: A.S21, s22: A.S22, s23: A.S23, s24: A.S24, s25: A.S25, s26: A.S26,
};
