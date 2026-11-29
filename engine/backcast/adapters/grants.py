"""GrantSource (spec 7.12, K7, K23): grant and funding decisions.

Viran can replace SignalTableGrants with its own EU and national grant scraper.
"""
from __future__ import annotations

import json
from datetime import date
from typing import Protocol, runtime_checkable

from backcast.db.store import connect

GRANT_KINDS = ("infrastructure_grant", "research_grant", "eu_project")


@runtime_checkable
class GrantSource(Protocol):
    def grants(self, as_of: date, source: str | None = None) -> list[dict]:
        """Grant signals public on or before as_of: signal columns plus title_en from the details."""
        ...


class SignalTableGrants:
    """Minimal version: the research.fi and CORDIS connectors (spec 7.2), read from table `signals`."""

    def grants(self, as_of: date, source: str | None = None) -> list[dict]:
        rel = connect().execute(
            "SELECT * FROM signals WHERE kind IN ? AND public_date <= ? AND (? IS NULL OR source = ?)",
            [list(GRANT_KINDS), as_of, source, source])
        cols = [c[0] for c in rel.description]
        rows = [dict(zip(cols, r)) for r in rel.fetchall()]
        for r in rows:
            r["title_en"] = json.loads(r["details_json"] or "{}").get("title_en")
        return rows
