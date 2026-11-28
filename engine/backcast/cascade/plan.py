"""Floor plan reading for the building cascade (spec 7.7 steps 2 to 5).

Native first: a page with vector paths and text gives walls, outlines and labels with pymupdf.
A scanned page goes to the vision tier for room polygons. Layers follow the Stoa desk method:
plan (the page), ink (black with alpha from darkness against the paper), walls (thick strokes,
plus a band along the known room outlines).
"""
from __future__ import annotations

import io
import json
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image, ImageDraw, ImageFilter
from pydantic import BaseModel

from backcast.connectors.http import fetch
from backcast.llm.client import complete, load_prompt

MAX_SIDE = 2048
INK_RGB = (22, 22, 24)


# --------------------------------------------------------------------------- source

def load_pdf(url: str) -> pymupdf.Document:
    raw = fetch("cascade_plans", url, suffix=".pdf")
    if not raw:
        raise RuntimeError(f"plan PDF not fetched: {url}")
    return pymupdf.open(stream=raw, filetype="pdf")


def is_vector_plan(page: pymupdf.Page) -> bool:
    """A vector plan has many line paths and text labels inside the drawing area."""
    return len(page.get_drawings()) > 500 and len(page.get_text("words")) > 30


def page_image(page: pymupdf.Page) -> Image.Image:
    """The drawing of a page as greyscale. A scanned page is rendered inside the frame of its largest
    image at the scan's own resolution (the page clip hides scanner margins), then trimmed to the ink.
    The long side is at most MAX_SIDE."""
    imgs = page.get_images(full=True)
    clip, zoom = page.rect, MAX_SIDE / max(page.rect.width, page.rect.height)
    if imgs:
        big = max(imgs, key=lambda im: im[2] * im[3])
        rects = page.get_image_rects(big[0])
        if rects:
            clip = rects[0] & page.rect
            for b in page.get_text("blocks"):  # keep the figure caption out of the drawing
                if b[4].strip().startswith(("Kuva", "Figure", "Bild")) and clip.y0 < b[1] < clip.y1:
                    clip.y1 = b[1] - 2
            zoom = min(big[2] / rects[0].width, MAX_SIDE / max(clip.width, clip.height))
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=clip, colorspace=pymupdf.csGRAY)
    img = Image.frombytes("L", (pix.width, pix.height), pix.samples)
    dark = np.asarray(img) < 200
    rows, cols = np.where(dark.any(axis=1))[0], np.where(dark.any(axis=0))[0]
    if rows.size and cols.size:
        pad = 8
        img = img.crop((max(0, cols[0] - pad), max(0, rows[0] - pad), min(img.width, cols[-1] + pad), min(img.height, rows[-1] + pad)))
    return img


# --------------------------------------------------------------------------- layers

def darkness(img: Image.Image) -> np.ndarray:
    """0..1 darkness of each pixel against the paper of the sheet (dark scans are inverted)."""
    grey = np.asarray(img.convert("L"), dtype=np.float32)
    if float(np.median(grey)) < 110:
        grey = 255.0 - grey
    paper = float(np.percentile(grey, 90))
    black = float(np.percentile(grey, 0.5))
    span = max(paper - black - 8.0, 40.0)
    return np.clip((paper - 8.0 - grey) / span, 0.0, 1.0) ** 0.85


def _rgba(alpha: np.ndarray) -> Image.Image:
    sheet = Image.new("RGBA", (alpha.shape[1], alpha.shape[0]), (*INK_RGB, 0))
    sheet.putalpha(Image.fromarray((np.clip(alpha, 0, 1) * 255).astype(np.uint8), "L"))
    return sheet


def ink_layer(img: Image.Image) -> Image.Image:
    return _rgba(darkness(img))


