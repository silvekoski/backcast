"""Hit matcher v1 for the backtest harness (spec 7.1 step 4, 7.5).

A prediction (buyer, CPV prefixes, expected purchase text, window) matches a real notice when the buyer is the same
entity, a CPV prefix matches and the text overlaps. Deterministic score first. Only borderline cases go to the
strong tier (`adjudicate`). `match_ted_api` looks for the same purchase on TED when the dataset sample misses it.

Score = 0.4 buyer + 0.3 CPV + 0.3 text, each part in 0..1.
- buyer: 1.0 same buyer_id, 0.9 same country and a buyer name with token_set_ratio >= 90. No buyer match, no candidate.
- CPV: 1.0 prefix match at `cpv_digits`, 0.5 at 2 digits, 0.5 when the prediction has no CPV, else 0.
- text: 1.0 when a product class is shared, else the share of the expected purchase word stems found in the notice.
Verdict: hit >= 0.85. Borderline >= 0.7 with text >= 0.2. Else miss.
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from functools import lru_cache
from typing import Literal

from pydantic import BaseModel
from rapidfuzz import fuzz

from backcast.linker.buyers import LEGAL_SUFFIXES, fold, normalize_name, normalize_reg
from backcast.linker.procedures import _STOP as PIN_WORDS

HIT, BORDERLINE, TEXT_MIN = 0.85, 0.70, 0.2
W_BUYER, W_CPV, W_TEXT = 0.4, 0.3, 0.3
NAME_MIN = 90
PROMPT = "adjudicate_hit.v1"

# Product class vocabulary (docs/PLAYBOOK_SPEC.md) as ASCII-folded word starts in the main languages.
PRODUCT_TERMS: dict[str, list[str]] = {
    "mass_spectrometer": ["mass spectromet", "massaspektromet", "masspektromet", "massenspektromet",
                          "spectrometre de masse", "spettrometr di massa", "espectrometro de masas", "spektrometr mas",
                          "icp-ms", "icp ms", "lc-ms", "gc-ms", "maldi", "tims", "orbitrap"],
    "electron_microscope": ["electron microscop", "elektronimikroskoop", "elektronmikroskop", "elektronenmikroskop",
                            "microscope electronique", "microscopio electronico", "microscopio elettronico",
                            "mikroskop elektronow", "scanning electron", "sem", "fesem", "fib-sem", "cryo-em", "tem"],
    "confocal_microscope": ["confocal", "konfokaal", "konfokal"],
    "micro_ct": ["micro-ct", "micro ct", "microct", "mikro-ct", "mikrotomogra", "microtomogra", "nano-ct", "nanoct"],
    "nmr": ["nmr", "nuclear magnetic resonance", "ydinmagneettinen resonanssi", "kernspinresonanz"],
    "xray_diffractometer": ["diffractomet", "diffraktomet", "xrd", "rontgendiffrak"],
    "chromatography": ["chromatogra", "kromatogra", "hplc", "uhplc"],
    "sequencer": ["sequencer", "sequencing", "sekvensoi", "sekvenser", "sequenzier", "sequenceur", "secuenciador",
                  "sequenziator", "novaseq", "nextseq"],
    "flow_cytometer": ["flow cytomet", "virtaussytomet", "flodescytomet", "flowcytomet", "durchflusszytomet",
                       "cytometre en flux", "citometr", "cytometr", "sytometr"],
    "lab_analyzer": ["analyzer", "analyser", "analysator", "analysaattor", "analyseur", "analizzator", "analizador",
                     "analizator"],
    "cleanroom": ["clean room", "cleanroom", "puhdastila", "renrum", "reinraum", "salle blanche", "camera bianca",
                  "sala limpia"],
    "biosafety_cabinet": ["biosafety cabinet", "biological safety cabinet", "safety cabinet", "microbiological safety",
                          "turvakaap", "laminar flow", "laminaarivirtauskaap", "sakerhetsbank", "sikkerhetsbenk",
                          "sicherheitswerkbank", "poste de securite microbiologique", "cappa a flusso laminare",
                          "cabina de seguridad biologica", "komora laminarn"],
    "fume_hood": ["fume hood", "fume cupboard", "vetokaap", "dragskap", "avtrekkskap", "laborabzug", "sorbonne",
                  "cappa chimica", "vitrina de gases", "dygestor"],
    "glove_box": ["glove box", "glovebox", "glove-box", "hansikaskaap", "handskbox", "handschuhbox", "boite a gants"],
    "incubator": ["incubat", "inkubaat", "inkubator", "brutschrank", "etuve"],
    "ult_freezer": ["ultra-low", "ultra low temperature", "ult freezer", "ultrapakastin", "syvapakastin", "frys",
                    "gefrier", "congelateur", "congelatore", "congelador", "zamrazark"],
    "centrifuge": ["centrifug", "sentrifug", "zentrifug", "sentrifuug"],
    "autoclave": ["autoclav", "autoklaav", "autoklav", "sterilisaattor", "sterilizer", "steriliser", "sterilisator",
                  "esterilizador", "sterilizzator"],
    "rf_chamber": ["anechoic", "kaiuton", "rf chamber", "rf-kammio", "radio frequency chamber", "ekofri", "echofrei",
                   "absorberhalle", "chambre anechoique", "camera anecoica", "camara anecoica"],
    "lab_furniture": ["laboratory furniture", "lab furniture", "laboratoriokaluste", "laboratoriemobler",
                      "labormobel", "mobilier de laboratoire", "arredi da laboratorio", "arredi per laboratorio",
                      "mobiliario de laboratorio"],
    "lab_bench": ["lab bench", "laboratory bench", "laboratoriopoyd", "labbank"],
    "imaging_mri": ["mri", "magnetic resonance imaging", "magneettikuvau", "magnetresonan", "magnetkamera",
                    "risonanza magnetica", "resonancia magnetica", "rezonans magnetyczn"],
    "imaging_ct": ["computed tomograph", "ct scanner", "ct-laite", "ct-laitteisto", "tietokonetomogra",
                   "datortomogra", "computertomogra", "tomodensitomet", "tomografia computerizada", "tomografo"],
    "imaging_xray": ["x-ray", "xray", "rontgen", "radiography", "radiograf", "mammogra", "angiogra", "fluorosc"],
    "ultrasound": ["ultrasound", "ultraaani", "ultraljud", "ultralyd", "ultraschall", "echograph", "ecograf",
                   "ultrason"],
    "surgical_robot": ["surgical robot", "kirurginen robotti", "leikkausrobot", "operationsrobot", "robot chirurg",
                       "robot quirurg", "da vinci"],
    "operating_table": ["operating table", "leikkauspoyd", "operationsbord", "operationstisch", "table d'operation",
                        "tavolo operatorio", "letto operatorio", "mesa quirurgica", "stol operacyjn"],
    "patient_monitor": ["patient monitor", "potilasmonitor", "patientmonitor", "patientenmonitor",
                        "moniteur patient", "monitor multiparametr", "valvontamonitor"],
    "endoscopy": ["endoscop", "endoskop", "laparoscop", "laparoskop", "artroskop", "arthroscop", "tahystys", "gastroscop", "colonoscop", "kolonoskop", "gastroskop"],
    "radiotherapy": ["radiotherap", "sadehoito", "stralbehandling", "stralebehandling", "strahlentherap",
                     "linear accelerator", "linac", "lineaarikiihdytin"],
    "lab_diagnostics": ["reagen", "in vitro diagnost", "ivd", "laboratoriotutkimu", "laboratory diagnost",
                        "laboratoriodiagnost", "diagnostic laborator"],
    "hospital_beds": ["hospital bed", "sairaalasang", "sjukhussang", "sykehusseng", "krankenhausbett", "pflegebett",
                      "lit medicalise", "letti degenza", "camas hospital"],
    "office_furniture": ["office furniture", "toimistokaluste", "kontorsmobler", "kontormobler", "buromobel",
                         "mobilier de bureau", "arredi per ufficio", "mobiliario de oficina"],
    "av_system": ["audiovisual", "av system", "av-jarjestelm", "av-laitte", "av-tekniik", "videoneuvottelu",
                  "videoconferenc", "videokonferen", "projector", "projektor"],
    "it_equipment": ["computer", "laptop", "tietokone", "kannettav", "datorer", "palvelin", "server", "workstation"],
    "fire_truck": ["fire truck", "fire engine", "paloauto", "sammutusauto", "brandbil", "feuerwehrfahrzeug",
                   "loschfahrzeug", "camion de pompiers", "autopompa", "vehiculo de bomberos",
                   "samochod pozarniczy", "brannbil"],
    "construction_machine": ["excavator", "kaivinkone", "gravemaskin", "gravmaskin", "bagger", "pelleteuse",
                             "escavatore", "excavadora", "koparka", "wheel loader", "pyoraskuormaaja", "hjullaster",
                             "radlader", "hjullastare"],
    "payroll_service": ["payroll", "palkanlaskent", "palkkahallin", "lonehanter", "lonnsadministras",
                        "lohnabrechnung"],
    "consumables": ["consumable", "kulutustarvik", "forbruksmateriell", "forbrukningsmaterial", "verbrauchsmaterial",
                    "consommable", "materiale di consumo", "material fungible"],
    "cleaning_service": ["cleaning service", "siivouspalvelu", "stadtjanst", "renholdstjenest", "reinigungsdienst",
                         "gebaudereinigung", "nettoyage", "servizi di pulizia", "servicio de limpieza", "sprzatani"],
    "construction_works": ["construction work", "rakennusurakka", "uudisrakennus", "perusparannus", "peruskorjaus",
                           "rakennustyo", "byggentreprenad", "nybyggnad", "totalentreprise", "totalentreprenad",
                           "bauleistung", "neubau", "travaux de construction", "lavori di costruzione",
                           "obras de construccion", "roboty budowlane"],
}
# Generic words count only when no more specific class of the same family is found.
GENERIC_TERMS: dict[str, list[str]] = {
    "light_microscope": ["microscop", "mikroskop", "mikroskoop", "widefield", "laajakentta", "valomikroskoop"],
    "spectrometer": ["spectromet", "spektromet", "spectrophotomet", "spektrofotomet", "ftir", "raman"],
}
SUPPRESS = {"light_microscope": {"electron_microscope", "confocal_microscope"}, "spectrometer": {"mass_spectrometer"},
            "imaging_ct": {"micro_ct"}, "imaging_xray": {"micro_ct", "xray_diffractometer"},
            "lab_analyzer": {"mass_spectrometer", "flow_cytometer"}}
_RX = {k: re.compile(r"\b(?:" + "|".join(re.escape(t) for t in v) + ")") for k, v in
       {**PRODUCT_TERMS, **GENERIC_TERMS}.items()}


def product_classes(text: str | None) -> set[str]:
    t = fold(text or "")
    found = {k for k, rx in _RX.items() if rx.search(t)}
    return {k for k in found if not (SUPPRESS.get(k, set()) & found)}


_WORD = re.compile(r"[a-z0-9]{4,}")
_STOP = set("with from that this will have been their about other into also tender tenders notice procurement "
            "purchase supply supplies delivery equipment system systems service services contract hankinta "
            "hankinnat toimitus laitteet laitteisto palvelut upphandling leverans anskaffelse levering beschaffung "
            "lieferung fourniture acquisition laboratory laboratorio laboratoire laboratorie laboratoriet facility "
            "building rakennus rakennukseen uuteen instrument instruments instrumentation infrastructure "
            "infrastructures research platform device devices".split())  # ws4: generic words gave one-word text hits
_STOP |= PIN_WORDS
# Words that say the notice buys parts, service or an upgrade for the item, not the item itself.
_ACCESSORY = re.compile(r"\b(?:sample prep|preparation|accessor|spare part|maintenance|service agreement|service contract"
                        r"|huolto|varaosa|tarvik|consumable|upgrade|paivity|reagen|kalibr|calibrat)")


def stems(text: str | None) -> set[str]:
    """Six-letter word starts, so that inflected forms (Finnish, German) still meet."""
    return {w[:6] for w in _WORD.findall(fold(text or "")) if w not in _STOP}


def cpv_set(codes, digits: int) -> set[str]:
    return {c[:digits] for c in codes or [] if c and len(c) >= digits}


class HitVerdict(BaseModel):
    verdict: Literal["hit", "miss"]
    reason: str


class Matcher:
    """In-memory indexes over candidate notices: by buyer_id and by (country, 3-digit CPV prefix)."""

    def __init__(self, candidates: list[dict], buyers: list[dict]):
        self.rows = candidates
        for r in self.rows:
            r["_text"] = " ".join(x for x in (r.get("title"), (r.get("description") or "")[:600]) if x)
            r["_classes"] = product_classes(r["_text"])
            r["_stems"] = stems(r["_text"])
            r["_bname"] = normalize_name(r.get("buyer_name") or "")
            r["_accessory"] = bool(_ACCESSORY.search(fold(r.get("title") or "")))
        self.by_buyer: dict[str, list[dict]] = defaultdict(list)
        self.by_cpv: dict[tuple, list[dict]] = defaultdict(list)
        for r in self.rows:
            if r.get("buyer_id"):
                self.by_buyer[r["buyer_id"]].append(r)
            for p in cpv_set(r.get("cpv_codes"), 3):
                self.by_cpv[(r["country"], p)].append(r)
        self.buyer_names: dict[tuple, str] = {}
        self.buyer_regs: dict[str, set] = defaultdict(set)
        for b in buyers:
            for n in b.get("name_variants") or [b["name"]]:
                self.buyer_names.setdefault((b["country"], normalize_name(n)), b["buyer_id"])
            self.buyer_regs[b["buyer_id"]] |= {normalize_reg(x) for x in b.get("reg_ids") or [] if normalize_reg(x)}

    def _pool(self, buyer_id, buyer_name, country, prefixes3) -> tuple[list[dict], str | None]:
        bid = buyer_id if buyer_id in self.by_buyer else None
        if not bid and buyer_name and country:
            bid = self.buyer_names.get((country, normalize_name(buyer_name)))
        if bid and bid in self.by_buyer:
            return self.by_buyer[bid], bid
        if not buyer_name or not country:
            return [], bid
        # Buyer not resolved: fuzzy name match among notices of the same country and CPV prefix.
        if not prefixes3:
            return [r for r in self.rows if r["country"] == country], bid
        pool = {id(r): r for p in prefixes3 for r in self.by_cpv.get((country, p), [])}
        return list(pool.values()), bid

    def match(self, buyer_id: str | None, buyer_name: str | None, country: str | None, cpv_prefixes: list[str],
              expected_purchase_text: str, window_start: date, window_end: date, cpv_digits: int = 3,
              top_k: int = 5) -> list[dict]:
        prefixes = [p for p in cpv_prefixes or [] if p]
        pool, bid = self._pool(buyer_id, buyer_name, country, {p[:3] for p in prefixes if len(p) >= 3})
        query = dict(buyer_id=bid or buyer_id, buyer_name=buyer_name, country=country, cpv_prefixes=prefixes,
                     expected_purchase_text=expected_purchase_text, window_start=window_start, window_end=window_end)
        exp_cls, exp_stems, qname = product_classes(expected_purchase_text), stems(expected_purchase_text), \
            normalize_name(buyer_name or "")
        exp_acc = bool(_ACCESSORY.search(fold(expected_purchase_text or "")))
        best: dict[str, dict] = {}
        for r in pool:
            if not window_start <= r["published_at"] <= window_end:
                continue
            if bid and r.get("buyer_id") == bid:
                b = 1.0
            elif qname and r["country"] == country and fuzz.token_set_ratio(qname, r["_bname"]) >= NAME_MIN:
                b = 0.9
            else:
                continue
            c = score_cpv(prefixes, r.get("cpv_codes"), cpv_digits)
            shared = exp_cls & r["_classes"]
            t = 1.0 if shared else (len(exp_stems & r["_stems"]) / len(exp_stems) if exp_stems else 0.0)
            if shared and r["_accessory"] and not exp_acc:
                t = 0.4  # same class, but parts or service for it: let the LLM decide or miss
            s = round(W_BUYER * b + W_CPV * c + W_TEXT * t, 3)
            cand = {k: v for k, v in r.items() if not k.startswith("_")}
            cand.update(score=s, verdict=verdict(s, t), parts=dict(buyer=b, cpv=c, text=round(t, 3),
                        classes=sorted(shared)), query=query)
            key = r.get("procedure_identifier") or r.get("tender_id") or r["notice_ref"]  # one per purchase
            if key not in best or (s, -r["published_at"].toordinal()) > (best[key]["score"],
                                                                          -best[key]["published_at"].toordinal()):
                best[key] = cand
        return sorted(best.values(), key=lambda x: (-x["score"], x["published_at"]))[:top_k]


def score_cpv(prefixes: list[str], codes, digits: int) -> float:
    if not prefixes:
        return 0.5
    if cpv_set(prefixes, digits) & cpv_set(codes, digits) or any(
            c.startswith(p) for p in prefixes for c in codes or [] if len(p) < digits):
        return 1.0
    return 0.5 if cpv_set(prefixes, 2) & cpv_set(codes, 2) else 0.0


def verdict(score: float, text: float) -> str:
    if score >= HIT:
        return "hit"
    if score >= BORDERLINE and text >= TEXT_MIN:
        return "borderline"
    return "miss"


# --------------------------------------------------------------------------- default instance over the tables

CANDIDATE_SQL = """
SELECT notice_ref, tender_id, notice_type, published_at, origin, country, title, description, buyer_id, buyer_name,
       buyer_raw_id, cpv_codes, url
