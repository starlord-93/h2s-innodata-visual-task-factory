"""Spatial reasoning: left/right/above, nearest object, extremes, counting by side."""
from __future__ import annotations

import math

from ..core import Family, Question, Reject
from ..pil_utils import MaskedCanvas, hex_to_rgb, save_png
from ..render_utils import NAMED_COLORS

SHAPES = ["circle", "square", "triangle", "star", "hexagon"]
COLORS = ["red", "blue", "green", "orange", "purple", "black", "pink", "brown"]


def nm(o):
    return f"{o['color']} {o['shape']}"


class Spatial(Family):
    name = "spatial"
    description = "Relations between uniquely named objects: left of, above, nearest, extremes."
    qtypes = ("left_of", "above", "nearest", "extreme", "count_right_of")

    def sample(self, rng, difficulty, trap, overrides=None):
        n = {"easy": rng.randint(3, 4), "medium": rng.randint(5, 6), "hard": rng.randint(7, 9)}[difficulty]
        trap_kinds = [rng.choice(["near_tie", "same_shape"])] if trap else []
        combos = [(c, s) for c in COLORS for s in SHAPES]
        if "same_shape" in trap_kinds:
            s = rng.choice(SHAPES)
            combos = [(c, s) for c in COLORS]
        n = min(n, len(combos))
        picks = rng.sample(combos, n)
        objs, tries = [], 0
        while len(objs) < n:
            tries += 1
            if tries > 5000:
                raise Reject("cannot place")
            r = rng.uniform(18, 28)
            x, y = rng.uniform(40, 600), rng.uniform(40, 440)
            if all(math.hypot(x - o["x"], y - o["y"]) > 75 for o in objs):
                c, s = picks[len(objs)]
                objs.append({"color": c, "shape": s, "x": round(x, 1), "y": round(y, 1), "r": round(r, 1),
                             "rot": round(rng.uniform(0, 30), 1)})
        return {"objects": objs, "trap_kinds": trap_kinds, "difficulty": difficulty,
                "bg": rng.choice([(255, 255, 255), (245, 245, 240)])}

    def render(self, p, path):
        cv = MaskedCanvas(bg=tuple(p["bg"]))
        for i, o in enumerate(p["objects"], start=1):
            cv.shape(i, o["shape"], o["x"], o["y"], o["r"], hex_to_rgb(NAMED_COLORS[o["color"]]), o["rot"])
        vis = cv.visibility(range(1, len(p["objects"]) + 1))
        save_png(cv.img, path)
        # centroids measured from the id mask, not taken from params
        return {"objects": [{"name": nm(o), "cx": round(vis[i][1], 2), "cy": round(vis[i][2], 2), "px": vis[i][0]}
                            for i, o in enumerate(p["objects"], start=1)]}

    def ask(self, p, trace, rng, qtype):
        objs = p["objects"]
        cen = {nm(o): (o["x"], o["y"]) for o in objs}  # intended positions; the solver uses mask centroids
        gap = 12 if "near_tie" in p["trap_kinds"] else 30
        names = [nm(o) for o in objs]
        if qtype in ("left_of", "above"):
            pairs = [(a, b) for a in names for b in names if a != b]
            k = 0 if qtype == "left_of" else 1
            if "near_tie" in p["trap_kinds"]:
                pairs.sort(key=lambda ab: abs(cen[ab[0]][k] - cen[ab[1]][k]))
                pairs = [ab for ab in pairs if abs(cen[ab[0]][k] - cen[ab[1]][k]) >= gap][:3]
            else:
                pairs = [ab for ab in pairs if abs(cen[ab[0]][k] - cen[ab[1]][k]) >= gap]
            if not pairs:
                raise Reject("no clear pair")
            a, b = rng.choice(pairs)
            word = "to the left of" if k == 0 else "above"
            yes = cen[a][k] < cen[b][k]
            return Question(qtype, f"Is the {a} {word} the {b}? Answer yes or no.", "yes" if yes else "no", "label",
                            {}, ["yes", "no"], {"a": a, "b": b})
        if qtype == "nearest":
            a = rng.choice(names)
            d = sorted((math.dist(cen[a], cen[b]), b) for b in names if b != a)
            if len(d) < 2 or d[1][0] - d[0][0] < gap:
                raise Reject("nearest not clear")
            return Question(qtype, f"Which object is closest to the {a}? Answer with its colour and shape.",
                            d[0][1], "label", {}, [x for x in names if x != a], {"a": a})
        if qtype == "extreme":
            side = rng.choice(["left", "right", "top", "bottom"])
            k, sign = {"left": (0, 1), "right": (0, -1), "top": (1, 1), "bottom": (1, -1)}[side]
            order = sorted(names, key=lambda n_: sign * cen[n_][k])
            if abs(cen[order[0]][k] - cen[order[1]][k]) < gap:
                raise Reject("extreme not clear")
            word = {"left": "furthest to the left", "right": "furthest to the right", "top": "closest to the top",
                    "bottom": "closest to the bottom"}[side]
            return Question(qtype, f"Which object is {word} of the image? Answer with its colour and shape.",
                            order[0], "label", {}, names, {"side": side})
        if qtype == "count_right_of":
            a = rng.choice(names)
            if any(abs(cen[b][0] - cen[a][0]) < gap for b in names if b != a):
                raise Reject("borderline object")
            return Question(qtype, f"How many objects are to the right of the {a}?",
                            sum(cen[b][0] > cen[a][0] for b in names if b != a), "int", {}, None, {"a": a})
        raise ValueError(qtype)

    def solve(self, trace, qtype, q):
        cen = {t["name"]: (t["cx"], t["cy"]) for t in trace["objects"]}
        if qtype == "left_of":
            return "yes" if cen[q["a"]][0] < cen[q["b"]][0] else "no"
        if qtype == "above":
            return "yes" if cen[q["a"]][1] < cen[q["b"]][1] else "no"
        if qtype == "nearest":
            return min((b for b in cen if b != q["a"]), key=lambda b: math.dist(cen[q["a"]], cen[b]))
        if qtype == "extreme":
            k, sign = {"left": (0, 1), "right": (0, -1), "top": (1, 1), "bottom": (1, -1)}[q["side"]]
            return min(cen, key=lambda n_: sign * cen[n_][k])
        if qtype == "count_right_of":
            return sum(c[0] > cen[q["a"]][0] for b, c in cen.items() if b != q["a"])
        raise ValueError(qtype)
