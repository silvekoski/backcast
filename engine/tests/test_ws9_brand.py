import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HEX = re.compile(r"#[0-9a-f]{6}")
ANSI = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"]
VHS_KEYS = {"name", "background", "foreground", "selection", "cursor", *ANSI, *("bright" + c.capitalize() for c in ANSI)}


def _text(name: str) -> str:
    md = (ROOT / "submission/copy" / f"{name}.draft.md").read_text()
    return md.split("## Text", 1)[1].split("\n## ", 1)[0].strip()


def test_vhs_theme_keys_and_colors():
    theme = json.loads((ROOT / "brand/vhs-theme.json").read_text())
    assert set(theme) == VHS_KEYS
    assert theme["background"] == "#ffffff" and theme["brightBlue"] == "#4a90f0" == theme["cursor"]
    assert all(HEX.fullmatch(v) for k, v in theme.items() if k != "name")


def test_tokens_match_kit_css():
    tokens = json.loads((ROOT / "brand/tokens.json").read_text())["color"]
    css = (ROOT / "refs/ui-starter-kit/src/index.css").read_text()
    for key, var in [("background", "background"), ("foreground", "foreground"), ("muted", "muted"),
                     ("border", "border"), ("primary", "primary"), ("good", "good"), ("warn", "warn"), ("bad", "bad")]:
        assert f"--{var}: {tokens[key]};" in css


def test_copy_drafts_plain_and_in_limits():
    for name in ["title", "tagline", "description", "readme-intro", "cover", "social", "release-notes"]:
        text = _text(name)
        assert "—" not in text and ";" not in text, name
        bare = re.sub(r"\{\{[a-z0-9_]+\}\}", "", text)
        # Allowed digits: list numbers, "3D", the version tag and the event name.
        assert not re.findall(r"\d", re.sub(r"(^\d\.|3D|v1\.0\.0|PromptHack 05|backcast\.mp4)", "", bare, flags=re.M)), name
    assert len(_text("title")) <= 80
    assert len(_text("tagline")) <= 140
