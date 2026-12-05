"""A classical computer-vision baseline that reads only pixels (never the answer key or the trace).

It segments the image by colour and counts connected components. It is a fair, transparent
reference point: it does well on clean counting and breaks on occlusion and density, which is
exactly what the breaking-point sweeps are designed to expose. It answers only the question
types it supports; other tasks are skipped, not scored.
"""
from __future__ import annotations

import io
import re

import numpy as np
from PIL import Image
from scipy import ndimage

from .pil_utils import hex_to_rgb
from .render_utils import NAMED_COLORS

SUPPORTED = {("counting", "count_total"), ("counting", "count_color"), ("scatter_plot", "count_points"),
             ("scatter_plot", "count_group")}
COLORFUL = ["red", "blue", "green", "orange", "purple", "brown", "pink", "olive", "cyan", "yellow", "black"]


def _components(mask: np.ndarray, min_px: int) -> int:
    lab, n = ndimage.label(mask)
    if n == 0:
        return 0
    sizes = ndimage.sum(mask, lab, range(1, n + 1))
    return int((sizes >= min_px).sum())


def _color_mask(rgb: np.ndarray, names: list[str], tol: int = 60) -> np.ndarray:
    m = np.zeros(rgb.shape[:2], dtype=bool)
    for nm in names:
        c = np.array(hex_to_rgb(NAMED_COLORS[nm]), dtype=np.int32)
        m |= np.abs(rgb.astype(np.int32) - c).sum(axis=2) < tol
    return m


class PixelBaseline:
    name = "cv-pixel-baseline"
    simulated = False

    def supports(self, task) -> bool:
        return (task.family, task.qtype) in SUPPORTED

    def ask_task(self, task, image_bytes, prompt):
        rgb = np.asarray(Image.open(io.BytesIO(image_bytes)).convert("RGB"))
        q = task.question.lower()
        if task.family == "counting":
            if task.qtype == "count_total":
                bg = np.array(rgb[2, 2], dtype=np.int32)
                mask = np.abs(rgb.astype(np.int32) - bg).sum(axis=2) > 40
                n = _components(mask, 60)
            else:
                color = next(c for c in NAMED_COLORS if re.search(rf"\b{c}\b", q))
                n = _components(_color_mask(rgb, [color], 40), 60)
            return f"Connected components after colour segmentation.\nANSWER: {n}", {}
        if task.family == "scatter_plot":
            if task.qtype == "count_group":
                color = next(c for c in NAMED_COLORS if re.search(rf"\b{c}\b", q))
                names = [color]
            else:
                names = [c for c in COLORFUL if c != "black"]
            mask = _color_mask(rgb, names, 90)
            sat = rgb.max(axis=2).astype(np.int32) - rgb.min(axis=2).astype(np.int32)
            mask &= sat > 50  # markers are saturated; anti-aliased grey text is not
            # drop the legend: find the x axis (the longest dark horizontal line) and ignore anything right of it
            dark = rgb.astype(np.int32).sum(axis=2) < 200
            row = int(dark.sum(axis=1).argmax())
            cols = np.where(dark[row])[0]
            if len(cols):
                mask[:, cols.max() + 3:] = False
            return f"Connected components of marker colours.\nANSWER: {_components(mask, 20)}", {}
        return "unsupported", {}
