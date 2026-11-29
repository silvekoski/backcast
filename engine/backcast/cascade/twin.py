"""Twin export for the chosen building: tables buildings, rooms, room_items, signals (part construction),
and ui/public/data/buildings/<id>/{building,items,events}.json plus the plan, ink and walls PNGs.

Run: uv run python -m backcast.cascade.twin [--no-llm]
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, timedelta

from backcast.cascade import building as B
from backcast.cascade import room_map
from backcast.cascade import signals as SG
from backcast.cascade import sources as S
from backcast.db.store import connect, write_table
from backcast.desk.profiles import load_profiles, product_match
from backcast.factory import runtime as PB
from backcast.models import Building, Room, RoomItem, Signal, TwinBuilding, TwinEvent, TwinItem, TwinItemTimeline, TwinRoom

# K6 department rule: programme words (as written by the owner) -> product classes that fit that department.
DEPT_RULE = [
    ("MET-lab", ["biosafety_cabinet", "incubator", "centrifuge", "ult_freezer"]),
    ("Bio", ["biosafety_cabinet", "incubator", "ult_freezer"]),
    ("Chemistry", ["fume_hood", "glove_box", "chromatography", "spectrometer"]),
    ("Aerosol", ["spectrometer"]),
    ("Photonics", ["light_microscope", "spectrometer"]),
    ("Material", ["electron_microscope", "xray_diffractometer"]),
    ("Student", ["lab_bench"]),
    ("Mikroskopiakeskus", ["electron_microscope", "light_microscope"]),
    ("ITC", ["it_equipment"]),
    ("Fablabs", ["other"]),
]
# Real tenders: title pattern -> item classes, and the programme words of the room they go to (K6, first match wins).
TENDER_RULES = [
    (r"biosafety", ["biosafety_cabinet", "glove_box"], ["MET-lab", "Bio"]),
    (r"incubator", ["incubator"], ["MET-lab", "Bio"]),
    (r"kylmälaitteiden", ["ult_freezer"], ["Bio", "MET-lab"]),
    (r"sterilizing", ["autoclave"], ["MET-lab", "Bio"]),
    (r"grinding|metallographic", ["other"], ["Material"]),
    (r"heating cabinets|furnace", ["other"], ["Chemistry", "Material"]),
    (r"freeze dryer|vacuum oven", ["other"], ["Bio", "Chemistry"]),
    (r"vibration isolation", ["lab_furniture"], ["Photonics", "Material"]),
    (r"microscop", ["light_microscope"], ["MET-lab", "Photonics"]),
    (r"anechoic", ["rf_chamber"], ["RF"]),
    (r"laboratoriokalust", ["lab_furniture"], ["MET-lab", "Chemistry"]),
    (r"pesukone", ["other"], ["MET-lab", "Bio"]),
]
LABELS = {"biosafety_cabinet": "Biosafety cabinet", "glove_box": "Glove box", "incubator": "Incubator",
          "ult_freezer": "Lab cold equipment", "autoclave": "Steriliser", "lab_furniture": "Lab furniture",
          "light_microscope": "Light microscope", "rf_chamber": "Anechoic RF chamber", "centrifuge": "Centrifuge",
          "fume_hood": "Fume hood", "chromatography": "Chromatograph", "spectrometer": "Spectrometer",
          "electron_microscope": "Electron microscope", "xray_diffractometer": "X-ray diffractometer",
          "lab_bench": "Lab bench", "it_equipment": "IT equipment", "office_furniture": "Office furniture",
          "av_system": "AV system", "lab_analyzer": "Lab analyser", "micro_ct": "X-ray micro-CT"}
NOODI_RE = r"noodi|sähkötalo|new laboratory facility"
# The playbook whose rule predicts an item: construction to fit-out (room map, department rule, tenders), or the
# playbook of the item-specific signal. tests/test_ws5_twin_data.py checks that each rule fires on a cited signal.
FITOUT_PB = "pb-k3-construction-fitout"
SIGNAL_PB = {"infrastructure_grant": "pb-k7-grant-names-instrument", "eu_project": "pb-k7-grant-names-instrument",
             "fitout_left_to_user": "pb-k3-fitout-left-to-user"}
# Wing type from the first programme word of its department (plan captions, Kuva 20), when the type is "other" or "office".
DEPT_TYPE = [("Mikroskopiakeskus", "electron_microscopy_room"), ("Fablabs", "workshop")]
# hilma:FI:51891_20260618 TarjouspyyntoRaportti616544.pdf: "Available space for the chamber including all structures:
# External dimensions: 7.8 m x 6.15 m x 5.5 m." Other storeys keep the TwinRoom default (no section drawing).
RF_ROOM_HEIGHT_M = 5.5
NOT_ITEMS = {"other", "construction_works", "consumables"}


def _short_title(t: str) -> str:
    return re.split(r" – ", t)[-1].strip()


def real_tenders() -> list[dict]:
    """Tampere University supply tenders whose title or documents name Noodi, Sähkötalo or the new lab facility."""
    con = connect()
    pats = " OR ".join(f"lower(n.buyer_name) LIKE '%{p}%'" for p in S.BUYER_PATTERNS)
    rows = con.execute(f"""
        SELECT n.notice_ref, n.tender_id, n.notice_type, n.published_at, n.title, n.award_companies, n.url, n.value_eur
        FROM notices n WHERE ({pats}) AND n.published_at >= DATE '2025-01-01'
        ORDER BY n.published_at""").fetchall()
    docs = dict(con.execute(f"""
        SELECT d.tender_id::VARCHAR, string_agg(regexp_extract(d.text, '(?i)[^\\n]*({NOODI_RE})[^\\n]*', 0), ' | ')
        FROM hf_documents d WHERE regexp_matches(lower(d.text), '{NOODI_RE}')
          AND d.tender_id IN (SELECT tender_id FROM hf_notices WHERE lower(buyer_name) LIKE '%tampere%')
        GROUP BY 1""").fetchall())
    groups: dict[str, dict] = {}
    for ref, tid, ntype, pub, title, winners, url, value in rows:
        key = re.sub(r"\W+", " ", _short_title(title).lower()).strip()
        key = re.sub(r"^an ", "", key)
        g = groups.setdefault(key, {"title": _short_title(title), "notices": [], "tender_ids": set()})
        g["notices"].append(dict(ref=ref, type=ntype, date=pub, winners=winners, url=url, value=value))
        g["tender_ids"].add(tid)
    out = []
    for key, g in groups.items():
        quote = next((docs[t] for t in g["tender_ids"] if t in docs), None)
        if not (re.search(NOODI_RE, g["title"].lower()) or quote):
            continue
        calls = [n for n in g["notices"] if n["type"] in ("competition", "prior_info")]
        awards = [n for n in g["notices"] if n["type"] == "award" and n["winners"]]
        if not calls:
            continue
        ted_call = next((n for n in calls if n["ref"].startswith("ted:")), None)
        call = ted_call or min(calls, key=lambda n: n["date"])  # TED notice when there is one, ref and date from it
        award = min(awards, key=lambda n: n["date"]) if awards else None
        out.append({"title": g["title"], "call_ref": call["ref"], "call_url": call["url"],
                    "call_date": call["date"], "first_public": min(n["date"] for n in calls), "award_ref": award["ref"] if award else None,
                    "award_url": award["url"] if award else None, "award_date": award["date"] if award else None,
                    "winner": ", ".join(award["winners"]) if award else None,
                    "quote": (quote or g["title"])[:400], "refs": [n["ref"] for n in g["notices"]]})
    return out


def _room_for(prefs: list[str], rooms: list[Room]) -> Room | None:
    for kw in prefs:
        if kw == "RF":
            return next((r for r in rooms if r.room_type == "rf_lab"), None)
        hit = next((r for r in sorted(rooms, key=lambda r: r.floor) if r.department and kw in r.department), None)
        if hit:
            return hit
    return None


def _fix_type(room: Room) -> Room:
    """'other' is no room type, and a wing typed 'office' that holds labs takes the type of its first programme."""
    if room.room_type in ("other", "office") and room.department:
        hits = [(room.department.find(k), t) for k, t in DEPT_TYPE if k in room.department]
        room.room_type = min(hits)[1] if hits else room.room_type
    return room


def class_lags() -> dict[str, list[int]]:
    """Days from a construction award to a supply tender, per product class (room-to-purchase map examples)."""
    out: dict[str, list[int]] = {}
    for r in room_map.load()["rows"]:
        out.setdefault(r["product_class"], []).extend(e["lag_days"] for e in r["examples"])
    return out


def _supplier(it: TwinItem, cpv: str | None, dept: str | None, profiles: list) -> tuple[str | None, str | None]:
    """Best supplier line by desk product_match, kept only when the line has the item's product class."""
    from backcast.desk.run import MIN_MATCH
    best = (0.0, None, None)
    for p in profiles:
        line_id, score, _ = product_match(p, it.label, [cpv] if cpv else [], [it.item_class], dept)
        line = next((ln for ln in p.product_lines if ln.line_id == line_id), None)
        if line and line.product_class == it.item_class and score >= MIN_MATCH and score > best[0]:
            best = (score, p.supplier_id, line_id)
    return best[1], best[2]