FROM notices
WHERE notice_type IN ('competition', 'prior_info')
   OR (notice_type = 'award' AND tender_id NOT IN (SELECT tender_id FROM notices WHERE notice_type = 'competition')
       AND (origin = 'dataset' OR procedure_type = 'neg-wo-call'))
"""  # a TED API award counts only without a call. Else its call came earlier (in the dataset or in TED).


@lru_cache(maxsize=1)
def default_matcher() -> Matcher:
    from backcast.db.store import connect
    con = connect()
    rel = con.execute(CANDIDATE_SQL)
    cols = [c[0] for c in rel.description]
    cands = [dict(zip(cols, r)) for r in rel.fetchall()]
    rel = con.execute("SELECT buyer_id, name, name_variants, reg_ids, country FROM buyers")
    cols = [c[0] for c in rel.description]
    return Matcher(cands, [dict(zip(cols, r)) for r in rel.fetchall()])


def match(buyer_id: str | None, buyer_name: str | None, country: str | None, cpv_prefixes: list[str],
          expected_purchase_text: str, window_start: date, window_end: date, cpv_digits: int = 3,
          top_k: int = 5) -> list[dict]:
    """Ranked candidate notices for one prediction, best first. Each has score, verdict and parts."""
    return default_matcher().match(buyer_id, buyer_name, country, cpv_prefixes, expected_purchase_text,
                                   window_start, window_end, cpv_digits, top_k)


# --------------------------------------------------------------------------- LLM adjudication (borderline only)

def _prompt_jobs(borderline: list[dict]) -> list[dict]:
    from backcast.llm.client import load_prompt, render
    template, version = load_prompt(PROMPT)
    jobs = []
    for c in borderline:
        q = c["query"]
        jobs.append(dict(
            tier="strong", prompt_version=version, workstream="ws1", step="adjudicate_hit", schema=HitVerdict,
            max_tokens=200, prompt=render(
                template, buyer_name=q.get("buyer_name") or q.get("buyer_id") or "", country=q.get("country") or "",
                cpv_prefixes=", ".join(q.get("cpv_prefixes") or []) or "none",
                expected_purchase=q.get("expected_purchase_text") or "",
                window=f"{q['window_start']} to {q['window_end']}", notice_ref=c["notice_ref"],
                notice_buyer=c.get("buyer_name") or "", notice_date=c["published_at"],
                notice_cpv=", ".join(c.get("cpv_codes") or []), notice_title=c.get("title") or "",
                notice_text=(c.get("description") or "")[:1200])))
    return jobs


def adjudicate(candidates: list[dict], dry_run: bool = False) -> list[dict] | float:
    """Send only the borderline candidates to the strong tier (cached). Returns the candidates with the verdict
    set to hit or miss for the borderline ones (`adjudicated` True, `reason`). dry_run returns the USD estimate."""
    border = [c for c in candidates if c.get("verdict") == "borderline"]
    jobs = _prompt_jobs(border)
    if dry_run:
        from backcast.llm.client import estimate_usd
        return round(sum(estimate_usd("strong", len(j["prompt"]), 120) for j in jobs), 4)
    from backcast.llm.client import complete_many
    results = complete_many(jobs) if jobs else []
    verdicts = {id(c): r for c, r in zip(border, results)}
    out = []
    for c in candidates:
        if id(c) in verdicts:
            r = verdicts[id(c)]
            # A failed call keeps the case borderline. The harness must not count it as a hit.
            c = dict(c, verdict=r.verdict if r else "borderline", adjudicated=r is not None,
                     reason=r.reason if r else "llm call failed")
        out.append(c)
    return out


# --------------------------------------------------------------------------- TED API (the dataset is a sample)

_NOTICE_TYPES = "cn-standard cn-social cn-desg pin-cfc-standard pin-cfc-social qu-sy pin-only pin-buyer pmc veat " \
                "can-standard can-social can-desg"


def ted_name(name: str) -> str:
    """Buyer name safe for a TED expert query phrase: words only, legal suffixes dropped."""
    words = re.findall(r"[^\W_][\w\-&.]*", name or "")
    while words and words[-1].lower().strip(".") in LEGAL_SUFFIXES:
        words.pop()
    return " ".join(words)[:80]


def match_ted_api(buyer_name: str | None, country: str | None, cpv_prefixes: list[str], expected_purchase_text: str,
                  window_start: date, window_end: date, buyer_id: str | None = None, cpv_digits: int = 3,
                  top_k: int = 5, max_items: int = 100) -> list[dict]:
    """Search TED for the purchase when the dataset sample has no match. One cached API query per call.
    Returns scored candidates with origin "ted_api". Notices that the dataset already has are left out."""
    from backcast.connectors import ted_api
    from backcast.connectors.ted_history import FIELDS, ISO2, notice_type, to_notice
    name = ted_name(buyer_name or "")
    if not name or country not in ISO2:
        return []
    q = f'buyer-name ~ "{name}" AND buyer-country = {ISO2[country]}'
    prefixes = [p for p in cpv_prefixes or [] if re.fullmatch(r"\d{2,8}", p or "")]
    if prefixes:  # CPV division in the query (generic codes such as 38000000 are common), full depth in the score
        q += " AND classification-cpv IN (" + " ".join(sorted({p[:2] + "*" for p in prefixes})) + ")"
    q += f" AND publication-date >= {window_start:%Y%m%d} AND publication-date <= {window_end:%Y%m%d}"
    q += f" AND notice-type IN ({_NOTICE_TYPES})"
    items = list(ted_api.search_all(q, FIELDS, max_items=max_items))
    have = _dataset_pubnos()
    called = {it.get("procedure-identifier") for it in items if notice_type(it.get("notice-type")) == "competition"}
    rows = []
    for it in items:
        if it["publication-number"] in have:
            continue
        r = to_notice(it)
        if not r or (r["notice_type"] == "award" and it.get("procedure-identifier") in called):
            continue
        r["buyer_id"] = buyer_id if _same_buyer(buyer_id, r) else None
        rows.append(r)
    m = Matcher(rows, [])
    return m.match(buyer_id, buyer_name, country, cpv_prefixes, expected_purchase_text, window_start, window_end,
                   cpv_digits, top_k)


@lru_cache(maxsize=1)
def _dataset_pubnos() -> frozenset:
    from backcast.connectors.ted_history import dataset_pubnos
    return frozenset(dataset_pubnos())


def _same_buyer(buyer_id: str | None, row: dict) -> bool:
    if not buyer_id:
        return False
    reg = normalize_reg(row.get("buyer_raw_id"))
    return bool(reg) and reg in default_matcher().buyer_regs.get(buyer_id, set())
