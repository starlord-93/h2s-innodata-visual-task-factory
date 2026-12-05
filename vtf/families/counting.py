"""Object counting in synthetic scenes: by shape, by colour, by both, and the most common shape."""
from __future__ import annotations

import math

import numpy as np
from collections import Counter

from ..core import Family, Question, Reject
from ..pil_utils import MaskedCanvas, hex_to_rgb, save_png
from ..render_utils import CONFUSABLE, NAMED_COLORS

SHAPES = ["circle", "square", "triangle", "star"]
BASE_COLORS = ["red", "blue", "green", "orange", "purple", "black"]
MIN_VISIBLE = 0.55  # every object keeps at least 55% of its area visible


class Counting(Family):
    name = "counting"
    description = "Count coloured shapes in a scene, with optional occlusion and confusable colours."
    qtypes = ("count_color_shape", "count_shape", "count_color", "most_common_shape", "count_total")
    sweeps = {"n": [4, 8, 12, 16, 24, 32, 40]}

    def sample(self, rng, difficulty, trap, overrides=None):
        o = overrides or {}
        n = {"easy": rng.randint(4, 8), "medium": rng.randint(9, 15), "hard": rng.randint(16, 24)}[difficulty]
        trap_kinds = rng.sample(["occlusion", "similar_colors", "size_jitter"], k=rng.choice([1, 2])) if trap else []
        n = o.get("n", n)
        n_colors = {"easy": 3, "medium": 4, "hard": 5}[difficulty]
        palette = rng.sample(BASE_COLORS, n_colors)
        if "similar_colors" in trap_kinds:
            a, b = rng.choice(CONFUSABLE)
            palette = [c for c in palette if c not in (a, b)][: n_colors - 2] + [a, b]
        shapes = SHAPES[: {"easy": 3, "medium": 4, "hard": 4}[difficulty]]
        r_base = {"easy": 26, "medium": 22, "hard": 18}[difficulty]
        if n > 30:
            r_base = 14
        objs = []
        tries = 0
        while len(objs) < n:
            tries += 1
            if tries > 8000:
                raise Reject("cannot place objects")
            r = r_base * (rng.uniform(0.6, 1.4) if "size_jitter" in trap_kinds else rng.uniform(0.9, 1.1))
            x, y = rng.uniform(r + 6, 640 - r - 6), rng.uniform(r + 6, 480 - r - 6)
            min_sep = 1.15 if "occlusion" in trap_kinds else 2.15
            if all(math.hypot(x - ox, y - oy) >= min_sep * max(r, orr) for ox, oy, orr, *_ in objs):
                objs.append((round(x, 1), round(y, 1), round(r, 1), rng.choice(shapes), rng.choice(palette),
                             round(rng.uniform(0, 360), 1)))
        bg = (255, 255, 255) if difficulty == "easy" else rng.choice([(255, 255, 255), (246, 244, 238), (238, 242, 246)])
        return {"objects": objs, "bg": bg, "trap_kinds": trap_kinds, "difficulty": difficulty,
                "palette": palette, "shapes": shapes}

    def render(self, p, path):
        cv = MaskedCanvas(bg=tuple(p["bg"]))
        for i, (x, y, r, shape, color, rot) in enumerate(p["objects"], start=1):
            cv.shape(i, shape, x, y, r, hex_to_rgb(NAMED_COLORS[color]), rot)
        vis = cv.visibility(range(1, len(p["objects"]) + 1))
        objs = []
        for i, (x, y, r, shape, color, rot) in enumerate(p["objects"], start=1):
            full = MaskedCanvas(bg=(0, 0, 0))
            full.shape(1, shape, x, y, r, (255, 255, 255), rot)
            area = int((np.asarray(full.mask) == 1).sum())
            n_vis, cx, cy, rgb = vis[i]
            # name the colour the image really shows: nearest named colour to the visible mean
            seen = min(NAMED_COLORS, key=lambda c: sum((a - b) ** 2 for a, b in zip(hex_to_rgb(NAMED_COLORS[c]), rgb)))
            objs.append({"id": i, "shape": shape, "color_seen": seen, "visible_px": n_vis, "area_px": area,
                         "visible_frac": round(n_vis / max(area, 1), 3)})
        save_png(cv.img, path)
        return {"objects": objs, "min_visible_frac": min(o["visible_frac"] for o in objs)}

    def pick_qtype(self, p, rng):
        if "similar_colors" in p["trap_kinds"]:
            return rng.choice(["count_color", "count_color_shape"])
        if "occlusion" in p["trap_kinds"]:
            return rng.choice(["count_total", "count_shape"])
        return rng.choice(self.qtypes)

    def ask(self, p, trace, rng, qtype):
        if trace["min_visible_frac"] < MIN_VISIBLE:
            raise Reject("an object is hidden too much")
        objs = p["objects"]
        if qtype == "count_color_shape":
            if rng.random() < 0.85:  # mostly ask about a combination that exists; zero answers test hallucination
                pool = [o for o in objs if o[4] in p["palette"][-2:]] if "similar_colors" in p["trap_kinds"] else objs
                o = rng.choice(pool or objs)
                c, s = o[4], o[3]
            else:
                c, s = rng.choice(p["palette"]), rng.choice(p["shapes"])
            word = s + ("es" if s.endswith("x") else "s")
            return Question(qtype, f"How many {c} {word} are in the image?",
                            sum(o[3] == s and o[4] == c for o in objs), "int", {}, None, {"c": c, "s": s})
        if qtype == "count_shape":
            s = rng.choice(objs)[3] if rng.random() < 0.9 else rng.choice(p["shapes"])
            return Question(qtype, f"How many {s}s are in the image, of any colour?", sum(o[3] == s for o in objs),
                            "int", {}, None, {"s": s})
        if qtype == "count_color":
            c = rng.choice(p["palette"][-2:]) if "similar_colors" in p["trap_kinds"] else rng.choice(p["palette"])
            return Question(qtype, f"How many {c} objects are in the image, of any shape?",
                            sum(o[4] == c for o in objs), "int", {}, None, {"c": c})
        if qtype == "most_common_shape":
            cnt = Counter(o[3] for o in objs).most_common()
            if len(cnt) > 1 and cnt[0][1] - cnt[1][1] < 2:
                raise Reject("no clear winner")
            return Question(qtype, "Which shape appears most often in the image?", cnt[0][0], "label", {},
                            list(p["shapes"]))
        if qtype == "count_total":
            return Question(qtype, "How many objects are in the image in total?", len(objs), "int")
        raise ValueError(qtype)

    def solve(self, trace, qtype, q):
        objs = [o for o in trace["objects"] if o["visible_px"] > 0]
        if qtype == "count_color_shape":
            return sum(o["shape"] == q["s"] and o["color_seen"] == q["c"] for o in objs)
        if qtype == "count_shape":
            return sum(o["shape"] == q["s"] for o in objs)
        if qtype == "count_color":
            return sum(o["color_seen"] == q["c"] for o in objs)
        if qtype == "most_common_shape":
            return Counter(o["shape"] for o in objs).most_common(1)[0][0]
        if qtype == "count_total":
            return len(objs)
        raise ValueError(qtype)
