"""Check submission/submission.json and the plain-English copy (spec 15.7 and 0.7).

Usage: uv run python scripts/check_submission.py
Prints each problem and exits 1 if there is one, else prints "ok" and exits 0.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COPY = ROOT / "submission" / "copy"
SUBMISSION = ROOT / "submission" / "submission.json"

LIMITS = {"title": 80, "tagline": 140, "description": 5000}
LABELS = ["Demo", "Repo", "Video", "Slides", "Backtest report", "MCP guide"]
COPY_NAMES = ["title", "tagline", "description", "cover", "social", "release-notes", "deck", "readme-intro"]
FIRST_LINE = "Manual plain-English pass (Deft not available, see docs/DECISIONS.md D8)."
# The UI fills these placeholders from ui/public/data/*.json when it renders the cover, the social image (ui/src/pages/Cover.tsx) and the deck (ui/src/deck/data.ts).
UI_FILLED = {"cover", "social", "deck"}
NUMBER_SOURCES = [
    "ui/public/data/backtest.json",
    "docs/BACKTEST.md",
    "ui/public/data/backtest_extended.json",
    "docs/BACKTEST_EXTENDED.md",
    "docs/sources/viran-brief.md",
    "ui/public/data/budget.json",
    "config.yaml",
]
# Only the chains that the copy cites count, so the 1 MB chains.json does not make every number valid.
CHAINS = {
    "chain:ted:FI:340043-2026",  # Noodi biosafety cabinets
    "chain:ted:FI:420958-2026",  # Sähkötalo RF chamber
    "chain:ted:FI:448371-2026",  # Noodi incubators
    "chain:ted:FI:790608-2024",  # FINTIMS
}
NUM = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
PLACEHOLDER = re.compile(r"\{\{\w+\}\}")


def copy_text(md: str) -> str:
    """The text under "## Text" up to the next "## " heading, as ui/src/deck/copy.ts reads it."""
    m = re.search(r"^## Text[ \t]*\n(.*?)(?=^## |\Z)", md, re.M | re.S)
    return m.group(1).strip() if m else ""


def numbers(text: str) -> list[float]:
    return [float(t.replace(",", "")) for t in NUM.findall(PLACEHOLDER.sub("", text))]


def source_numbers() -> set[float]:
    texts = [(ROOT / p).read_text() for p in NUMBER_SOURCES]
    texts += [p.read_text() for p in sorted((ROOT / "cases").glob("*.yaml"))]
    chains = json.loads((ROOT / "ui/public/data/chains.json").read_text())
    texts += [json.dumps(c, ensure_ascii=False) for c in chains if c["chain"]["chain_id"] in CHAINS]
    out: set[float] = set()
    for v in (n for t in texts for n in numbers(t)):
        out |= {round(v, 4), round(v, 2)}
        if 0 < v < 1:  # shares and precision appear as percent, rounded as the UI does
            out |= {round(v * 100, 1), float(round(v * 100))}
    return out


def problems(sub: dict, copies: dict[str, str], known: set[float]) -> list[str]:
    out = []
    for field, limit in LIMITS.items():
        value = sub.get(field) or ""
        if not value:
            out.append(f"{field}: empty")
        if len(value) > limit:
            out.append(f"{field}: {len(value)} characters, limit {limit}")
        if ";" in value:
            out.append(f"{field}: semicolon")
        if field in copies and value != copy_text(copies[field]):
            out.append(f"{field}: differs from submission/copy/{field}.deft.md")
    desc = sub.get("description") or ""
    if sub.get("tagline") and sub["tagline"] in desc:
        out.append("description: repeats the tagline")
    if "http" in desc:
        out.append("description: contains a link")
    if "{{" in json.dumps(sub):
        out.append("submission.json: a {{placeholder}} remains")
    if "—" in json.dumps(sub, ensure_ascii=False):
        out.append("submission.json: em dash")
    if sub.get("published") is not False:
        out.append("published: must be false")
    links = sub.get("links") or []
    if len(links) > 6:
        out.append(f"links: {len(links)}, at most 6")
    for link in links:
        if link.get("label") not in LABELS:
            out.append(f"links: unknown label {link.get('label')!r}")
        if not str(link.get("url", "")).startswith("https://"):
            out.append(f"links: {link.get('label')}: not an https URL")
    for name, md in copies.items():
        text = copy_text(md)
        if md.splitlines()[0] != FIRST_LINE:
            out.append(f"{name}.deft.md: first line is not the manual pass note")
        if not text:
            out.append(f"{name}.deft.md: no '## Text' section")
        if "—" in md:
            out.append(f"{name}.deft.md: em dash")
        if ";" in text:
            out.append(f"{name}.deft.md: semicolon in the text")
        if "{{" in (PLACEHOLDER.sub("", text) if name in UI_FILLED else text):
            out.append(f"{name}.deft.md: a {{{{placeholder}}}} remains")
    intro = copy_text(copies.get("readme-intro", ""))
    if intro and intro not in (ROOT / "README.md").read_text():
        out.append("README.md: the 'What Backcast does' text differs from submission/copy/readme-intro.deft.md")
    beats = ROOT / "video" / "beats.json"
    if beats.exists() and json.loads(beats.read_text()).get("frozen") and not (COPY / "video-script.deft.md").exists():
        out.append("video/beats.json is frozen, but submission/copy/video-script.deft.md (the plain-English pass) is missing")
    for name, text in [("description", desc)] + [(n, copy_text(md)) for n, md in copies.items()]:
        bad = sorted({n for n in numbers(text) if round(n, 4) not in known})
        if bad:
            out.append(f"{name}: numbers not found in the sources: {', '.join(f'{n:g}' for n in bad)}")
    return out


def main() -> int:
    sub = json.loads(SUBMISSION.read_text())
    copies = {}
    for name in COPY_NAMES:
        path = COPY / f"{name}.deft.md"
        if path.exists():
            copies[name] = path.read_text()
        else:
            print(f"missing: {path.relative_to(ROOT)}")
            return 1
    found = problems(sub, copies, source_numbers())
    # Spec 15.8 item 6: every marketing text has a draft and a Deft version.
    found += [f"missing: submission/copy/{n}.draft.md" for n in COPY_NAMES if not (COPY / f"{n}.draft.md").exists()]
    for p in found:
        print(p)
    if not found:
        print(f"ok: title {len(sub['title'])}/80, tagline {len(sub['tagline'])}/140, description {len(sub['description'])}/5000, {len(sub['links'])} links")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
