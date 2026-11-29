# Builds the captions from the voice word timings: src/captions.json (burned in by src/Video.tsx) and out/backcast.srt.
# Both come from the same chunks, so the burned-in captions and the SRT file always match. Run after vo/timeline.py.
# Usage: python3 vo/captions.py [out.srt]
import json, re, sys

FPS = json.load(open("video.config.json"))["fps"]
MAX_WORDS, MAX_CHARS = 10, 54
# The voice reads some words spelled out. The captions show them the usual way.
SHOW = {"M-C-P": "MCP"}


def split(ws):
    """One sentence -> lines of at most MAX_WORDS words and MAX_CHARS characters, split at a comma near the middle,
    else at the word boundary nearest the middle, so the lines stay balanced and a number keeps its unit."""
    text = " ".join(w[0] for w in ws)
    if len(ws) <= MAX_WORDS and len(text) <= MAX_CHARS or len(ws) < 2:
        return [ws]
    ends, n = [], 0
    for i, w in enumerate(ws[:-1]):
        n += len(w[0]) + 1
        ends.append((i, n))
    half = len(text) / 2
    commas = [(i, n) for i, n in ends if ws[i][0].endswith(",") and abs(n - half) < len(text) / 4]
    unit = lambda i: re.fullmatch(r"[\d$.,]+", ws[i][0]) is not None  # keep "742 days", "66 percent" together
    pool = commas or [(i, n) for i, n in ends if not unit(i)] or ends
    k = min(pool, key=lambda e: abs(e[1] - half))[0]
    return split(ws[:k + 1]) + split(ws[k + 1:])


def chunks(words):
    """[[word, start], ...] -> caption lines: one per sentence, long sentences split by split()."""
    out, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r"[.?!:]$", w[0]):
            out += split(cur)
            cur = []
    if cur:
        out += split(cur)
    return out


def show(text):
    for a, b in SHOW.items():
        text = text.replace(a, b)
    return text


def build(timeline, words):
    caps = []
    for row in timeline:
        ws = words.get(row["id"]) or []
        if not ws:
            continue
        cs = chunks(ws)
        voice_end = row["vo"]
        for i, c in enumerate(cs):
            start = c[0][1]
            end = cs[i + 1][0][1] if i + 1 < len(cs) else voice_end + 0.25
            caps.append({"from": row["from"] + row["voAt"] + round(start * FPS),
                         "to": row["from"] + row["voAt"] + round(end * FPS),
                         "text": show(" ".join(w[0] for w in c))})
    return caps


def srt_time(frame):
    ms = round(frame / FPS * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


if __name__ == "__main__":
    caps = build(json.load(open("src/timeline.json")), json.load(open("src/words.json")))
    assert all(c["to"] > c["from"] for c in caps), "a caption ends before it starts"
    assert all(a["to"] <= b["from"] + 1 for a, b in zip(caps, caps[1:])), "two captions overlap"
    json.dump(caps, open("src/captions.json", "w"), indent=1, ensure_ascii=False)
    out = sys.argv[1] if len(sys.argv) > 1 else "out/backcast.srt"
    open(out, "w").write("\n".join(f"{i}\n{srt_time(c['from'])} --> {srt_time(c['to'])}\n{c['text']}\n" for i, c in enumerate(caps, 1)))
    print(f"{len(caps)} captions -> src/captions.json, {out}")
