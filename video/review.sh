#!/usr/bin/env bash
# Review stills of a render (spec 15.3 review checklist): for each scene in src/timeline.json, a still at its start,
# middle and end (6 frames inside the edges), and one contact sheet per scene; plus one overview sheet of all middles.
# Usage: bash review.sh [out/backcast.mp4]   ->  out/review/<id>-{a,b,c}.png, out/review/sheet-<id>.png, out/review/all.png
set -euo pipefail
cd "$(dirname "$0")"
MP4=${1:-out/backcast.mp4}
OUT=out/review
rm -rf "$OUT"; mkdir -p "$OUT"
python3 - "$MP4" "$OUT" <<'PY'
import json, subprocess, sys
mp4, out = sys.argv[1:]
fps = json.load(open("video.config.json"))["fps"]
mids = []
for t in json.load(open("src/timeline.json")):
    a, n = t["from"], t["frames"]
    shots = {"a": a + 6, "b": a + n // 2, "c": a + n - 7}
    for k, f in shots.items():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{f / fps:.3f}", "-i", mp4, "-frames:v", "1", f"{out}/{t['id']}-{k}.png"], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", *sum((["-i", f"{out}/{t['id']}-{k}.png"] for k in "abc"), []),
                    "-filter_complex", "[0]scale=640:360[x];[1]scale=640:360[y];[2]scale=640:360[z];[x][y][z]hstack=3", f"{out}/sheet-{t['id']}.png"], check=True)
    mids.append(f"{out}/{t['id']}-b.png")
cols = 6
rows = -(-len(mids) // cols)
inputs = sum((["-i", m] for m in mids), [])
pads = "".join(f"[{i}]scale=320:180[m{i}];" for i in range(len(mids)))
grid = "".join(f"[m{i}]" for i in range(len(mids))) + f"xstack=inputs={len(mids)}:layout=" + "|".join(f"{(i % cols) * 320}_{(i // cols) * 180}" for i in range(len(mids))) + ":fill=white"
subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", pads + grid, f"{out}/all.png"], check=True)
print(f"{len(mids)} scenes -> {out}/sheet-*.png, {out}/all.png")
PY
