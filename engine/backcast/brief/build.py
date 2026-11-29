"""Supplier brief for one signal card (spec 7.11).

Deterministic parts: contacts (OrgMapper), price intel (PriceAdvisor), installed base (table installed_base) and bid
notes (notice language and portal). The cheap tier writes talking points, spec gaps and questions from the chain and
the product line only (prompts/brief_pitch.v1.md). Nothing is sent and contacts are never exported as a list.
"""
from __future__ import annotations

from collections import Counter
from functools import lru_cache

from pydantic import BaseModel

from backcast.db.store import connect as _connect
from backcast.models import BidNotes, Brief, InstalledBase, ProductLine, SignalCard, SupplierProfile

PROMPT = "brief_pitch.v1"
PORTALS = {"ted": "TED (ted.europa.eu)", "hilma": "Hilma (hankintailmoitukset.fi)", "cloudia": "Cloudia (Finland)",
           "doffin": "Doffin (Norway)", "eavrop": "e-Avrop (Sweden)", "mercell": "Mercell", "udbud": "udbud.dk",
           "boamp": "BOAMP (France)", "placsp": "PLACSP (Spain)", "bkms": "BKMS (Germany)",
           "base_pt": "BASE (Portugal)", "acquistinretepa": "Acquisti in rete PA (Italy)"}
LANGS = {"FI": "Finnish (Swedish in some regions)", "SE": "Swedish", "NO": "Norwegian", "DK": "Danish",
         "DE": "German", "AT": "German", "FR": "French", "ES": "Spanish", "IT": "Italian", "NL": "Dutch",
         "BE": "Dutch or French", "PL": "Polish", "PT": "Portuguese", "EE": "Estonian", "IS": "Icelandic"}


@lru_cache(maxsize=1)
def _con():
    return _connect()  # one DuckDB connection per process, connect() builds every view


LANG_NAMES = {"fi": "Finnish", "sv": "Swedish", "no": "Norwegian", "nb": "Norwegian", "da": "Danish", "de": "German",
              "fr": "French", "es": "Spanish", "it": "Italian", "nl": "Dutch", "pl": "Polish", "pt": "Portuguese",
              "et": "Estonian", "lv": "Latvian", "lt": "Lithuanian", "cs": "Czech", "sk": "Slovak", "hu": "Hungarian",
              "ro": "Romanian", "bg": "Bulgarian", "el": "Greek", "hr": "Croatian", "sl": "Slovenian", "en": "English",
              "is": "Icelandic", "ga": "Irish", "mt": "Maltese"}


class Pitch(BaseModel):
    talking_points: list[str]
    spec_gaps: list[str]
    questions: list[str]


@lru_cache(maxsize=1)
def _buyer_notice_stats() -> dict[str, tuple[Counter, Counter]]:
    out: dict[str, tuple[Counter, Counter]] = {}
    for bid, lang, src, n in _con().execute(
            "SELECT buyer_id, language, source, count(*) FROM notices WHERE buyer_id IS NOT NULL GROUP BY ALL").fetchall():
        langs, srcs = out.setdefault(bid, (Counter(), Counter()))
        langs[lang or "?"] += n
        srcs[src] += n
    return out


def bid_notes(buyer_id: str | None, country: str | None, supplier: SupplierProfile) -> BidNotes:
    langs, srcs = _buyer_notice_stats().get(buyer_id or "", (Counter(), Counter()))
    lang = next((lang for lang, _ in langs.most_common() if lang != "?"), None)
    language = f"{LANG_NAMES.get(lang, lang)} (from this buyer's notices)" if lang else LANGS.get(country or "", f"official language of {country}")
    national = [s for s, _ in srcs.most_common() if s != "ted"]
    portal = PORTALS.get(national[0], national[0]) if national else (PORTALS["ted"] if srcs else "unknown")
    note = None
    if country and country != supplier.hq_country and not (lang or "").startswith("en"):
        note = (f"The tender documents will likely be in {language.split(' (')[0]}. {supplier.company} is based in "
                f"{supplier.hq_country}. A local representative in {country} may be needed for the bid.")
    return BidNotes(language=language, portal=portal, local_rep_note=note)


def installed_base(buyer_id: str | None, product_class: str, limit: int = 5) -> list[InstalledBase]:
    if not buyer_id:
        return []
    rel = _con().execute("SELECT * FROM installed_base WHERE buyer_id = ? ORDER BY instrument_class = ? DESC, "
                            "n_mentions DESC LIMIT ?", [buyer_id, product_class, limit])
    cols = [c[0] for c in rel.description]
    return [InstalledBase.model_validate(dict(zip(cols, r))) for r in rel.fetchall()]


def pitch_job(card: SignalCard, supplier: SupplierProfile, line: ProductLine, ib: list[InstalledBase],
              incumbent: str | None) -> dict:
    from backcast.llm.client import load_prompt, render
    template, version = load_prompt(PROMPT)
    evidence = "\n".join(f"- {s.public_date} {s.source}: {s.quote_en[:400]}" for s in card.signals[:5])
    installed = "; ".join(f"{i.brand or '?'} {i.model or ''} {i.instrument_class} (seen {i.first_year} to "
                          f"{i.last_year})" for i in ib) or "unknown"
    prompt = render(template, company=supplier.company, line_name=line.name, line_class=line.product_class,
                    models=", ".join(line.models) or "unknown", specs="; ".join(line.key_specs) or "unknown",
                    use_cases="; ".join(line.use_cases) or "unknown", buyer=card.buyer_name, country=card.country,
                    unit=card.org_unit or "unknown", expected=card.expected_purchase, installed=installed,
                    incumbent=incumbent or "unknown", evidence=evidence)
    return dict(tier="cheap", prompt=prompt, prompt_version=version, workstream="desk", step="brief_pitch",
                schema=Pitch, max_tokens=700)


def build_brief(card: SignalCard, supplier: SupplierProfile, line: ProductLine, chain: list[dict],
                org_mapper, price_advisor) -> tuple[Brief, dict]:
    """Deterministic brief plus the LLM job for its pitch (run the jobs in one batch, then call apply_pitch)."""
    price = price_advisor.advise(line.product_class, line.cpv_codes, card.buyer_id, card.country)
    ib = installed_base(card.buyer_id, line.product_class)
    brief = Brief(signal_id=card.card_id, supplier_id=supplier.supplier_id,
                  contacts=org_mapper.contacts(card.buyer_id, card.org_unit, line.product_class, chain),
                  price_intel=price, installed_base=ib, bid_notes=bid_notes(card.buyer_id, card.country, supplier))
    return brief, pitch_job(card, supplier, line, ib, price.incumbent)


def apply_pitch(brief: Brief, pitch: Pitch | None, cost_usd: float = 0.0) -> Brief:
    if pitch is not None:
        brief.talking_points, brief.spec_gaps, brief.questions = (
            pitch.talking_points[:3], pitch.spec_gaps[:3], pitch.questions[:3])
    brief.llm_cost_usd = round(cost_usd, 6)
    return brief