def item_signals(rooms: list[Room], tenders: list[dict], after: date, buyer_id: str | None) -> tuple[dict, list]:
    """Item-specific signals: accepted non-construction chain links per tender ref, and grants that name an
    instrument class and the room's programme word (K6). Only signals after the first construction signal count."""
    from backcast.db.store import read_rows
    from backcast.export import chain_exports
    refs = [t["call_ref"] for t in tenders]
    by_ref: dict[str, list[Signal]] = {}
    for c in chain_exports("WHERE tender_ref IN (SELECT unnest(?))", [refs]) if refs else []:
        ok = {lk.signal_id for lk in c.links if lk.accepted}
        by_ref[c.chain.tender_ref] = [s for s in c.signals if s.signal_id in ok
                                      and s.family != "permits_construction" and s.public_date > after]
    grants = []
    if buyer_id:
        for g in read_rows("signals", "WHERE buyer_id = ? AND kind IN ('infrastructure_grant', 'eu_project') "
                           "AND public_date > ?", [buyer_id, after]):
            d = json.loads(g.details_json or "{}")
            cls = [c for c in g.product_classes if c not in NOT_ITEMS]
            title = d.get("title_en") or g.title
            for room in rooms:
                kw = next((k for k, _ in DEPT_RULE if room.department and k in room.department
                           and re.search(rf"\b{re.escape(k)}\b", title)), None)
                if cls and d.get("instruments_named") and kw:
                    grants.append((room, cls[0], d["instruments_named"][0], g))
    return by_ref, grants


