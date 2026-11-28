"""Finnish TED history for the room-to-purchase map and the construction signals.

Reads table `notices` rows with origin "ted_api" when ws1 wrote them. Otherwise it pulls the TED
search API (cached on disk by connectors/http.py) for buyers whose names mark a university,
research institute, hospital or university property company.
"""
from __future__ import annotations

import json
from pathlib import Path

from backcast.config import path
from backcast.connectors import ted_api

NAMES = ["yliopisto", "university", "korkeakoulu", "sairaanhoitopiiri", "hyvinvointialue", "sairaala", "HUS",
         "\"Teknologian tutkimuskeskus\"", "Luonnonvarakeskus", "\"Ilmatieteen laitos\"", "\"Terveyden ja hyvinvoinnin\"",
         "yliopistokiinteistöt"]
FIELDS = ["publication-number", "publication-date", "notice-type", "notice-title", "buyer-name", "classification-cpv"]
WORKS = ["45", "71"]
SUPPLY = ["30", "32", "33", "34", "38", "39", "42", "48"]


def _query(prefixes: list[str], since: str) -> str:
    names = " OR ".join(f"buyer-name~{n}" for n in NAMES)
    cpv = " ".join(f"{p}*" for p in prefixes)
    return f"buyer-country=FIN AND classification-cpv IN ({cpv}) AND publication-date>={since} AND ({names})"


def _norm(n: dict) -> dict:
    title = n.get("notice-title") or {}
    buyer = n.get("buyer-name") or {}
    names = next(iter(buyer.values()), []) if buyer else []
    return {
        "notice_ref": f"ted:FI:{n['publication-number']}",
        "publication_number": n["publication-number"],
        "published_at": n["publication-date"][:10],
        "notice_type": n.get("notice-type"),
        "title": title.get("fin") or title.get("eng") or next(iter(title.values()), ""),
        "buyer_name": names[0] if names else None,
        "buyer_names": names,
        "cpv_codes": sorted(set(n.get("classification-cpv") or [])),
        "url": ted_api.notice_url(n["publication-number"]),
    }


def pull(kind: str, since: str = "20160101", max_items: int = 15000) -> list[dict]:
    """kind: "works" or "supply". Cached as JSON lines under data/cascade/."""
    target: Path = path("data") / "cascade" / f"ted_fi_{kind}.jsonl"
    if target.exists():
        return [json.loads(line) for line in target.read_text().splitlines() if line]
    rows = [_norm(n) for n in ted_api.search_all(_query(WORKS if kind == "works" else SUPPLY, since), FIELDS, max_items)]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
    return rows


if __name__ == "__main__":
    for k in ("works", "supply"):
        print(k, len(pull(k)))
