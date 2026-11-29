"""Tender detective (spec 7.3): from one real tender back to the public signals that came before it.

Seven fixed steps per tender. Each step adds an entry to the trace file data/detective/traces/<chain>.json.
1. Read the tender: buyer, unit, CPV, title, description, documents, value tier, EU funds flag.
2. Make search keys: buyer entity and name variants, unit, product terms in the tender language and in English,
   related CPV codes, place. The cheap tier translates product terms only when no product class is found (cached).
3. Query the signals table (every producer) for items public 1 day to 36 months before the tender.
4. Score each candidate: same buyer, same unit, product class, term overlap, CPV, place, time gap, family prior.
5. Ask the strong tier about the top candidates (default 10), all in one call per tender:
   "Does this item make this purchase more likely, and why?"
6. Keep the accepted signals and compute the lead times. A quote that is not exact text of the signal is replaced
   by the stored quote of the signal, which its producer copied from the source.
7. Write the chain with a one-sentence explanation in plain English.

Run: uv run python -m backcast.detective.engine [--sample N] [--tender-ref REF] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import statistics
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from pydantic import BaseModel
from unidecode import unidecode

from backcast.config import config, path
from backcast.db.store import connect, ops, read_rows, write_table
from backcast.desk.profiles import load_profiles
from backcast.detective.sample import field_of, pool, purchase_kind, award_index, stratify
from backcast.linker.buyers import fold, normalize_name, normalize_reg, lookup_buyer_id
from backcast.linker.hit_matcher import GENERIC_TERMS, PRODUCT_TERMS, SUPPRESS, stems
from backcast.llm.client import complete_many, estimate_usd, load_prompt, render
from backcast.models import Chain, ChainLink, FunnelRun, FunnelStage

log = logging.getLogger("backcast.detective")
WS, VERSION = "detective", "v1"
JUDGE, TERMS = "detective_judge.v2", "detective_terms.v1"
W = {"buyer": 3.0, "unit": 1.0, "product": 2.0, "terms": 1.5, "cpv": 1.0, "place": 0.5, "time": 1.0, "prior": 1.0}
MIN_SCORE = 5.0  # same buyer, time and a full family prior pass. Otherwise a topical overlap is needed
OUT_TOKENS_PER_ITEM = 110
# field -> family -> prior. K7 to K9: grants and papers announce instruments. K3: buildings announce furniture.
# K1, K11: minutes and contract clocks announce medical devices and services.
FAMILY_PRIOR = {
    "sup-instruments": {"papers_grants": 1.0, "permits_construction": 0.6, "contract_clock": 0.7, "minutes": 0.5},
    "sup-labfurniture": {"permits_construction": 1.0, "papers_grants": 0.6, "contract_clock": 0.6, "minutes": 0.6},
    "sup-medtech": {"contract_clock": 0.9, "minutes": 0.9, "permits_construction": 0.7, "papers_grants": 0.4},
    "other": {"contract_clock": 0.9, "minutes": 0.8, "permits_construction": 0.6, "papers_grants": 0.3},
}
# Paper mentions of an existing instrument and single-bid awards are weaker evidence than a grant or a plan.
KIND_FACTOR = {"instrument_seen": 0.5, "new_method": 0.5, "single_bid_award": 0.6}
# Product class -> field, for the family prior of tenders outside the three supplier profiles.
CLASS_FIELD = {c: f for f, cs in {
    "sup-instruments": "mass_spectrometer electron_microscope confocal_microscope micro_ct nmr xray_diffractometer "
                       "chromatography sequencer flow_cytometer lab_analyzer light_microscope spectrometer centrifuge "
                       "incubator ult_freezer autoclave rf_chamber",
    "sup-labfurniture": "cleanroom biosafety_cabinet fume_hood glove_box lab_furniture lab_bench",
    "sup-medtech": "imaging_mri imaging_ct imaging_xray ultrasound surgical_robot operating_table patient_monitor "
                   "endoscopy radiotherapy lab_diagnostics hospital_beds"}.items() for c in cs.split()}
MAX_PER_KIND = 3       # top candidates per signal kind, so one source cannot fill the whole list
# Title words count when at most TITLE_DF signals hold them. Description and document words count only when they are
# rare in tender texts (at most TEXT_DF notices), so boilerplate drops out and names such as "Noodi" stay.
TITLE_DF, TEXT_DF = 1000, 30
FAMILY_WORDS = {"papers_grants": "grant, project or paper", "permits_construction": "construction signal",
                "minutes": "board decision", "contract_clock": "earlier notice", "remote_sensing": "remote sensing signal"}

# Product classes: the hit matcher vocabulary, but terms of 4 letters or fewer must be whole words ("sem" is not
# "seminar", "tem" is not "temperature").
_CLASS_RX = {k: re.compile(r"\b(?:" + "|".join(re.escape(t) + (r"\b" if len(t) <= 4 else "") for t in v) + ")")
             for k, v in {**PRODUCT_TERMS, **GENERIC_TERMS}.items()}
_UNIT_WORDS = (r"(?:centre|center|institute|institut|department|faculty|clinic|klinik|laitos|tiedekunta|keskus|"
               r"klinikka|yksikko|avdelning|institution|fakultet|abteilung|lehrstuhl|fakultat|departement|faculte|"
               r"dipartimento|departamento|facultad|afdeling|faculteit|wydzial|katedra)")
# A unit phrase: up to 3 capitalized words, a unit word (also at the end of a compound), then "of" and capitalized words.
_UNIT = re.compile(r"((?:[A-Z][\w\-]* ){0,3}\w*(?i:" + _UNIT_WORDS + r")\b(?: (?:of|for|de|du|di|fur) (?:[A-Z][\w\-]* ?){1,3})?)")
_UNIT_STOP = set("which their within located research university hospital intends wants procure acquire tender "
                 "tenders purchase purchases the and with from new".split())


class Terms(BaseModel):
    terms: list[str]


class Judgement(BaseModel):
    item: int
    reason: str
    quote: str
    accepted: bool
    confidence: float


class Judgements(BaseModel):
    judgements: list[Judgement]


def classes_of(text: str | None) -> set[str]:
    t = fold(text or "")
    found = {k for k, rx in _CLASS_RX.items() if rx.search(t)}
    return {k for k in found if not (SUPPRESS.get(k, set()) & found)}


def short_title(title: str | None) -> str:
    """TED titles read 'Country – CPV label – own title'. Keep the own title."""
    parts = (title or "").split(" – ")
    return parts[-1] if len(parts) >= 3 else (title or "")


def clip(text: str | None, n: int) -> str:
    """A prefix of the text that ends at a word, so it stays exact source text."""
    t = (text or "").strip()
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0]


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().strip('"“”').strip()


def exact_quote(llm_quote: str, signal: dict) -> tuple[str, bool]:
    """(quote, verified). The LLM quote when it is exact text of the signal quote, else the stored signal quote."""
    q = _norm(llm_quote)
    if len(q) >= 12 and q in _norm(signal["quote"]):
        return q, True
    return clip(signal["quote"], 300), False


def unit_of(text: str, drop: set[str]) -> tuple[str | None, set[str]]:
    """First unit phrase (faculty, department, centre ...) and its distinctive words."""
    phrases = [fold(m.group(1)) for m in _UNIT.finditer(unidecode(text or "")[:4000])][:3]
    tokens = {w for p in phrases for w in re.findall(r"[a-z]{5,}", p)
              if w not in drop and w not in _UNIT_STOP and not re.fullmatch(r"[a-z]*" + _UNIT_WORDS, w)}
    return (phrases[0] if phrases else None), tokens


# --------------------------------------------------------------------------- context (loaded once per run)

def _rows(con, sql: str, params=None) -> list[dict]:
    rel = con.execute(sql, params or [])
    cols = [c[0] for c in rel.description]
    return [dict(zip(cols, r)) for r in rel.fetchall()]


class Context:
    def __init__(self, con):
        self.con = con
        self.signals = _rows(con, "SELECT signal_id, family, source, url, public_date, date_confidence, language, "
                                  "title, quote, quote_en, buyer_id, buyer_name, org_unit, location, country, kind, "
                                  "expected_purchase, cpv_guess, product_classes, details_json FROM signals")
        self.by_buyer, self.by_country = defaultdict(list), defaultdict(list)
        for s in self.signals:
            en = s["quote_en"] if s["quote_en"] != s["quote"] else ""
            text = " ".join(filter(None, [s["title"], s["expected_purchase"], (s["quote"] or "")[:800], en[:800]]))
            s["_classes"] = set(s["product_classes"] or []) | classes_of(text)
            s["_stems"] = stems(text)
            s["_cpv3"] = {c[:3] for c in s["cpv_guess"] or [] if c}
            s["_name"] = normalize_name(s["buyer_name"] or "")
            s["_text"] = fold(" ".join(filter(None, [s["org_unit"], s["title"], (s["quote"] or "")[:600]])))
            s["_tender_id"] = json.loads(s["details_json"] or "{}").get("tender_id")
            if s["buyer_id"]:
                self.by_buyer[s["buyer_id"]].append(s)
            if s["country"]:
                self.by_country[s["country"]].append(s)
        self.buyers = {b["buyer_id"]: b for b in _rows(con, "SELECT buyer_id, name, name_variants, reg_ids FROM buyers")}
        self.regs = {normalize_reg(r): bid for bid, b in self.buyers.items() for r in b["reg_ids"] or [] if r}
        self.profiles = load_profiles()
        self.awards = award_index(con)
        self.df = Counter(w for s in self.signals for w in s["_stems"])
        self.tender_df = Counter(w for (txt,) in con.execute(
            "SELECT coalesce(title, '') || ' ' || coalesce(left(description, 600), '') FROM notices").fetchall()
            for w in stems(txt))
        self.cpv_by_class = defaultdict(set)  # related CPV codes: supplier product lines of the same product class
        for p in self.profiles:
            for line in p.product_lines:
                self.cpv_by_class[line.product_class] |= {c[:3] for c in line.cpv_codes}


# --------------------------------------------------------------------------- step 1: read the tender

TENDER_COLS = ("notice_ref, tender_id, notice_type, published_at, origin, country, language, title, description, "
               "buyer_name, buyer_raw_id, buyer_id, cpv_codes, nuts_codes, value_tier, eu_funds, url, lots_json")


def _from_ted(ctx: Context, ref: str) -> dict | None:
    """A deep case tender that is not in the notices table: read it from the TED API (cached)."""
    from backcast.connectors import ted_api
    from backcast.connectors.ted_history import FIELDS, to_notice
    pub = ref.rsplit(":", 1)[-1]
    if not re.fullmatch(r"\d+-\d{4}", pub):
        return None
    items = ted_api.search(f"publication-number IN ({pub})", FIELDS).get("notices", [])
    r = to_notice(items[0]) if items else None
    if not r:
        return None
    r["buyer_id"] = ctx.regs.get(normalize_reg(r["buyer_raw_id"])) or lookup_buyer_id(r["buyer_name"], r["country"])
    r["eu_funds"] = None
    return {k: r.get(k) for k in [c.strip() for c in TENDER_COLS.split(",")]}


def read_tenders(ctx: Context, refs: list[str]) -> list[dict]:
    if not refs:
        return []
    marks = ",".join("?" * len(refs))
    found = {r["notice_ref"]: r for r in _rows(ctx.con, f"SELECT {TENDER_COLS} FROM notices WHERE notice_ref IN ({marks})", refs)}
    raws = dict(ctx.con.execute(f"SELECT notice_ref, raw FROM hf_notices WHERE notice_ref IN ({marks}) AND source = 'ted'",
                                refs).fetchall()) if _has_view(ctx.con, "hf_notices") else {}
    docs = dict(ctx.con.execute(
        f"SELECT notice_ref, string_agg(left(text, 1500), ' ') FROM hf_documents WHERE notice_ref IN ({marks}) "
        "AND text IS NOT NULL GROUP BY 1", refs).fetchall()) if _has_view(ctx.con, "hf_documents") else {}
    out = []
    for ref in refs:
        t = found.get(ref) or (_from_ted(ctx, ref) if ref.startswith("ted:") else None)
        if not t:
            log.warning("tender %s not found", ref)
            continue
        info, t["cpv_extra"], t["cities"] = ted_extras(raws.get(ref))
        lots = " ".join(f"{x.get('title') or ''} {x.get('description') or ''}" for x in json.loads(t.get("lots_json") or "[]"))
        t["documents"] = " ".join(filter(None, [info, lots, docs.get(ref)]))
        out.append(t)
    return out


def _flat(v) -> list[str]:
    if isinstance(v, dict):
        return [x for w in v.values() for x in _flat(w)]
    if isinstance(v, list):
        return [x for w in v for x in _flat(w)]
    return [str(v)] if v not in (None, "") else []


def ted_extras(raw: str | None) -> tuple[str, list[str], list[str]]:
    """Text, extra CPV codes and cities from the raw TED fields of a dataset notice (additional info, places)."""
    try:
        d = json.loads(raw) if raw else {}
    except ValueError:
        return "", [], []
    text = " ".join(dict.fromkeys(x for k, v in d.items() if k.startswith("additional-info") for x in _flat(v)))
    cpv = sorted({x for k, v in d.items() if k.startswith("additional-classification") for x in _flat(v)
                  if re.fullmatch(r"\d{8}", x)})
    cities = sorted({x.strip() for k, v in d.items() if k.startswith(("place-of-performance-city", "buyer-city"))
                     for x in _flat(v) if x.strip()})
    return text[:3000], cpv, cities


def _has_view(con, name: str) -> bool:
    return bool(con.execute("SELECT 1 FROM information_schema.tables WHERE table_name = ?", [name]).fetchall())


# --------------------------------------------------------------------------- step 2: search keys

def terms_job(t: dict) -> dict:
    tpl, ver = load_prompt(TERMS)
    return dict(tier="cheap", prompt=render(tpl, title=short_title(t["title"]), text=clip(t["description"], 600)),
                prompt_version=ver, workstream=WS, step="terms", schema=Terms, max_tokens=200)


def needs_translation(t: dict) -> bool:
    text = f"{short_title(t['title'])} {t['description'] or ''} {t['documents'][:1500]}"
    return (t["language"] or "en") != "en" and not classes_of(text)


def make_keys(ctx: Context, t: dict, english: list[str], field: str = "other") -> dict:
    title = short_title(t["title"])
    text = f"{title} {t['description'] or ''} {t['documents'][:1500]}"
    b = ctx.buyers.get(t["buyer_id"] or "", {})
    names = {normalize_name(n) for n in [t["buyer_name"], b.get("name"), *(b.get("name_variants") or [])] if n}
    name_words = {w for n in names for w in n.split()}
    classes = classes_of(text) | classes_of(" ".join(english))
    unit, unit_tokens = unit_of(f"{t['buyer_name'] or ''} {title} {t['description'] or ''}", name_words)
    own = {w for w in stems(f"{title} {' '.join(english)}") if ctx.df[w] <= TITLE_DF}
    own |= {w for w in stems(f"{t['description'] or ''} {t['documents'][:1500]}")
            if ctx.df[w] and ctx.tender_df[w] <= TEXT_DF}
    own -= {w[:6] for w in name_words}
    cpv3 = {c[:3] for c in [*(t["cpv_codes"] or []), *t["cpv_extra"]] if c and not c.endswith("000000")}
    related = set().union(*(ctx.cpv_by_class[c] for c in classes)) if classes else set()
    prior_field = field if field in FAMILY_PRIOR else "other"
    if prior_field == "other":
        prior_field = next((CLASS_FIELD[c] for c in sorted(classes) if c in CLASS_FIELD), "other")
    return dict(buyer_id=t["buyer_id"], prior_field=prior_field, names=sorted(names - {""}), unit=unit, unit_tokens=sorted(unit_tokens - own),
                classes=sorted(classes), english_terms=english, stems=sorted(own), cpv3=sorted(cpv3),
                cpv_related=sorted(related - cpv3), place=sorted({n[:4] for n in t["nuts_codes"] or [] if len(n) >= 4}),
                cities=sorted({fold(c) for c in t["cities"] if len(c) >= 4}),
                country=t["country"])


# --------------------------------------------------------------------------- steps 3 and 4: query and score

def features(s: dict, k: dict, published: date, field: str) -> dict:
    gap = (published - s["public_date"]).days
    f = {
        "buyer": float(bool(k["buyer_id"] and s["buyer_id"] == k["buyer_id"]) or bool(s["_name"] and s["_name"] in k["names"])),
        "unit": float(any(u in s["_text"] for u in k["unit_tokens"])),
        "product": float(bool(set(k["classes"]) & s["_classes"])),
        "terms": min(1.0, len(set(k["stems"]) & s["_stems"]) / 2),
        "cpv": 1.0 if set(k["cpv3"]) & s["_cpv3"] else 0.5 if set(k["cpv_related"]) & s["_cpv3"] else 0.0,
        "place": float(bool(s["location"] and s["location"][:4] in k["place"])
                       or any(re.search(rf"\b{re.escape(c)}", s["_text"]) for c in k["cities"])),
        "time": 1.0 if gap >= 180 else 0.5,  # R4: six months is already late, earlier is better
        "prior": FAMILY_PRIOR[k["prior_field"]].get(s["family"], 0.3) * KIND_FACTOR.get(s["kind"], 1.0),
    }
    f["score"] = round(sum(W[x] * f[x] for x in W), 3)
    f["lead_days"] = gap
    return f


def candidates(ctx: Context, t: dict, k: dict, field: str) -> list[tuple[dict, dict]]:
    """Signals public 1 day to 36 months before the tender that match the buyer, or the country plus the product,
    CPV, terms or place. Signals about this tender itself (other than its prior information notice) are left out."""
    hi = t["published_at"] - timedelta(days=1)
    lo = t["published_at"] - timedelta(days=round(config()["detective"]["lookback_months"] * 30.44))
    pool_ = {s["signal_id"]: s for s in ctx.by_buyer.get(k["buyer_id"] or "", []) + ctx.by_country.get(k["country"], [])}
    out = []
    for s in pool_.values():
        if not (lo <= s["public_date"] <= hi):
            continue
        if s["_tender_id"] and s["_tender_id"] == t["tender_id"] and s["kind"] != "prior_info_notice":
            continue
        f = features(s, k, t["published_at"], field)
        topical = f["product"] or f["cpv"] >= 1 or f["terms"] >= 0.67 or (f["place"] and s["family"] == "permits_construction")
        if f["buyer"] or (s["country"] == k["country"] and topical):
            out.append((s, f))
    out.sort(key=lambda x: (-x[1]["score"], -x[1]["lead_days"], x[0]["signal_id"]))
    return out


def select_top(cands: list[tuple[dict, dict]], n: int) -> list[tuple[dict, dict]]:
    """Best candidates with score >= MIN_SCORE, at most MAX_PER_KIND of one signal kind. Two producers can hold the
    same page with different quotes. Both stay, because together they tell the LLM more (Noodi is inside Sahkotalo)."""
    top, per_kind = [], Counter()
    for s, f in cands:
        if f["score"] >= MIN_SCORE and per_kind[s["kind"]] < MAX_PER_KIND and len(top) < n:
            top.append((s, f))
            per_kind[s["kind"]] += 1
    return top


# --------------------------------------------------------------------------- step 5: strong tier

def _item_text(i: int, s: dict, f: dict) -> str:
    lines = [f"[{i}] {s['family']} / {s['source']} / {s['kind']}, public {s['public_date']} "
             f"({f['lead_days']} days before the tender)",
             f"Organisation: {s['buyer_name'] or '-'}" + (f", unit: {s['org_unit']}" if s["org_unit"] else ""),
             f"Title: {clip(s['title'], 200)}",
             f"Quote: {clip(s['quote'], 700)}"]
    if s["quote_en"] and s["quote_en"] != s["quote"]:
        lines.append(f"English: {clip(s['quote_en'], 500)}")
    return "\n".join(lines)


def judge_job(t: dict, k: dict, top: list[tuple[dict, dict]]) -> dict:
    tpl, ver = load_prompt(JUDGE)
    prompt = render(tpl, tender_ref=t["notice_ref"], buyer_name=t["buyer_name"] or "-", country=t["country"],
                    unit=k["unit"] or "-", tender_date=t["published_at"], cpv=", ".join(t["cpv_codes"] or []) or "-",
                    value_tier=t["value_tier"], eu_funds={True: "yes", False: "no"}.get(t["eu_funds"], "unknown"),
                    title=short_title(t["title"]),
                    text=clip(f"{t['description'] or ''} {clip(t['documents'], 800)}", 1500),
                    items="\n\n".join(_item_text(i, s, f) for i, (s, f) in enumerate(top, 1)))
    return dict(tier="strong", prompt=prompt, prompt_version=ver, workstream=WS, step="judge", schema=Judgements,
                max_tokens=OUT_TOKENS_PER_ITEM * len(top) + 1500, extra={"reasoning": {"effort": "low"}})


def judge_cost(job: dict) -> float:
    return estimate_usd("strong", len(job["prompt"]), job["max_tokens"] - 1400)  # about 100 output tokens per item


# --------------------------------------------------------------------------- steps 6 and 7: links and chain

def explanation(accepted: list[tuple[dict, ChainLink]], n_checked: int) -> str:
    if not accepted:
        if not n_checked:
            return "No public signal from the 36 months before this tender matched its buyer or its product."
        return f"None of the {n_checked} signals checked from the 36 months before this tender made it more likely."
    s, link = max(accepted, key=lambda x: x[1].lead_days)
    head = "One accepted signal" if len(accepted) == 1 else f"The earliest of {len(accepted)} accepted signals"
    what = FAMILY_WORDS.get(s["family"], "signal")
    return (f"{head} came {link.lead_days} days before this tender: {'an' if what[0] in 'aeiou' else 'a'} {what} "
            f"from {s['source']}, public {s['public_date']}, \"{clip(s['title'], 90).rstrip(' ,.;:-')}\".")


def build_chain(t: dict, kind: str, top: list[tuple[dict, dict]], verdicts: Judgements | None,
                trace: list[dict]) -> tuple[Chain, list[tuple[dict, ChainLink]]]:
    by_item = {j.item: j for j in (verdicts.judgements if verdicts else [])}
    links, accepted, step6 = [], [], []
    for i, (s, f) in enumerate(top, 1):
        j = by_item.get(i)
        quote, verified = exact_quote(j.quote, s) if j else (clip(s["quote"], 300), False)
        link = ChainLink(signal_id=s["signal_id"], lead_days=f["lead_days"], score=f["score"],
                         accepted=bool(j and j.accepted), reason=j.reason if j else "No LLM answer for this item.",
                         quote=quote)
        links.append(link)
        step6.append(dict(signal_id=s["signal_id"], accepted=link.accepted, lead_days=link.lead_days,
                          confidence=max(0.0, min(1.0, j.confidence)) if j else None, quote_verified=verified))
        if link.accepted:
            accepted.append((s, link))
    trace.append(dict(step=6, name="keep accepted signals, lead times", links=step6))
    chain = Chain(
        chain_id=f"chain:{t['notice_ref']}", tender_ref=t["notice_ref"], tender_id=t["tender_id"],
        tender_title=short_title(t["title"]), tender_published=t["published_at"], buyer_id=t["buyer_id"],
        buyer_name=t["buyer_name"], country=t["country"], cpv_codes=t["cpv_codes"] or [], purchase_kind=kind,
        links_json=json.dumps([x.model_dump() for x in links], ensure_ascii=False),
        earliest_lead_days=max((x.lead_days for _, x in accepted), default=None),
        families=sorted({s["family"] for s, _ in accepted}), explanation=explanation(accepted, len(top)),
        detective_version=VERSION)
    trace.append(dict(step=7, name="write chain", chain_id=chain.chain_id, explanation=chain.explanation,
                      earliest_lead_days=chain.earliest_lead_days, families=chain.families))
    return chain, accepted


# --------------------------------------------------------------------------- run

def _ledger(step: str) -> float:
    return float(ops().execute("SELECT COALESCE(SUM(cost_usd), 0) FROM budget_ledger WHERE workstream = ? AND step = ?",
                               [WS, step]).fetchone()[0])


def _spent() -> float:
    return float(ops().execute("SELECT COALESCE(SUM(cost_usd), 0) FROM budget_ledger WHERE workstream = ?",
                               [WS]).fetchone()[0])


def chain_costs(weights: dict[str, float], run_usd: float, all_usd: float,
                old: dict[str, float] | None = None) -> dict[str, float]:
    """LLM cost per chain. Full run (old is None): the detective ledger total split by prompt size.
    One tender (old = the stored costs of its chains): only the calls of this run. A fully cached rerun costs
    nothing now, so the chain keeps its earlier cost."""
    if old is not None:
        return {c: round(run_usd, 6) if run_usd > 0 else old.get(c, 0.0) for c in weights}
    wsum = sum(weights.values()) or 1.0
    # shortcut: split by prompt size, not the exact cost per call; switch when the ledger stores a chain id
    return {c: round(all_usd * w / wsum, 6) for c, w in weights.items()}


def _trace_path(chain_id: str):
    return path("data") / "detective" / "traces" / (re.sub(r"[^\w.-]+", "_", chain_id) + ".json")


def detect(sample: int | None = None, tender_ref: str | None = None, dry_run: bool = False) -> dict:
    """Run the detective on the stratified sample (size `sample`, default config detective.sample_size) or on one
    tender. Dry run: steps 1 to 4 without the LLM, then print the cost estimate. Returns the run report."""
    cfg = config()["detective"]
    con = connect()
    ctx = Context(con)
    spent_before = _spent()
    if tender_ref:
        refs, pool_size = [tender_ref], 1
    else:
        rows = pool(con, classes_of)
        refs, pool_size = stratify(rows, sample or cfg["sample_size"]), len(rows)
    tenders = read_tenders(ctx, refs)                                                         # step 1
    traces = {t["notice_ref"]: [dict(step=1, name="read tender", notice_ref=t["notice_ref"], title=t["title"],
                                     buyer=t["buyer_name"], buyer_id=t["buyer_id"], cpv=t["cpv_codes"],
                                     published=str(t["published_at"]), value_tier=t["value_tier"],
                                     eu_funds=t["eu_funds"], documents_chars=len(t["documents"]))] for t in tenders}
    meta = {}
    for t in tenders:
        text = f"{short_title(t['title'])} {t['description'] or ''}"
        meta[t["notice_ref"]] = (field_of(text, t["cpv_codes"] or [], sorted(classes_of(text)), ctx.profiles),
                                 purchase_kind(t["buyer_id"], t["cpv_codes"], t["published_at"], ctx.awards,
                                               config()["backtest"]["cpv_match_digits"]))
    to_translate = [t for t in tenders if needs_translation(t)]
    if dry_run:
        english = {}
    else:
        answers = complete_many([terms_job(t) for t in to_translate])
        english = {t["notice_ref"]: a.terms[:6] for t, a in zip(to_translate, answers) if a}
    work = []
    for t in tenders:
        field, kind = meta[t["notice_ref"]]
        k = make_keys(ctx, t, english.get(t["notice_ref"], []), field)                                # step 2
        traces[t["notice_ref"]].append(dict(step=2, name="search keys", field=field, purchase_kind=kind, **k))
        cands = candidates(ctx, t, k, field)                                                  # step 3
        traces[t["notice_ref"]].append(dict(step=3, name="query signals 0 to 36 months back", candidates=len(cands),
                                            by_family=dict(Counter(s["family"] for s, _ in cands))))
        top = select_top(cands, cfg["top_candidates"])                                        # step 4
        traces[t["notice_ref"]].append(dict(step=4, name="score candidates", min_score=MIN_SCORE, weights=W, top=[
            dict(signal_id=s["signal_id"], family=s["family"], **f) for s, f in top]))
        work.append((t, field, kind, k, cands, top, judge_job(t, k, top) if top else None))

    est_terms = sum(estimate_usd("cheap", len(terms_job(t)["prompt"]), 60) for t in to_translate) if dry_run else 0.0
    est = [judge_cost(w[6]) if w[6] else 0.0 for w in work]
    slice_usd = float(config()["budget"].get("slices_usd", {}).get(WS, 3.0))
    left = slice_usd - _spent()
    keep, total = [], 0.0
    for w, e in zip(work, est):  # deep cases come first in the sample order, so the budget cut keeps them
        if total + e > left and not tender_ref:
            continue
        keep.append(w)
        total += e
    print(f"detective: {len(work)} tenders, {sum(1 for w in work if w[6])} with candidates, "
          f"{sum(len(w[5]) for w in work)} candidates for the strong tier. Estimate USD {sum(est) + est_terms:.3f} "
          f"(terms {len(to_translate)} calls, USD {est_terms:.4f}). Slice left USD {left:.3f}. Kept {len(keep)} tenders.")
    if dry_run:
        return dict(dry_run=True, tenders=len(work), est_usd=round(sum(est) + est_terms, 4), kept=len(keep),
                    slice_left_usd=round(left, 4))

    verdicts = complete_many([w[6] for w in keep if w[6]])                                     # step 5
    it = iter(verdicts)
    chains, accepted_all = [], {}
    for t, field, kind, k, cands, top, job in keep:
        v = next(it) if job else None
        tr = traces[t["notice_ref"]]
        tr.append(dict(step=5, name="strong tier judgement", items=len(top), answered=bool(v),
                       judgements=[j.model_dump() for j in v.judgements] if v else []))
        chain, acc = build_chain(t, kind, top, v, tr)                                         # steps 6 and 7
        chains.append((chain, job))
        accepted_all[chain.chain_id] = acc
    cost_judge, cost_terms = _ledger("judge"), _ledger("terms")
    weights = {c.chain_id: (judge_cost(j) if j else 0.0) for c, j in chains}
    old = {r.chain_id: r.llm_cost_usd for r in read_rows("chains", "WHERE tender_ref = ?", [tender_ref])} \
        if tender_ref else None
    costs = chain_costs(weights, _spent() - spent_before, cost_judge + cost_terms, old)
    rows = []
    for c, _ in chains:
        c.llm_cost_usd = costs[c.chain_id]
        rows.append(c)
    if tender_ref:  # one tender: merge into the existing chains
        rows = [r for r in read_rows("chains") if r.chain_id not in {c.chain_id for c in rows}] + rows
    write_table("chains", rows, part="main")
    if not tender_ref:  # a full run replaces the chains, so old traces go too
        for old in _trace_path("x").parent.glob("*.json"):
            old.unlink()
    for c, _ in chains:
        p = _trace_path(c.chain_id)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(traces[c.tender_ref], default=str, ensure_ascii=False, indent=1))

    stages = [
        FunnelStage(stage="tenders in pool", count=pool_size, rule="first call of each procedure since 2019-06-01"),
        FunnelStage(stage="tenders sampled", count=len(refs), rule="deep cases, then 32 countries x 3 supplier fields x new or renewal"),
        FunnelStage(stage="tenders read", count=len(tenders), rule="step 1: notice, CPV, documents (TED API for deep cases outside the dataset)"),
        FunnelStage(stage="search keys built", count=len(tenders), llm_cost_usd=round(cost_terms, 6),
                    rule=f"step 2: buyer, unit, product terms, CPV, place. Cheap tier translated {len(to_translate)} titles"),
        FunnelStage(stage="signals scanned", count=len(ctx.signals), rule="step 3: every producer in the signals table"),
        FunnelStage(stage="candidates in window", count=sum(len(w[4]) for w in keep), rule="step 3: same buyer, or same country and product, CPV, terms or place, 1 day to 36 months before"),
        FunnelStage(stage="candidates to the strong tier", count=sum(len(w[5]) for w in keep), llm_cost_usd=round(cost_judge, 6),
                    rule=f"step 4 and 5: score >= {MIN_SCORE}, top {cfg['top_candidates']} per tender"),
        FunnelStage(stage="signals accepted", count=sum(len(a) for a in accepted_all.values()), rule="step 6: the strong tier says the item makes the purchase more likely"),
        FunnelStage(stage="chains with an accepted signal", count=sum(1 for a in accepted_all.values() if a), rule="step 7: chain written with lead times"),
    ]
    if not tender_ref:
        write_table("funnel_runs", [FunnelRun(run_id=f"detective-{datetime.now():%Y%m%dT%H%M%S}", created_at=datetime.now(),
                                              kind="detective", stages_json=json.dumps([s.model_dump() for s in stages]))],
                    part="detective")
    return report([c for c, _ in chains], accepted_all, meta)


def report(chains: list[Chain], accepted: dict, meta: dict) -> dict:
    leads = sorted(c.earliest_lead_days for c in chains if c.earliest_lead_days is not None)
    q = statistics.quantiles(leads, n=4) if len(leads) >= 2 else leads * 3
    with_signal = [c for c in chains if accepted.get(c.chain_id)]
    examples = []
    for c in sorted(with_signal, key=lambda c: (not c.tender_ref.startswith("ted:FI"), -(c.earliest_lead_days or 0)))[:5]:
        s, link = max(accepted[c.chain_id], key=lambda x: x[1].lead_days)
        examples.append(dict(tender=c.tender_ref, title=c.tender_title, buyer=c.buyer_name, signal=s["signal_id"],
                             url=s["url"], lead_days=link.lead_days, quote=link.quote, reason=link.reason,
                             explanation=c.explanation))
    return dict(
        chains=len(chains), with_accepted=len(with_signal),
        share_with_accepted=round(len(with_signal) / len(chains), 3) if chains else None,
        lead_days=dict(min=leads[0] if leads else None, p25=q[0] if leads else None, median=statistics.median(leads) if leads else None,
                       p75=q[2] if leads else None, max=leads[-1] if leads else None,
                       under_180=sum(x < 180 for x in leads), d180_365=sum(180 <= x <= 365 for x in leads),
                       over_365=sum(x > 365 for x in leads)),
        families=dict(Counter(f for c in with_signal for f in c.families)),
        accepted_by_family=dict(Counter(s["family"] for a in accepted.values() for s, _ in a)),
        countries=len({c.country for c in chains}), by_field=dict(Counter(meta[c.tender_ref][0] for c in chains)),
        by_kind=dict(Counter(c.purchase_kind for c in chains)),
        llm_usd=round(sum(c.llm_cost_usd for c in chains), 4), examples=examples)


def main() -> None:
    ap = argparse.ArgumentParser(description="Tender detective (spec 7.3)")
    ap.add_argument("--sample", type=int)
    ap.add_argument("--tender-ref")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    print(json.dumps(detect(a.sample, a.tender_ref, a.dry_run), indent=1, default=str, ensure_ascii=False))


if __name__ == "__main__":
    main()
