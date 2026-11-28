"""Room-to-purchase map, learned from history (spec 7.7 step 7).

For each past construction award (CPV 45) of a university, research institute or hospital, count the supply
tenders (CPV 30, 32, 33, 34, 38, 39, 42, 48) of the same buyer in the next 36 months, per CPV class (4 digits).
The same count over the 36 months before the award gives a baseline. The counts come from data only. The cheap
tier only suggests a room type for each CPV class (prompt cascade_roomtype.v1).
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

from pydantic import BaseModel

from backcast.cascade import history
from backcast.cascade.signals import ted_buyer_type
from backcast.db.store import connect
from backcast.llm.client import complete, load_prompt

MAP_PATH = Path(__file__).parent / "room_purchase_map.json"
WINDOW = timedelta(days=36 * 30)
AWARD_TYPES = {"can-standard", "can-modif", "can-desg", "can-social", "veat", "award"}
ROOM_TYPES = ["bsl2_lab", "cell_culture_lab", "chemistry_lab", "cleanroom", "imaging_suite", "electron_microscopy_room",
              "rf_lab", "operating_room", "patient_room", "lecture_hall", "seminar_room", "office", "open_office",
              "silent_room", "workshop", "storage", "technical_room", "corridor", "other"]

# CPV prefix -> product class (docs/PLAYBOOK_SPEC.md vocabulary). Longest prefix wins.
CPV_CLASS = {
    "33152": "incubator", "33192350": "incubator", "42514": "biosafety_cabinet", "38511": "electron_microscope",
    "38510": "light_microscope", "38515": "light_microscope", "38519": "light_microscope", "38580": "micro_ct",
    "38433": "spectrometer", "384322": "chromatography", "38432": "lab_analyzer", "38434": "lab_analyzer",
    "38436": "lab_analyzer", "3843": "lab_analyzer", "38": "other", "3918": "lab_furniture", "391": "office_furniture",
    "3913": "office_furniture", "3232": "av_system", "3233": "av_system", "32": "av_system", "302": "it_equipment",
    "48": "it_equipment", "33111": "imaging_xray", "33113": "imaging_mri", "33115": "imaging_ct", "33112": "ultrasound",
    "33191": "autoclave", "33192": "hospital_beds", "33195": "patient_monitor", "33168": "endoscopy",
    "33162": "operating_table", "33151": "radiotherapy", "3314": "consumables", "3369": "consumables",
    "33124": "lab_diagnostics", "33696": "lab_diagnostics", "42513": "ult_freezer", "42931": "centrifuge",
    "42992200": "rf_chamber", "34": "other", "39": "other", "33": "other", "42": "other", "30": "it_equipment",
}


# Human rule: rooms that take a product class. Joined with the cheap-tier suggestions per CPV class.
CLASS_ROOMS = {
    "incubator": ["cell_culture_lab", "bsl2_lab"], "biosafety_cabinet": ["bsl2_lab", "cell_culture_lab"],
    "ult_freezer": ["cell_culture_lab", "bsl2_lab", "storage"], "centrifuge": ["cell_culture_lab", "chemistry_lab"],
    "autoclave": ["bsl2_lab", "technical_room"], "fume_hood": ["chemistry_lab"], "glove_box": ["chemistry_lab"],
    "light_microscope": ["cell_culture_lab", "imaging_suite"], "electron_microscope": ["electron_microscopy_room"],
    "micro_ct": ["imaging_suite", "electron_microscopy_room"], "spectrometer": ["chemistry_lab"],
    "chromatography": ["chemistry_lab"], "lab_analyzer": ["chemistry_lab", "cell_culture_lab"],
    "lab_furniture": ["chemistry_lab", "cell_culture_lab", "bsl2_lab"], "office_furniture": ["office", "open_office"],
    "av_system": ["lecture_hall", "seminar_room"], "it_equipment": ["office", "open_office"],
    "rf_chamber": ["rf_lab"], "imaging_xray": ["imaging_suite"], "imaging_ct": ["imaging_suite"],
    "imaging_mri": ["imaging_suite"], "ultrasound": ["patient_room"], "hospital_beds": ["patient_room"],
    "patient_monitor": ["patient_room", "operating_room"], "operating_table": ["operating_room"],
    "endoscopy": ["operating_room"], "lab_diagnostics": ["chemistry_lab"],
}


def product_class(cpv: str) -> str:
    return next((CPV_CLASS[p] for p in sorted(CPV_CLASS, key=len, reverse=True) if cpv.startswith(p)), "other")


def buyer_key(name: str | None) -> str | None:
    """Normalize a buyer so that a property company and its user, or a hospital district and the wellbeing
    county that followed it in 2023, share one key. Returns None when the name is not a research buyer."""
    low = (name or "").lower().strip()
    btype = ted_buyer_type(low)
    if not btype:
        return None
    if low.startswith(("hus", "helsingin ja uudenmaan")):
        return "hospital|hus"
    if "yliopistokiinteist" in low and low.startswith("suomen"):
        return None  # SYK owns buildings of many universities, the user is unknown
    first = re.split(r"[\s,]+", low)[0]
    first = re.sub(r"-?(yliopistokiinteistöt|yliopisto|korkeakoulusäätiö|sairaalat)$", "", first)
    first = re.sub(r"(n|en)$", "", first) if btype == "university" else first
    return f"{btype}|{first}"


def _rows() -> tuple[list[dict], list[dict]]:
    """Construction awards and supply notices from TED history and from table `notices`."""
    works = [n for n in history.pull("works") if any(c.startswith("45") for c in n["cpv_codes"])]
    supply = history.pull("supply")
    con = connect()
    for kind, prefixes, target in (("works", ["45"], works), ("supply", ["30", "32", "33", "34", "38", "39", "42", "48"], supply)):
        rows = con.execute(f"""
            SELECT notice_ref, CAST(published_at AS VARCHAR), notice_type, title, buyer_name, cpv_codes, url
            FROM notices WHERE country = 'FI'
              AND list_has_any(list_transform(cpv_codes, lambda x: left(x, 2)), {prefixes})""").fetchall()
        seen = {n["notice_ref"] for n in target}
        for ref, pub, ntype, title, buyer, cpv, url in rows:
            if ref not in seen:
                target.append({"notice_ref": ref, "published_at": pub, "notice_type": ntype, "title": title,
                               "buyer_name": buyer, "cpv_codes": cpv, "url": url})
    return works, supply


def learn(min_evidence: int = 2) -> dict:
    works, supply = _rows()
    awards = {}
    for n in works:
        key = buyer_key(n["buyer_name"])
        if key and n["notice_type"] in AWARD_TYPES:
            # one project per buyer and normalized title, at its first award date
            pk = (key, re.sub(r"\W+", " ", (n["title"] or "").lower())[-80:])
            if pk not in awards or n["published_at"] < awards[pk]["published_at"]:
                awards[pk] = n
    by_buyer: dict[str, list[dict]] = defaultdict(list)
    seen_supply = set()
    for n in supply:
        key = buyer_key(n["buyer_name"])
        dedup = (key, re.sub(r"\W+", " ", (n["title"] or "").lower())[-80:])
        if key and dedup not in seen_supply:
            seen_supply.add(dedup)
            by_buyer[key].append(n)
    after: dict[tuple, set] = defaultdict(set)
    before: dict[tuple, set] = defaultdict(set)
    notices_after: dict[tuple, int] = defaultdict(int)
    examples: dict[tuple, list] = defaultdict(list)
    buyers: dict[tuple, set] = defaultdict(set)
    class_votes: dict[tuple, dict] = defaultdict(lambda: defaultdict(int))
    for (key, _), a in awards.items():
        t0 = date.fromisoformat(a["published_at"][:10])
        btype = key.split("|")[0]
        for s in by_buyer.get(key, []):
            t = date.fromisoformat(s["published_at"][:10])
            codes = [c for c in s["cpv_codes"] if c[:2] in ("30", "32", "33", "34", "38", "39", "42", "48")]
            for c in codes:
                pc = product_class(c)
                if pc != "other":
                    class_votes[(btype, c[:4])][pc] += 1
            for cls in {c[:4] for c in codes}:
                k = (btype, cls)
                if t0 < t <= t0 + WINDOW:
                    after[k].add(a["notice_ref"])
                    notices_after[k] += 1
                    buyers[k].add(key)
                    if len(examples[k]) < 3 and all(e["supply_ref"] != s["notice_ref"] for e in examples[k]):
                        examples[k].append({"construction_ref": a["notice_ref"], "construction_title": a["title"][:120],
                                            "construction_date": a["published_at"][:10], "supply_ref": s["notice_ref"],
                                            "supply_title": (s["title"] or "")[:120], "supply_date": s["published_at"][:10],
                                            "lag_days": (t - t0).days})
                elif t0 - WINDOW <= t < t0:
                    before[k].add(a["notice_ref"])
    n_projects = defaultdict(int)
    for key, _ in awards:
        n_projects[key.split("|")[0]] += 1
    classes = sorted({k[1] for k in after})
    suggestions = suggest_room_types(classes, examples)
    rows = []
    for k, projs in after.items():
        if len(projs) < min_evidence:
            continue
        btype, cls = k
        votes = class_votes.get(k) or {}
        pc = max(votes, key=votes.get) if votes else product_class(cls + "0000")
        rooms = list(dict.fromkeys(CLASS_ROOMS.get(pc, []) + [r for r in suggestions.get(cls, []) if r != "other"])) or ["other"]
        rows.append({
            "building_type": btype, "cpv_class": cls, "product_class": pc, "room_types": rooms,
            "room_types_llm": suggestions.get(cls, ["other"]), "evidence_count": len(projs),
            "projects_total": n_projects[btype], "share": round(len(projs) / n_projects[btype], 3),
            "before_count": len(before.get(k, ())), "supply_notices": notices_after[k], "buyers": len(buyers[k]),
            "examples": examples[k]})
    rows.sort(key=lambda r: (r["building_type"], -r["evidence_count"]))
    out = {"method": __doc__.strip(), "window_months": 36, "awards": len(awards),
           "supply_notices": sum(len(v) for v in by_buyer.values()), "projects_by_building_type": dict(n_projects),
           "rows": rows}
    MAP_PATH.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    return out


class ClassRooms(BaseModel):
    cpv_class: str
    room_types: list[str]


class RoomSuggestions(BaseModel):
    classes: list[ClassRooms]


def suggest_room_types(classes: list[str], examples: dict) -> dict[str, list[str]]:
    """Cheap tier: which room types take a CPV class. Labels only, no counts."""
    text, version = load_prompt("cascade_roomtype.v1")
    lines = []
    for cls in classes:
        titles = sorted({e["supply_title"] for (b, c), ex in examples.items() if c == cls for e in ex})[:3]
        lines.append(f"{cls}: {' | '.join(titles)}")
    out: dict[str, list[str]] = {}
    for i in range(0, len(lines), 80):
        prompt = text.replace("{{room_types}}", ", ".join(ROOM_TYPES)).replace("{{classes}}", "\n".join(lines[i:i + 80]))
        res = complete(tier="cheap", prompt=prompt, prompt_version=version, workstream="ws5", step="roomtype_suggest",
                       schema=RoomSuggestions, max_tokens=4000)
        for c in res.classes if res else []:
            out[c.cpv_class] = [r for r in c.room_types if r in ROOM_TYPES] or ["other"]
    return out


def load() -> dict:
    return json.loads(MAP_PATH.read_text()) if MAP_PATH.exists() else {"rows": []}


def items_for(room_type: str, building_type: str, top: int = 4, min_evidence: int = 3) -> list[dict]:
    """Map rows for a room type, strongest evidence first, one row per product class (not 'other')."""
    rows = [r for r in load()["rows"] if r["building_type"] == building_type and room_type in r["room_types"]
            and r["evidence_count"] >= min_evidence and r["product_class"] != "other"]
    best: dict[str, dict] = {}
    for r in sorted(rows, key=lambda r: -r["evidence_count"]):
        best.setdefault(r["product_class"], r)
    return list(best.values())[:top]


if __name__ == "__main__":
    res = learn()
    print(res["awards"], res["supply_notices"], len(res["rows"]))