def walls_layer(img: Image.Image, rooms: list[list[list[float]]], drop: list[list[list[float]]] = ()) -> Image.Image:
    """Thick dark strokes, plus the ink in a band along each known room outline.
    `drop`: normalized polygons whose inside is cleared (parts of the plan that no longer stand)."""
    dark = Image.fromarray((darkness(img) * 255).astype(np.uint8), "L")
    w, h = dark.size
    thick = dark.point(lambda v: 255 if v > 150 else 0).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    keep = np.asarray(thick, dtype=np.uint8).copy()
    if drop:
        mask = Image.new("L", (w, h), 0)
        for poly in drop:
            ImageDraw.Draw(mask).polygon([(x * w, y * h) for x, y in poly], fill=255)
        keep[np.asarray(mask) > 0] = 0
    if rooms:
        sides = sorted(((max(p[0] for p in r) - min(p[0] for p in r)) * w * (max(p[1] for p in r) - min(p[1] for p in r)) * h) ** 0.5
                       for r in rooms)
        reach = max(5, round(sides[len(sides) // 2] * 0.06))
        band = Image.new("L", (w, h), 0)
        draw = ImageDraw.Draw(band)
        for r in rooms:
            pts = [(x * w, y * h) for x, y in r]
            draw.line([*pts, pts[0]], fill=255, width=reach, joint="curve")
        closed = dark.point(lambda v: 255 if v > 90 else 0).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
        keep = np.maximum(keep, np.minimum(np.asarray(closed), np.asarray(band)))
    out = Image.fromarray(keep, "L").filter(ImageFilter.GaussianBlur(0.6))
    return _rgba(np.asarray(out, dtype=np.float32) / 255.0)


# --------------------------------------------------------------------------- vision rooms

class VisionRoom(BaseModel):
    label: str
    polygon: list[list[float]]
    room_type: str
    area_m2: float | None
    department: str | None


class VisionRooms(BaseModel):
    rooms: list[VisionRoom]


def vision_rooms(plan_png: Path, key_png: Path | None, *, floor: int, context: str, workstream: str = "ws5") -> list[VisionRoom]:
    text, version = load_prompt("cascade_rooms.v1")
    prompt = text.replace("{{floor}}", str(floor)).replace("{{context}}", context)
    images = [plan_png] + ([key_png] if key_png else [])
    res = complete(tier="vision", prompt=prompt, prompt_version=version, workstream=workstream,
                   step="plan_rooms", schema=VisionRooms, images=images, max_tokens=3000)
    return res.rooms if res else []


# --------------------------------------------------------------------------- geometry checks

def area(poly: list[list[float]]) -> float:
    return abs(sum(poly[i][0] * poly[i - 1][1] - poly[i - 1][0] * poly[i][1] for i in range(len(poly)))) / 2


def closed_ok(poly: list[list[float]]) -> bool:
    """At least 3 distinct corners inside 0..1 and a non-zero area. The last point joins the first."""
    return len({tuple(p) for p in poly}) >= 3 and all(0 <= c <= 1 for p in poly for c in p) and area(poly) > 1e-4


def overlap_share(a: list[list[float]], b: list[list[float]], res: int = 400) -> float:
    """Shared area over the smaller polygon, on a raster grid (no shapely here)."""
    ma, mb = (Image.new("1", (res, res), 0) for _ in range(2))
    ImageDraw.Draw(ma).polygon([(x * res, y * res) for x, y in a], fill=1)
    ImageDraw.Draw(mb).polygon([(x * res, y * res) for x, y in b], fill=1)
    na, nb = np.asarray(ma), np.asarray(mb)
    small = min(na.sum(), nb.sum())
    return float((na & nb).sum() / small) if small else 0.0


def snap_rect(poly: list[list[float]], walls: np.ndarray, reach: float = 0.03) -> list[list[float]]:
    """Move each side of a box to the strongest wall line nearby. Polygons that are not boxes stay as they are."""
    if len(poly) != 4:
        return poly
    h, w = walls.shape
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)

    def col(x: float) -> float:
        s, e = max(0, int((x - reach) * w)), min(w, int((x + reach) * w) + 1)
        band = walls[int(y0 * h):int(y1 * h), s:e].sum(axis=0)
        return (s + int(np.argmax(band))) / w if band.size and band.max() > 0 else x

    def row(y: float) -> float:
        s, e = max(0, int((y - reach) * h)), min(h, int((y + reach) * h) + 1)
        band = walls[s:e, int(x0 * w):int(x1 * w)].sum(axis=1)
        return (s + int(np.argmax(band))) / h if band.size and band.max() > 0 else y

    nx0, nx1, ny0, ny1 = col(x0), col(x1), row(y0), row(y1)
    if nx1 - nx0 < (x1 - x0) * 0.6 or ny1 - ny0 < (y1 - y0) * 0.6:
        return poly  # the snap collapsed the box, keep the vision box
    r = lambda v: round(v, 4)  # noqa: E731
    return [[r(nx0), r(ny0)], [r(nx1), r(ny0)], [r(nx1), r(ny1)], [r(nx0), r(ny1)]]


def save_png(img: Image.Image, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    img.save(target, "PNG", optimize=True)


def dump(obj, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(obj, indent=1, ensure_ascii=False, default=str))
