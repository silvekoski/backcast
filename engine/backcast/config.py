"""Load config.yaml and .env once. Paths resolve against the repo root."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]


@lru_cache
def config() -> dict[str, Any]:
    load_dotenv(ROOT / ".env")
    return yaml.safe_load((ROOT / "config.yaml").read_text())


def path(key: str) -> Path:
    """Absolute path for a key under `paths:` in config.yaml."""
    return ROOT / config()["paths"][key]


def env(name: str) -> str | None:
    config()  # loads .env
    return os.environ.get(name)


def value_tier(eur: float | None) -> str:
    if eur is None or eur <= 0:
        return "unknown"
    a, b, c = config()["value_tiers_eur"]
    if eur < a:
        return "<100k"
    if eur < b:
        return "100k-1M"
    if eur < c:
        return "1M-10M"
    return ">10M"
