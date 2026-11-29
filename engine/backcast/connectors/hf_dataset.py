"""Ingest the Hugging Face dataset notices into `notices`, `buyers` and contract clock `signals`.

Run: uv run python -m backcast.connectors.hf_dataset
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime

from backcast.config import path, value_tier
from backcast.connectors.contract_clock import DIRECT_SUBTYPES, signals_from_notices
from backcast.db.store import connect, write_table
from backcast.linker.buyers import resolve
from backcast.models import Notice

# Approximate EUR per unit of currency, late 2026. Values feed coarse tiers only.
EUR_RATES = {
    "EUR": 1.0, "NOK": 0.085, "SEK": 0.090, "DKK": 0.134, "ISK": 0.0068, "GBP": 1.16, "CHF": 1.06,
    "USD": 0.88, "PLN": 0.235, "CZK": 0.040, "HUF": 0.0025, "RON": 0.197, "BGN": 0.511,
}
# Main notice language by country. None where the country has more than one main language.
LANGUAGE = {
    "FI": "fi", "NO": "no", "DE": "de", "SE": "sv", "PL": "pl", "FR": "fr", "IT": "it", "NL": "nl", "ES": "es",
    "PT": "pt", "RO": "ro", "CZ": "cs", "DK": "da", "LT": "lt", "IE": "en", "HU": "hu", "HR": "hr", "AT": "de",
    "EE": "et", "GB": "en", "LV": "lv", "EL": "el", "GR": "el", "BG": "bg", "SI": "sl", "SK": "sk", "CY": "el",
    "IS": "is", "MT": "en",
}

SQL = """
WITH src AS (
  SELECT *,
    row_number() OVER (PARTITION BY notice_ref ORDER BY published_at NULLS LAST) AS rn,
    min(published_at) OVER (PARTITION BY tender_id) AS tender_pub,
    arg_min(title, published_at) OVER (PARTITION BY tender_id) AS tender_title,
    coalesce(value, list_sum([l.value FOR l IN lots])) AS v,
    coalesce(currency, list_filter([l.currency FOR l IN lots], lambda x: x IS NOT NULL)[1]) AS cur,
    list_min([l.contract_start FOR l IN lots]) AS cs,
    list_max([l.contract_end FOR l IN lots]) AS ce,
    from_json(json_extract(ted_fields, '$.eu_funds'), '["VARCHAR"]') AS euf,
    from_json(json_extract(ted_fields, '$.framework'), '["VARCHAR"]') AS fw,
    from_json(json_extract(ted_fields, '$.main_activity'), '["VARCHAR"]') AS activities,
    from_json(json_extract(ted_fields, '$.buyer_legal_type'), '["VARCHAR"]') AS legal_types
  FROM hf_notices
)
SELECT
  notice_ref, tender_id::VARCHAR AS tender_id, coalesce(notice_type, 'unknown') AS notice_type,
  -- link-only stub rows (no type, no date, no title) inherit the tender's first date and title
  CAST(timezone('Europe/Brussels', coalesce(published_at, tender_pub)) AS DATE) AS published_at,
  published_at IS NULL AS stub,
  source, 'dataset' AS origin, src.country, lang.language, coalesce(title, tender_title, '') AS title, description,
  buyer_name, buyer_id AS buyer_raw_id, procedure_type,
  coalesce(cpv_codes, []) AS cpv_codes, coalesce(nuts_codes, []) AS nuts_codes,
  v * fx.rate AS value_eur,
  CAST(timezone('Europe/Brussels', deadline) AS DATE) AS deadline, url, documents_url,
  cs AS contract_start, ce AS contract_end,
  coalesce(date_diff('day', cs, ce), list_max([l.contract_duration_days FOR l IN lots])) AS contract_duration_days,
  coalesce(list_distinct(list_filter([a.company FOR a IN awards], lambda x: nullif(trim(x), '') IS NOT NULL)), []) AS award_companies,
  list_min([a.tenders_received FOR a IN awards]) AS bids_min,
  CASE WHEN euf IS NOT NULL AND len(euf) > 0 THEN list_contains(euf, 'eu-funds') END AS eu_funds,
  CASE WHEN fw IS NOT NULL AND len(fw) > 0 THEN list_has_any(fw, ['fa-w-rc', 'fa-wo-rc', 'fa-mix']) END AS is_framework,
  coalesce(to_json(lots)::VARCHAR, '[]') AS lots_json, coalesce(to_json(awards)::VARCHAR, '[]') AS awards_json,
  activities, legal_types, rn
FROM src
LEFT JOIN fx ON fx.cur = src.cur
LEFT JOIN lang ON lang.country = src.country
ORDER BY notice_ref
"""


def load_notices() -> tuple[list[dict], int]:
    """Returns (rows, number of duplicate notice_ref rows dropped)."""
    con = connect()
    con.execute("CREATE TEMP TABLE fx (cur VARCHAR, rate DOUBLE)")
    con.executemany("INSERT INTO fx VALUES (?, ?)", list(EUR_RATES.items()))
    con.execute("CREATE TEMP TABLE lang (country VARCHAR, language VARCHAR)")
    con.executemany("INSERT INTO lang VALUES (?, ?)", list(LANGUAGE.items()))
    rel = con.execute(SQL)
    cols = [c[0] for c in rel.description]
    rows = [dict(zip(cols, r)) for r in rel.fetchall()]
    dupes = sum(1 for r in rows if r["rn"] > 1)
    rows = [r for r in rows if r["rn"] == 1]
    for r in rows:
        r["value_tier"] = value_tier(r["value_eur"])
    return rows, dupes


def subtype_direct_refs() -> set[str]:
    """prior_info notices whose eForms subtype (ted_fields, or the portal form field in raw) is a VEAT subtype."""
    sql = f"""SELECT DISTINCT notice_ref FROM hf_notices WHERE notice_type = 'prior_info' AND coalesce(
        json_extract_string(ted_fields, '$.notice_subtype'),
        regexp_extract(raw, '"(?:form_type|noticeSubType|codiceEform)"\\s*:\\s*"?(\\w+)', 1)) IN {DIRECT_SUBTYPES}"""
    return {r[0] for r in connect().execute(sql).fetchall()}


def run() -> dict:
    rows, dupes = load_notices()
    buyers, mapping = resolve(rows)
    for r in rows:
        r["buyer_id"] = mapping.get(r["notice_ref"])
    notices = [Notice.model_validate(r) for r in rows]
    n_notices = write_table("notices", notices, part="main")
    n_buyers = write_table("buyers", buyers, part="main")
    retrieved = datetime.fromtimestamp(path("hf_notices").stat().st_mtime).replace(microsecond=0)
    signals, no_url = signals_from_notices(notices, retrieved, subtype_direct_refs())
    n_signals = write_table("signals", signals, part="contract_clock")
    report = {
        "notices": n_notices, "duplicate_notice_refs_dropped": dupes,
        "stub_rows_inherited_date": sum(r["stub"] for r in rows),
        "notices_by_type": dict(Counter(n.notice_type for n in notices).most_common()),
        "notices_by_country": dict(Counter(n.country for n in notices).most_common()),
        "notices_with_buyer_id": sum(1 for n in notices if n.buyer_id),
        "buyers": n_buyers,
        "buyers_by_type": dict(Counter(b.buyer_type for b in buyers).most_common()),
        "buyers_by_country": dict(Counter(b.country for b in buyers).most_common()),
        "signals": n_signals, "signals_by_kind": dict(Counter(s.kind for s in signals).most_common()),
        "eligible_without_url": no_url,
    }
    return report


if __name__ == "__main__":
    print(json.dumps(run(), indent=1))
