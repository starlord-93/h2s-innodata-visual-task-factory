"""Helpers for scenes drawn with Pillow: fonts, shapes, an id mask for visibility checks."""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .render_utils import FONT_BOLD, FONT_MONO, FONT_PATH

CANVAS = (640, 480)


@lru_cache(maxsize=64)
def font(size: int, kind: str = "regular"):
    path = {"regular": FONT_PATH, "bold": FONT_BOLD, "mono": FONT_MONO}[kind]
    return ImageFont.truetype(path, size)


def hex_to_rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def shape_points(shape: str, cx: float, cy: float, r: float, rot: float = 0.0) -> list:
    if shape == "triangle":
        k, off = 3, -90
    elif shape == "square":
        k, off = 4, 45
    elif shape == "star":
        pts = []
        for i in range(10):
            rr = r if i % 2 == 0 else r * 0.45
            a = math.radians(-90 + rot + i * 36)
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        return pts
    elif shape == "hexagon":
        k, off = 6, 0
    else:
        raise ValueError(shape)
    rr = r * (1.25 if shape == "square" else 1.0)
    return [(cx + rr * math.cos(math.radians(off + rot + i * 360 / k)),
             cy + rr * math.sin(math.radians(off + rot + i * 360 / k))) for i in range(k)]


def draw_shape(draw: ImageDraw.ImageDraw, shape: str, cx, cy, r, fill, rot=0.0, outline=None):
    if shape == "circle":
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill, outline=outline)
    else:
        draw.polygon(shape_points(shape, cx, cy, r, rot), fill=fill, outline=outline)


class MaskedCanvas:
    """An RGB image plus an id mask. Each object paints its id into the mask, so the
    validator can measure how much of each object is really visible in the final image."""

    def __init__(self, size=CANVAS, bg=(255, 255, 255)):
        self.img = Image.new("RGB", size, bg)
        self.mask = Image.new("I", size, 0)
        self.draw = ImageDraw.Draw(self.img)
        self.mdraw = ImageDraw.Draw(self.mask)

    def shape(self, oid: int, shape, cx, cy, r, fill, rot=0.0):
        draw_shape(self.draw, shape, cx, cy, r, fill, rot)
        draw_shape(self.mdraw, shape, cx, cy, r, oid, rot)

    def visibility(self, ids) -> dict:
        """id -> (visible_pixel_count, centroid_x, centroid_y, mean_rgb)."""
        m = np.asarray(self.mask, dtype=np.int64)
        rgb = np.asarray(self.img, dtype=np.float64)
        ys, xs = np.indices(m.shape)
        out = {}
        for i in ids:
            sel = m == i
            n = int(sel.sum())
            if n == 0:
                out[i] = (0, -1.0, -1.0, (0, 0, 0))
                continue
            col = rgb[sel].mean(axis=0)
            out[i] = (n, float(xs[sel].mean()), float(ys[sel].mean()), tuple(int(round(c)) for c in col))
        return out


def save_png(img: Image.Image, path: str) -> None:
    img.save(path, format="PNG", optimize=False)


def ink_ratio(img: Image.Image, box, bg=(255, 255, 255), thresh: int = 60) -> float:
    """Share of pixels in ``box`` that differ clearly from the background."""
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    crop = np.asarray(img.crop((x0, y0, x1, y1)).convert("RGB"), dtype=np.int32)
    if crop.size == 0:
        return 0.0
    diff = np.abs(crop - np.array(bg, dtype=np.int32)).sum(axis=2) > thresh
    return float(diff.mean())