def build(use_llm: bool = True) -> dict:
    floors, rooms, plan_report = B.build_plan(use_llm=use_llm)
    rooms = [_fix_type(r) for r in rooms]
    sigs = SG.project_page_signals()
    sig_by_kind = sorted(sigs, key=lambda s: s.public_date)
    earliest = sig_by_kind[0] if sig_by_kind else None
    anchor = next((s for s in sig_by_kind if s.source == "tuni_news"), earliest)  # construction start press release
    lags = class_lags()
    fit_window = PB.load(PB.find(FITOUT_PB)).window
    profiles = load_profiles()

    def window(cls: str) -> tuple[date | None, date | None]:
        """Map lags count from the construction award, so the window counts from the construction start signal."""
        if not anchor:
            return None, None
        ls = lags.get(cls, [])
        lo, hi = (min(ls), max(ls)) if len(ls) >= 5 else (fit_window.min_days, fit_window.max_days)  # 5+ examples
        return anchor.public_date + timedelta(days=lo), anchor.public_date + timedelta(days=hi)

    items: list[TwinItem] = []
    room_items: list[RoomItem] = []
    by_room_class: dict[tuple[str, str], TwinItem] = {}
    cpv_of: dict[str, str | None] = {}

    def add(room: Room, cls: str, label: str, evidence: int, cpv: str | None) -> TwinItem:
        # Backcast can first predict an item at the room's first construction signal: the zoning plan for the new
        # part (Noodi), the construction start release for the renovated wings.
        trig = earliest if room.label.startswith("Noodi") else anchor
        ws, we = window(cls)
        it = TwinItem(item_id=f"{room.room_id}-{cls}-{len(items)}", room_id=room.room_id, item_class=cls, label=label,
                      playbook_id=FITOUT_PB, window_start=ws, window_end=we,
                      signal_ids=[s.signal_id for s in sig_by_kind if trig and s.public_date >= trig.public_date],
                      timeline=TwinItemTimeline(predicted_at=trig.public_date if trig else None))
        items.append(it)
        by_room_class.setdefault((room.room_id, cls), it)
        cpv_of[it.item_id] = cpv
        room_items.append(RoomItem(item_id=it.item_id, building_id=S.BUILDING_ID, room_id=room.room_id, item_class=cls,
                                   label=label, cpv_prefix=cpv, evidence_count=evidence))
        return it

    def cite(it: TwinItem, s: Signal) -> None:
        """An item-specific signal: the item turns from predicted to signal public on its date."""
        it.signal_ids = list(dict.fromkeys(it.signal_ids + [s.signal_id]))
        if it.timeline.signal_public is None or s.public_date < it.timeline.signal_public:
            it.timeline.signal_public = s.public_date
            it.playbook_id = SIGNAL_PB.get(s.kind, it.playbook_id)

    # predicted items: room-to-purchase map (counts from data) plus the department rule (K6)
    for room in rooms:
        map_rows = {r["product_class"]: r for r in room_map.items_for(room.room_type, "university")}
        dept = [c for kw, cs in DEPT_RULE if room.department and kw in room.department for c in cs if c != "other"]
        for cls in dict.fromkeys(list(map_rows) + dept):
            r = map_rows.get(cls)
            add(room, cls, LABELS.get(cls, cls), r["evidence_count"] if r else 0, r["cpv_class"] if r else None)

    # real tenders matched to rooms
    events: list[TwinEvent] = []
    tenders = real_tenders()
    matched = []
    for t in tenders:
        rule = next((r for r in TENDER_RULES if re.search(r[0], t["title"].lower())), None)
        if not rule:
            continue
        room = _room_for(rule[2], rooms)
        if not room:
            continue
        ids = []
        for cls in rule[1]:
            it = by_room_class.get((room.room_id, cls)) if cls != "other" else None
            if it is None or it.timeline.tender_ref:
                it = add(room, cls, t["title"] if cls == "other" or len(rule[1]) == 1 else LABELS.get(cls, cls), 0, None)
            it.label = it.label if cls != "other" else t["title"]
            tl = it.timeline
            tl.tender_published, tl.tender_ref, tl.tender_url = t["call_date"], t["call_ref"], t["call_url"]
            tl.awarded_at, tl.winner = t["award_date"], t["winner"]
            ids.append(it.item_id)
        matched.append({**t, "room_id": room.room_id, "item_ids": ids, "rule": rule[0]})
        events.append(TwinEvent(date=t["call_date"], kind="tender", title=t["title"], url=t["call_url"] or "",
                                room_ids=[room.room_id], item_ids=ids))
        if t["award_date"]:
            events.append(TwinEvent(date=t["award_date"], kind="award", title=f"{t['title']}: {t['winner']}",
                                    url=t["award_url"] or t["call_url"] or "", room_ids=[room.room_id], item_ids=ids))
    # item-specific signals: the predicted ghost turns into "signal public" on their date
    from backcast.linker.buyers import lookup_buyer_id
    by_ref, grants = item_signals(rooms, tenders, earliest.public_date if earliest else date.min,
                                  lookup_buyer_id("Tampere University Foundation sr", "FI"))
    item_sigs: list[Signal] = []
    for it in items:
        for s in by_ref.get(it.timeline.tender_ref or "", []):
            if s.public_date > (it.timeline.predicted_at or date.min):
                cite(it, s)
                item_sigs.append(s)
    for room, cls, name, g in grants:
        it = by_room_class.get((room.room_id, cls)) or add(room, cls, name[:1].upper() + name[1:], 0, None)
        if g.public_date > (it.timeline.predicted_at or date.min):
            cite(it, g)
            item_sigs.append(g)
    project_ids = {s.signal_id for s in sig_by_kind}
    for s in sig_by_kind + list({s.signal_id: s for s in item_sigs}.values()):
        cited = [i for i in items if s.signal_id in i.signal_ids]
        events.append(TwinEvent(date=s.public_date, kind="construction" if s.kind == "construction_project" else "signal",
                                title=s.title, url=s.url, room_ids=sorted({i.room_id for i in cited}),
                                item_ids=[] if s.signal_id in project_ids else [i.item_id for i in cited]))
    events.sort(key=lambda e: e.date)
    room_by_id = {r.room_id: r for r in rooms}
    for it in items:
        it.supplier_id, it.product_line_id = _supplier(it, cpv_of[it.item_id], room_by_id[it.room_id].department, profiles)
    # sync room_items with the items filled above
    tl_by_id = {i.item_id: i for i in items}
    for ri in room_items:
        it = tl_by_id[ri.item_id]
        ri.label, ri.playbook_id, ri.signal_ids = it.label, it.playbook_id, it.signal_ids
        ri.window_start, ri.window_end = it.window_start, it.window_end
        for k, v in it.timeline.model_dump().items():
            setattr(ri, k, v)

    twin = TwinBuilding(
        building_id=S.BUILDING_ID, name="Sähkötalo and Noodi, Hervanta campus", buyer_name="Tampere University",
        country="FI", city="Tampere", plan_source_url=S.PLAN_URL, plan_license=S.PLAN_LICENSE, floors=floors,
        rooms=[TwinRoom(room_id=r.room_id, floor=r.floor, label=r.label, room_type=r.room_type, department=r.department,
                        area_m2=r.area_m2, polygon=json.loads(r.polygon_json),
                        **({"height_m": RF_ROOM_HEIGHT_M} if r.room_type == "rf_lab" else {})) for r in rooms])
    d = B.out_dir()
    (d / "building.json").write_text(twin.model_dump_json(indent=1))
    (d / "items.json").write_text(json.dumps([i.model_dump(mode="json") for i in items], indent=1, ensure_ascii=False))
    (d / "events.json").write_text(json.dumps([e.model_dump(mode="json") for e in events], indent=1, ensure_ascii=False))

    project_events = [{"date": str(s.public_date), "kind": s.kind, "url": s.url, "quote": s.quote} for s in sig_by_kind]
    write_table("buildings", [Building(building_id=S.BUILDING_ID, name=twin.name, buyer_id=None, buyer_name=twin.buyer_name,
                                       country="FI", city="Tampere", plan_source_url=S.PLAN_URL, plan_license=S.PLAN_LICENSE,
                                       project_events_json=json.dumps(project_events, ensure_ascii=False))])
    write_table("rooms", rooms)
    write_table("room_items", room_items)
    from backcast.export import building_evidence  # signals.json and chains.json follow the items just written
    evidence = building_evidence(S.BUILDING_ID, d.parent.parent)
    return {"evidence": evidence, "floors": len(floors), "rooms": len(rooms), "items": len(items), "events": len(events),
            "tenders_matched": [(m["title"], m["room_id"]) for m in matched], "plan": plan_report,
            "unmatched_tenders": [t["title"] for t in tenders if t["title"] not in {m["title"] for m in matched}]}


