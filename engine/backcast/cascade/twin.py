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
]
LABELS = {"biosafety_cabinet": "Biosafety cabinet", "glove_box": "Glove box", "incubator": "Incubator",
          "ult_freezer": "Lab cold equipment", "autoclave": "Steriliser", "lab_furniture": "Vibration isolation table",
          "light_microscope": "Light microscope", "rf_chamber": "Anechoic RF chamber", "centrifuge": "Centrifuge",
          "fume_hood": "Fume hood", "chromatography": "Chromatograph", "spectrometer": "Spectrometer",
          "electron_microscope": "Electron microscope", "xray_diffractometer": "X-ray diffractometer",
          "lab_bench": "Lab bench", "it_equipment": "IT equipment", "office_furniture": "Office furniture",
          "av_system": "AV system", "lab_analyzer": "Lab analyser"}
NOODI_RE = r"noodi|sähkötalo|new laboratory facility"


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


def build(use_llm: bool = True) -> dict:
    floors, rooms, plan_report = B.build_plan(use_llm=use_llm)
    sigs = SG.project_page_signals()
    sig_by_kind = sorted(sigs, key=lambda s: s.public_date)
    earliest = sig_by_kind[0] if sig_by_kind else None
    anchor = next((s for s in sig_by_kind if s.source == "tuni_news"), earliest)  # construction start press release
    window = (anchor.public_date + timedelta(days=365), anchor.public_date + timedelta(days=1095)) if anchor else (None, None)
    signal_ids = [s.signal_id for s in sig_by_kind]

    items: list[TwinItem] = []
    room_items: list[RoomItem] = []
    by_room_class: dict[tuple[str, str], TwinItem] = {}

    def add(room: Room, cls: str, label: str, evidence: int, predicted: bool, cpv: str | None) -> TwinItem:
        trig = earliest if room.label.startswith("Noodi") else anchor
        it = TwinItem(item_id=f"{room.room_id}-{cls}-{len(items)}", room_id=room.room_id, item_class=cls, label=label,
                      signal_ids=signal_ids if predicted else [], window_start=window[0] if predicted else None,
                      window_end=window[1] if predicted else None,
                      timeline=TwinItemTimeline(predicted_at=trig.public_date if predicted and trig else None,
                                                signal_public=trig.public_date if trig else None))
        items.append(it)
        by_room_class.setdefault((room.room_id, cls), it)
        room_items.append(RoomItem(item_id=it.item_id, building_id=S.BUILDING_ID, room_id=room.room_id, item_class=cls,
                                   label=label, cpv_prefix=cpv, signal_ids=it.signal_ids, window_start=it.window_start,
                                   window_end=it.window_end, predicted_at=it.timeline.predicted_at,
                                   signal_public=it.timeline.signal_public, evidence_count=evidence))
        return it

    # predicted items: room-to-purchase map (counts from data) plus the department rule (K6)
    for room in rooms:
        map_rows = {r["product_class"]: r for r in room_map.items_for(room.room_type, "university")}
        dept = [c for kw, cs in DEPT_RULE if room.department and kw in room.department for c in cs if c != "other"]
        for cls in dict.fromkeys(list(map_rows) + dept):
            r = map_rows.get(cls)
            add(room, cls, LABELS.get(cls, cls), r["evidence_count"] if r else 0, True, r["cpv_class"] if r else None)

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
                it = add(room, cls, t["title"] if cls == "other" else LABELS.get(cls, cls), 0, False, None)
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
    for s in sig_by_kind:
        events.append(TwinEvent(date=s.public_date, kind="construction" if s.kind == "construction_project" else "signal",
                                title=s.title, url=s.url, room_ids=[r.room_id for r in rooms]))
    events.sort(key=lambda e: e.date)
    # sync room_items with the timelines filled above
    tl_by_id = {i.item_id: i for i in items}
    for ri in room_items:
        it = tl_by_id[ri.item_id]
        ri.label = it.label
        ri.tender_published, ri.tender_ref, ri.tender_url = it.timeline.tender_published, it.timeline.tender_ref, it.timeline.tender_url
        ri.awarded_at, ri.winner = it.timeline.awarded_at, it.timeline.winner

    twin = TwinBuilding(
        building_id=S.BUILDING_ID, name="Sähkötalo and Noodi, Hervanta campus", buyer_name="Tampere University",
        country="FI", city="Tampere", plan_source_url=S.PLAN_URL, plan_license=S.PLAN_LICENSE, floors=floors,
        rooms=[TwinRoom(room_id=r.room_id, floor=r.floor, label=r.label, room_type=r.room_type, department=r.department,
                        area_m2=r.area_m2, polygon=json.loads(r.polygon_json)) for r in rooms])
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
    return {"floors": len(floors), "rooms": len(rooms), "items": len(items), "events": len(events),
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
