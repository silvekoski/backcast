"""Buyer resolver v1: deterministic grouping and keyword type rules.

Notices with the same country are merged when they share a normalized name or a
normalized registration id (union-find). No LLM.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

from unidecode import unidecode

from backcast.models import Buyer

LEGAL_SUFFIXES = {
    "oy", "oyj", "sr", "ab", "as", "asa", "gmbh", "ry", "rf", "kf", "iks", "hf", "sf", "ltd", "limited", "plc",
    "bv", "nv", "sa", "sas", "sarl", "spa", "srl", "sl", "ag", "eg", "ev", "kg", "aps", "a/s", "sp", "zoo",
    "s.r.o", "sro", "as.", "ky", "kommandiittiyhtio", "osakeyhtio",
}
# A registration id seen with more distinct names than this is treated as a placeholder.
MAX_NAMES_PER_REG = 25

# (type, patterns). First match wins, so the order matters: a university hospital is a hospital,
# Stadtwerke is a utility, a fylkeskommune is a region, an ammattikorkeakoulu is a university.
_RULES: list[tuple[str, list[str]]] = [
    ("defence", [
        r"puolustusvoim", r"\bforsvar", r"bundeswehr", r"\bdefen[cs]e", r"des armees", r"della difesa", r"de defensa",
        r"obrony narodowej", r"\bwojsk", r"armed forces", r"\barmy\b", r"\bnavy\b", r"air force", r"\bnato\b",
        r"kaitsevae", r"aizsardzibas", r"krasto apsaugos", r"materielverk", r"\bmilitar",
    ]),
    # Ministries and regional departments before the sector rules: "Consejeria de Educacion y Universidades".
    ("central_government", [r"\bminist"]),
    ("region", [r"\bconsejeria", r"\bconselleria", r"\bconseller"]),
    ("hospital", [
        r"sairaala", r"sjukhus", r"sykehus", r"sygehus", r"klinikum", r"\bklinik", r"hopital", r"hospital",
        r"ospedal", r"szpital", r"spital", r"nemocnic", r"korhaz", r"bolnic", r"ziekenhuis", r"krankenhaus",
        r"sairaanhoitopiiri", r"hyvinvointialue", r"hyvinvointiyhtyma", r"hus-yhtyma", r"azienda sanitaria",
        r"\basl\b", r"\bausl\b", r"\bulss\b", r"health service executive", r"\bhse\b", r"\bnhs\b", r"\bhelse\b",
        r"centre hospitalier", r"\bchu\b", r"\bchru\b", r"assistance publique", r"servicio de salud",
        r"servizio sanitario", r"health board", r"sjukvard", r"medisch centrum", r"medical cent", r"\bumc\b",
        r"sykehusinnkjop", r"\bregion .* sundhed", r"slimnic", r"haigla", r"nosokomei", r"\birccs\b", r"osakidetza",
    ]),
    ("university", [
        r"yliopisto", r"korkeakoulu", r"hogskol", r"universit", r"universid", r"uniwersytet", r"univerzit",
        r"univerza", r"sveuciliste", r"egyetem", r"panepistem", r"politecnico", r"politechnika", r"polytechni",
        r"hochschule", r"ulikool", r"\beth zurich", r"\bepfl\b", r"\bkth\b", r"\bdtu\b", r"\bntnu\b",
        r"karolinska institutet", r"ecole (normale|nationale|centrale) superieure", r"ecole polytechnique",
    ]),
    ("school", [
        r"school", r"schule", r"skola", r"skole", r"koulu", r"\blukio", r"\becole", r"\blycee", r"\bcollege\b",
        r"\bliceo", r"scuola", r"istituto (comprensivo|di istruzione|tecnico|professionale)", r"colegio", r"escola",
        r"escuela", r"instituto de educacion", r"szkol", r"gymnasium", r"gimnazj", r"opisto", r"iskola",
        r"koulutuskuntayhtyma", r"education and training board", r"kindergarten", r"paivakoti", r"\bkita\b",
    ]),
    ("research_institute", [
        r"institu", r"instytut", r"istituto", r"intezet", r"\bustav\b", r"tutkimus", r"forschung", r"research",
        r"onderzoek", r"recherche", r"ricerc", r"investigacion", r"\bcnrs\b", r"\binserm\b", r"\binria\b",
        r"\bcsic\b", r"max-planck", r"fraunhofer", r"helmholtz", r"leibniz", r"observator", r"academy of sciences",
        r"akademie ved", r"akademia nauk", r"tieteen", r"\bvtt\b", r"\bsintef\b", r"luonnonvarakeskus",
        r"ilmatieteen laitos", r"terveyden ja hyvinvoinnin laitos",
    ]),
    ("utility", [
        r"stadtwerke", r"energ", r"\bvesi", r"vesihuolto", r"\bwater", r"wasser", r"vatten", r"\bvann\b",
        r"\bvannverk", r"\beau\b", r"\baguas?\b", r"\bacqua", r"wodoci", r"electri", r"elektri", r"\bpower\b",
        r"sahko", r"\bkraft", r"\bgas\b", r"fjernvarme", r"fjarrvarme", r"kaukolampo", r"avfall", r"jatehuolto",
        r"\bjate", r"afval", r"abfall", r"\bwaste", r"\bbahn\b", r"railway", r"jernbane", r"\bmetro\b",
        r"airport", r"lentoasema", r"finavia", r"\bsatama", r"\bhavn\b", r"\bhamn\b", r"\bport of\b", r"\bvr\b",
        r"ymparistopalvelut", r"liikenne", r"\bruter\b", r"\bposti\b",
        r"\bdb netz", r"infrago", r"\bdrahy\b", r"\bbane nor\b", r"linnatransport", r"verkehrsverbund",
    ]),
    ("region", [
        r"\bregion", r"\bregiao", r"fylkeskommune", r"\bfylke", r"landsting", r"maakunta", r"\bliitto\b",
        r"provincie", r"provincia", r"\bprovince", r"provinz", r"landkreis", r"\bkreis\b", r"county council",
        r"\bcounty\b", r"departement", r"conseil regional", r"diputacion", r"generalitat", r"junta de",
        r"comunidad autonoma", r"\bkraj\b", r"wojewodztw", r"marszalkowsk", r"zupanij", r"varmegye",
        r"megyei onkormanyzat", r"\bjudet", r"\boblast", r"periferei", r"bundesland", r"freistaat",
        r"\bcanton", r"\bkanton",
    ]),
    ("municipality", [
        r"\bkunta", r"kaupunki", r"kommun", r"gemeente", r"gemeinde", r"\bcommune", r"\bcomune", r"\bgmina",
        r"\bstad\b", r"\bstads", r"\bstadt", r"\bcity\b", r"\btown\b", r"borough", r"municip", r"ayuntamiento",
        r"ajuntament", r"concello", r"camara municipal", r"\bmairie", r"\bville de", r"\bmiasto", r"urzad miasta",
        r"\bmesto\b", r"\bobec\b", r"obcina", r"opcina", r"\bgrad\b", r"\bvaros", r"onkormanyzat", r"obshchin",
        r"\bdemos\b", r"savivaldyb", r"novads", r"pasvaldib", r"\bvald\b", r"\blinn\b", r"\bcouncil\b",
        r"kuntayhtyma", r"\bstadsbestuur", r"\bmagistrat",
    ]),
    ("central_government", [
        r"minist", r"\bbundes", r"\brijks", r"federal", r"virasto", r"verket\b", r"styrelsen\b", r"direktorat",
        r"\bstatens\b", r"\bvaltion", r"\bstate\b", r"agencia estatal", r"\bhansel\b", r"senaatti",
        r"keha-keskus", r"kansanelakelaitos", r"\bely-keskus", r"\bpoliisi", r"\bpolice\b", r"\bpolizei", r"\bpolitiet", r"tulli",
        r"verohallinto", r"kansallis", r"\bnational\b", r"\bnationale?\b", r"\bnazionale\b", r"\bnacional\b",
    ]),
]
_COMPILED = [(t, re.compile("|".join(ps))) for t, ps in _RULES]

# Fallback from TED eForms fields when no keyword matches.
_ACTIVITY = {
    "defence": "defence", "health": "hospital", "education": "school",
    "electricity": "utility", "gas-heat": "utility", "water": "utility", "rail": "utility",
    "urban-railway": "utility", "port": "utility", "airport": "utility", "post": "utility", "gas-oil": "utility",
}
_LEGAL = {"cga": "central_government", "body-pl-cga": "central_government", "pub-undert-cga": "central_government",
          "ra": "region", "body-pl-ra": "region", "la": "municipality", "body-pl-la": "municipality"}


def fold(text: str) -> str:
    return re.sub(r"\s+", " ", unidecode(text or "").lower()).strip()


def normalize_name(name: str) -> str:
    """Lowercase, ASCII fold, drop punctuation and legal suffixes."""
    words = re.sub(r"[^a-z0-9/]+", " ", fold(name)).split()
    while words and words[-1] in LEGAL_SUFFIXES:
        words.pop()
    while words and words[0] in LEGAL_SUFFIXES:
        words.pop(0)
    return " ".join(words)


def normalize_reg(reg: str | None) -> str | None:
    """Digits only when the id has at least 4 digits, else upper alphanumerics. None for junk."""
    if not reg:
        return None
    digits = re.sub(r"\D", "", reg)
    if len(digits) >= 4:
        return digits.lstrip("0") or None
    alnum = re.sub(r"[^A-Z0-9]", "", reg.upper())
    return alnum if len(alnum) >= 4 else None


def classify(name: str, activities: list[str] | None = None, legal_types: list[str] | None = None) -> str:
    text = fold(name)
    for btype, rx in _COMPILED:
        if rx.search(text):
            return btype
    for a in activities or []:
        if a in _ACTIVITY:
            return _ACTIVITY[a]
    for lt in legal_types or []:
        if lt in _LEGAL:
            return _LEGAL[lt]
    return "other"


def resolve(rows: list[dict]) -> tuple[list[Buyer], dict[str, str]]:
    """rows: dicts with notice_ref, country, buyer_name, buyer_raw_id, and optional lists
    `activities` and `legal_types`. Returns (buyers, notice_ref -> buyer_id)."""
    parent: dict[tuple, tuple] = {}

    def find(x: tuple) -> tuple:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: tuple, b: tuple) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    names_per_reg: dict[tuple, set] = defaultdict(set)
    keyed = []
    for r in rows:
        if not r.get("buyer_name") or not normalize_name(r["buyer_name"]):
            continue
        c = r["country"]
        nk = ("n", c, normalize_name(r["buyer_name"]))
        reg = normalize_reg(r.get("buyer_raw_id"))
        rk = ("r", c, reg) if reg else None
        if rk:
            names_per_reg[rk].add(nk)
        keyed.append((r, nk, rk))
    for r, nk, rk in keyed:
        find(nk)
        if rk and len(names_per_reg[rk]) <= MAX_NAMES_PER_REG:
            union(nk, rk)

    groups: dict[tuple, list] = defaultdict(list)
    for r, nk, rk in keyed:
        groups[find(nk)].append(r)

    buyers, mapping, used = [], {}, Counter()
    for root, members in sorted(groups.items()):
        regs = Counter(normalize_reg(m.get("buyer_raw_id")) for m in members if normalize_reg(m.get("buyer_raw_id")))
        names = Counter(m["buyer_name"].strip() for m in members)
        country = root[1]
        if regs:
            buyer_id = f"{country}-{regs.most_common(1)[0][0]}"
        else:
            buyer_id = f"{country}-n-{re.sub(r'[^a-z0-9]+', '-', root[2])[:60].strip('-')}"
        used[buyer_id] += 1
        if used[buyer_id] > 1:  # a capped placeholder reg id can be the top id of two components
            buyer_id = f"{buyer_id}-{used[buyer_id]}"
        acts = [a for m in members for a in (m.get("activities") or [])]
        legal = [x for m in members for x in (m.get("legal_types") or [])]
        btype = "other"
        for nm, _ in names.most_common():
            btype = classify(nm)
            if btype != "other":
                break
        if btype == "other":
            btype = classify("", [a for a, _ in Counter(acts).most_common()], [x for x, _ in Counter(legal).most_common()])
        raw_ids = sorted({m["buyer_raw_id"].strip() for m in members if m.get("buyer_raw_id")})
        buyers.append(Buyer(buyer_id=buyer_id, name=names.most_common(1)[0][0], name_variants=sorted(names),
                            reg_ids=raw_ids, country=country, buyer_type=btype, n_notices=len(members)))
        for m in members:
            mapping[m["notice_ref"]] = buyer_id
    return buyers, mapping


_LOOKUP: dict[str, list[tuple[str, str]]] | None = None


def lookup_buyer_id(name: str | None, country: str | None) -> str | None:
    """Resolve a buyer name from an outside source to a buyer entity of the same country.
    Exact normalized name first, then a unique token-subset match of at least two words."""
    global _LOOKUP
    if not name or not country:
        return None
    if _LOOKUP is None:
        from backcast.db.store import connect
        _LOOKUP = {}
        for bid, bname, variants, ctry in connect().execute(
                "SELECT buyer_id, name, name_variants, country FROM buyers").fetchall():
            for v in {bname, *(variants or [])}:
                _LOOKUP.setdefault(ctry, []).append((normalize_name(v), bid))
    key = normalize_name(name)
    rows = _LOOKUP.get(country, [])
    exact = {bid for n, bid in rows if n == key}
    if len(exact) == 1:
        return exact.pop()
    words = set(key.split())
    if len(words) < 2:
        return None
    subset = {bid for n, bid in rows if words <= set(n.split()) or (set(n.split()) <= words and len(n.split()) >= 2)}
    return subset.pop() if len(subset) == 1 else None
