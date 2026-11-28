"""Plan step for the chosen building: page images, ink and walls layers, rooms (vision on scans)."""
from __future__ import annotations

import io
from pathlib import Path

import numpy as np
from PIL import Image

from backcast.cascade import plan as P
from backcast.cascade import sources as S
from backcast.config import path
from backcast.models import Room, TwinFloor

TMP = path("data") / "cascade"


def out_dir() -> Path:
    return path("ui_data") / "buildings" / S.BUILDING_ID


def key_diagram() -> Path:
    """Kuva 19 from the zoning report: wing letters and the wings that Noodi replaces."""
    target = TMP / "key_kuva19.png"
    if not target.exists():
        doc = P.load_pdf(S.ZONING_URL)
        page = doc[S.KEY_PAGE - 1]
        xref = max(page.get_images(full=True), key=lambda im: im[2] * im[3])[0]
        P.save_png(Image.open(io.BytesIO(doc.extract_image(xref)["image"])).convert("RGB"), target)
    return target


def _room_type(label: str, vision_type: str) -> tuple[str, str | None]:
    fact = S.WING_FACTS.get(label.split()[0] if label else label)
    if fact and fact[0]:
        return fact[0], fact[1]
    return vision_type, fact[1] if fact else None


def programme_type(text: str) -> str:
    return next((t for k, t in S.PROGRAMME_ROOM_TYPE if k in text), "other")


def build_plan(use_llm: bool = True) -> tuple[list[TwinFloor], list[Room], dict]:
    """Returns floors, rooms and a report. Writes plan, ink and walls PNGs per floor."""
    doc = P.load_pdf(S.PLAN_URL)
    key = key_diagram()
    floors: list[TwinFloor] = []
    rooms: list[Room] = []
    report: dict = {"floors": {}}
    for floor, (page_no, caption) in S.FLOOR_PAGES.items():
        page = doc[page_no - 1]
        vector = P.is_vector_plan(page)
        img = P.page_image(page)
        plan_png = TMP / f"plan_f{floor}.png"
        P.save_png(img, plan_png)
        found = P.vision_rooms(plan_png, key, floor=floor, context=S.VISION_CONTEXT) if use_llm and not vector else []
        walls0 = np.asarray(P.walls_layer(img, []).getchannel("A"), dtype=np.float32)
        kept, problems = [], []
        for vr in found:
            poly = [[round(min(max(x, 0.0), 1.0), 4), round(min(max(y, 0.0), 1.0), 4)] for x, y in vr.polygon]
            if not P.closed_ok(poly):
                problems.append(f"{vr.label}: polygon does not close")
                continue
            lab = vr.label.strip()
            kept.append((lab.upper() if len(lab) <= 3 else lab, P.snap_rect(poly, walls0), vr))
        # Noodi zone: the box around the demolished wings, as outlined in the key diagram
        old = [p for lab, p, _ in kept if lab in S.NOODI_REPLACES]
        noodi = None
        if len(old) >= 4:
            xs = [x for p in old for x, _ in p]
            ys = [y for p in old for _, y in p]
            noodi = [[min(xs), min(ys)], [max(xs), min(ys)], [max(xs), max(ys)], [min(xs), max(ys)]]
        floor_rooms: list[tuple[str, list[list[float]], str, str | None, float | None]] = []
        for lab, poly, vr in kept:
            if lab in S.NOODI_REPLACES or lab == "O":
                continue
            rtype, dept = _room_type(lab, vr.room_type)
            if lab == S.RF_ROOM["wing"] and floor == S.RF_ROOM["floor"]:
                floor_rooms.append((S.RF_ROOM["label"], poly, S.RF_ROOM["room_type"], S.RF_ROOM["department"], None))
                continue
            name = f"{lab.replace(' ', '+')}-siipi" if len(lab) <= 3 else lab
            floor_rooms.append((name, poly, rtype, dept or vr.department, vr.area_m2))
        if noodi:
            prog = S.NOODI_PROGRAMME.get(floor)
            if prog:
                floor_rooms.append((f"Noodi (uudisosa), {floor}. kerros", noodi, programme_type(prog), prog, None))
        if noodi:  # a wing box that reaches into the Noodi box stops at its edge
            ny0, ny1 = noodi[0][1], noodi[2][1]
            for i, (label, poly, *rest) in enumerate(floor_rooms):
                if label.startswith("Noodi") or len(poly) != 4:
                    continue
                y0, y1 = min(p[1] for p in poly), max(p[1] for p in poly)
                y0, y1 = (ny1 if y0 < ny1 < y1 and y1 > ny1 else y0), (ny0 if y0 < ny0 < y1 and y0 < ny0 else y1)
                x0, x1 = min(p[0] for p in poly), max(p[0] for p in poly)
                floor_rooms[i] = (label, [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], *rest)
        # overlap check between kept rooms
        for i in range(len(floor_rooms)):
            for j in range(i + 1, len(floor_rooms)):
                share = P.overlap_share(floor_rooms[i][1], floor_rooms[j][1])
                if share > 0.15:
                    problems.append(f"overlap {floor_rooms[i][0]} / {floor_rooms[j][0]}: {share:.2f}")
        for k, (label, poly, rtype, dept, area_m2) in enumerate(floor_rooms):
            rid = f"{S.BUILDING_ID}-f{floor}-{label.split()[0].split('-')[0].lower().strip('(),')}"
            rooms.append(Room(room_id=rid, building_id=S.BUILDING_ID, floor=floor, label=label, room_type=rtype,
                              department=dept, area_m2=area_m2, polygon_json=P.json.dumps(poly),
                              source="vector" if vector else "vision"))
        # layers
        d = out_dir()
        outlines = [p for _, p, *_ in floor_rooms]
        P.save_png(img.convert("RGB"), d / f"plan_f{floor}.png")
        P.save_png(P.ink_layer(img), d / f"ink_f{floor}.png")
        P.save_png(P.walls_layer(img, outlines, drop=[noodi] if noodi else []), d / f"walls_f{floor}.png")
        floors.append(TwinFloor(floor=floor, name=f"{floor}. kerros", elevation_m=(floor - 1) * S.FLOOR_STEP_M,
                                plan_image=f"plan_f{floor}.png", ink_image=f"ink_f{floor}.png",
                                walls_image=f"walls_f{floor}.png", width_px=img.width, height_px=img.height))
        report["floors"][floor] = {"page": page_no, "caption": caption, "vector": vector,
                                   "vision_rooms": [(lab, vr.room_type) for lab, _, vr in kept],
                                   "rooms": [r[0] for r in floor_rooms], "problems": problems}
    return floors, rooms, report
