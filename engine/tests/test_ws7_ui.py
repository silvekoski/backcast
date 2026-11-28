"""ws7 UI checks that need no browser: the loader covers every export file, and the fixtures match the contract."""
import json
import re
import subprocess
import sys
from pathlib import Path

from pydantic import TypeAdapter

from backcast.models import EXPORT_MODELS

ROOT = Path(__file__).resolve().parents[2]
UI = ROOT / "ui"


def test_loader_types_cover_every_export_file():
    src = (UI / "src/lib/data.ts").read_text()
    for name in EXPORT_MODELS:
        key = name.replace("<id>", "${string}")
        assert f'"{key}"' in src or f"`{key}`" in src, f"ui/src/lib/data.ts has no entry for {name}"


def test_fixtures_validate_against_models(tmp_path):
    subprocess.run([sys.executable, str(UI / "dev-fixtures/make_fixtures.py")], check=True, cwd=ROOT)
    out = UI / "dev-fixtures/data"
    for name, model in EXPORT_MODELS.items():
        if "<id>" in name:
            continue
        TypeAdapter(model).validate_python(json.loads((out / name).read_text()))


def test_built_index_uses_relative_paths():
    index = UI / "dist/index.html"
    if not index.exists():
        return  # build not run in this checkout
    html = index.read_text()
    assert not re.search(r'(src|href)="/', html), "assets must be relative for GitHub Pages"
    assert "<title>Backcast</title>" in html