def write_signals(use_llm: bool = True) -> dict:
    """Signals table part "construction": notices, TED history, project pages, fit-out statements."""
    ds = SG.project_signals_from_notices()
    refs = {json.loads(s.details_json).get("notice_ref") for s in ds}
    ted = [s for s in SG.project_signals_from_ted() if json.loads(s.details_json)["notice_ref"] not in refs]
    sigs: list[Signal] = ds + ted + SG.project_page_signals()
    fit_stats = {}
    if use_llm:
        fit, fit_stats = SG.fitout_signals(SG.fitout_candidates())
        sigs += fit
    from backcast.linker.buyers import lookup_buyer_id
    for s in sigs:  # TED API and web signals carry a name only, resolve it to the buyer entity
        if s.buyer_id is None:
            name = "Tampere University Foundation sr" if s.source in ("tuni_news", "tampere_zoning") else s.buyer_name
            s.buyer_id = lookup_buyer_id(name, s.country)
    uniq = {s.signal_id: s for s in sigs if s.url}
    n = write_table("signals", list(uniq.values()), part="construction")
    kinds: dict[str, int] = {}
    for s in uniq.values():
        kinds[s.kind] = kinds.get(s.kind, 0) + 1
    return {"signals": n, "by_kind": kinds, "fitout": fit_stats}


def main(argv: list[str]) -> None:
    use_llm = "--no-llm" not in argv
    steps = [a for a in argv if not a.startswith("--")] or ["map", "signals", "twin"]
    if "map" in steps:
        res = room_map.learn()
        print("map:", res["awards"], "awards,", len(res["rows"]), "rows")
    if "signals" in steps:
        print("signals:", write_signals(use_llm))
    if "twin" in steps:
        print("twin:", json.dumps(build(use_llm), ensure_ascii=False, default=str, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
