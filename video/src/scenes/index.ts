// One component per scene id in script.json (made from beats.json by npm run bind). A scene id without a component
// renders a placeholder card with its narration.
import type React from "react";
import { S00 } from "./S00";
import { S04 } from "./S04";

export const SCENES: Record<string, React.FC<{ dur: number }>> = { s00: S00, s27: S04 };
