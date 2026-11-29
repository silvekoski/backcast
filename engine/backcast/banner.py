"""The ASCII logo banner (brand/backcast-logo.txt, unchanged) in the kit accent color."""
from __future__ import annotations

from rich.console import Console
from rich.text import Text

from backcast.config import ROOT

LOGO = (ROOT / "brand" / "backcast-logo.txt").read_text()
ACCENT = "#4a90f0"


def print_banner(console: Console | None = None) -> None:
    # rich drops the color when the output is not a color terminal
    (console or Console()).print(Text(LOGO.rstrip("\n"), style=ACCENT), highlight=False, soft_wrap=True)
