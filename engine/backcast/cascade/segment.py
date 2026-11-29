"""Floor-plan segmentation with the owner's U-Net (ResNet-34 encoder) into walls, openings and interior layers.

Run: uv run --with torch --with segmentation-models-pytorch python -m backcast.cascade.segment [--building ID]
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
MODEL = ROOT / "data/models/floorplan-seg.pt"
BUILDINGS = ROOT / "ui/public/data/buildings"
DEFAULT_MPP = 0.2  # docs/decisions/ws5.md: a 7.2 m column grid is about 36 px in the Noodi plans
# Channel order follows the checkpoint metrics: iou_interior, iou_wall, iou_boundary, iou_opening.
INTERIOR, WALL, BOUNDARY, OPENING = range(4)
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)


def load(path: Path = MODEL):
    import torch
    import segmentation_models_pytorch as smp

    ck = torch.load(path, map_location="cpu", weights_only=True)  # plain tensors only, no pickled code
    sd = ck["state_dict"]
    n = sd["segmentation_head.0.weight"].shape[0]
    dec = [sd[f"decoder.blocks.{i}.conv1.0.weight"].shape[0] for i in range(5)]
    net = smp.Unet(encoder_name=ck.get("encoder", "resnet34"), encoder_weights=None, classes=n, decoder_channels=dec)
    net.load_state_dict({k: v.float() for k, v in sd.items()})
    net.eval()
    return net, float(ck["canon_ppm"]), ck.get("metrics", {})


def infer(net, rgb: np.ndarray, tile: int = 1024, pad: int = 64) -> np.ndarray:
    """Sigmoid probabilities (C, H, W) for an RGB uint8 image, in overlapping tiles on the CPU."""
    import torch

    h, w, _ = rgb.shape
    x = ((rgb.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1)
    out = None
    step = tile - 2 * pad
    with torch.inference_mode():
        for y0 in range(0, h, step):
            for x0 in range(0, w, step):
                ya, xa = max(0, y0 - pad), max(0, x0 - pad)
                yb, xb = min(h, y0 + step + pad), min(w, x0 + step + pad)
                t = x[:, ya:yb, xa:xb]
                ph, pw = (-t.shape[1]) % 32, (-t.shape[2]) % 32
                t = np.pad(t, ((0, 0), (0, ph), (0, pw)), mode="reflect" if min(t.shape[1:]) > 32 else "edge")
                p = torch.sigmoid(net(torch.from_numpy(t)[None]))[0].numpy()
                if out is None:
                    out = np.zeros((p.shape[0], h, w), np.float32)
                ye, xe = min(h, y0 + step), min(w, x0 + step)
                out[:, y0:ye, x0:xe] = p[:, y0 - ya:ye - ya, x0 - xa:xe - xa]
    return out


def layer(mask: np.ndarray, rgb=(28, 26, 51)) -> Image.Image:
    """A mask as an RGBA layer: the twin reads the alpha channel."""
    a = np.zeros((*mask.shape, 4), np.uint8)
    a[..., :3] = rgb
    a[..., 3] = np.where(mask, 255, 0)
    return Image.fromarray(a, "RGBA")


def segment_floor(net, canon_ppm: float, plan: Path, mpp: float, scale: float = 0.5) -> dict:
    """Wall, opening and interior masks at plan pixels. `scale` < 1 runs below canon_ppm (see docs/decisions/ws5-seg.md)."""
    from scipy import ndimage

    img = Image.open(plan).convert("RGB")
    k = canon_ppm * mpp * scale  # plan pixels to model pixels
    big = img.resize((round(img.width * k), round(img.height * k)), Image.BICUBIC)
    p = infer(net, np.asarray(big))

    def down(m, cut=40):  # share of model pixels set in each plan pixel, above cut/255
        return np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize(img.size, Image.BOX)) > cut

    wall = down(p[WALL] > 0.5)
    lab, n = ndimage.label(wall)
    size = ndimage.sum(wall, lab, range(n + 1))
    wall &= size[lab] >= 6  # drop specks of a few plan pixels (text, hatching)
    opening = down(p[OPENING] > 0.5)
    return {"wall": wall, "opening": opening, "interior": down(p[INTERIOR] > 0.5, 127), "scale": k}


def wings(rooms: list[dict], floor: int, shape: tuple[int, int]) -> np.ndarray:
    """The union of the room polygons (unit coordinates) of a floor as a plan pixel mask."""
    from PIL import ImageDraw

    h, w = shape
    im = Image.new("L", (w, h))
    dr = ImageDraw.Draw(im)
    for r in rooms:
        # The 1976 plan does not show the new Noodi part: the old walls layer drops it too (building.py).
        if r["floor"] == floor and not r["room_id"].endswith("-noodi"):
            dr.polygon([(u * w, v * h) for u, v in r["polygon"]], fill=255)
    return np.asarray(im) > 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--building", default="tuni-sahkotalo-noodi")
    ap.add_argument("--floors", default="")
    ap.add_argument("--scale", type=float, default=0.5)
    args = ap.parse_args(argv)
    d = BUILDINGS / args.building
    b = json.loads((d / "building.json").read_text())
    net, canon, metrics = load()
    print("checkpoint metrics:", metrics)
    for f in b["floors"]:
        if args.floors and str(f["floor"]) not in args.floors.split(","):
            continue
        n = f["floor"]
        old = d / f["walls_image"]
        keep = d / f"walls_f{n}.ink.png"
        if not keep.exists():
            shutil.copy(old, keep)
        r = segment_floor(net, canon, d / f["plan_image"], f.get("meters_per_unit") or DEFAULT_MPP, args.scale)
        # The old outline walls stay under the model walls: they close the building outline for the inside flood fill.
        outline = np.asarray(Image.open(keep).getchannel("A")) > 127
        # The model also marks the column grid lines across the sheet: keep its walls inside the wing polygons only.
        inside = wings(b["rooms"], n, outline.shape)
        r["opening"] &= inside
        # Openings cut the model walls only: cuts in the outline let the inside flood fill leak out.
        # Straight bars, not pixel steps: model walls cut at the openings, the outline kept closed for the inside flood fill.
        walls = straighten(r["wall"] & inside & ~outline, r["opening"]) | straighten(outline, np.zeros_like(outline), min_len=4)
        noodi = Image.fromarray(np.zeros(outline.shape, np.uint8))
        from PIL import ImageDraw
        h, w = outline.shape
        for room in b["rooms"]:  # the new Noodi part is not on the 1976 sheet: its box becomes the wall
            if room["floor"] == n and room["room_id"].endswith("-noodi"):
                ImageDraw.Draw(noodi).polygon([(u * w, v * h) for u, v in room["polygon"]], outline=255, width=2)
        layer(walls | (np.asarray(noodi) > 0)).save(d / f"walls_f{n}.png", optimize=True)
        layer(r["opening"], (74, 144, 240)).save(d / f"openings_f{n}.png", optimize=True)
        layer(r["interior"], (253, 252, 255)).save(d / f"interior_f{n}.png", optimize=True)
        print(f"floor {n}: scale x{r['scale']:.2f}, model wall px {int(r['wall'].sum())}, outline px {int(outline.sum())}, opening px {int(r['opening'].sum())}, interior px {int(r['interior'].sum())}")


if __name__ == "__main__":
    main()


def straighten(mask: np.ndarray, opening: np.ndarray, t: int = 2, min_len: int = 6) -> np.ndarray:
    """Wall mask to straight axis-aligned wall bars of constant thickness `t` px, with the openings cut out.

    shortcut: snaps to 0 and 90 degrees only (the Noodi plans are axis-aligned), add a Hough angle histogram for skewed plans.
    """
    import cv2

    m = mask.astype(np.uint8)
    out = np.zeros_like(m)
    for kx, ky in ((min_len, 1), (1, min_len)):
        runs = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (kx, ky)))
        n, _, st, _ = cv2.connectedComponentsWithStats(runs, connectivity=4)
        for x, y, w, h, _a in st[1:]:
            if kx > 1:  # horizontal bar on the centre line, run on by t/2 at both ends to close corners
                cy = (y + h // 2) // t * t
                out[cy:cy + t, max(0, x - t // 2):x + w + t // 2] = 1
            else:
                cx = (x + w // 2) // t * t
                out[max(0, y - t // 2):y + h + t // 2, cx:cx + t] = 1
    return (out > 0) & ~opening
