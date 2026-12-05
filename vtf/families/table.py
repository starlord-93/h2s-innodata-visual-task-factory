"""Tables rendered as images: cell lookup, row of the maximum, column totals, conditional counts."""
from __future__ import annotations

from PIL import Image, ImageDraw

from ..core import Family, Question, Reject
from ..pil_utils import font, ink_ratio, save_png

ENTITIES = {
    "Store": [f"Store {k}" for k in range(1, 40)],
    "City": ["Austin", "Boston", "Chicago", "Denver", "Houston", "Miami", "Phoenix", "Portland", "Seattle", "Tampa",
             "Dallas", "Atlanta", "Detroit", "Orlando"],
    "Employee": ["Asha", "Bruno", "Chen", "Dana", "Eli", "Farah", "Goran", "Hana", "Ivan", "Jia", "Kofi", "Lena",
                 "Mira", "Noor"],
}
METRICS = [["Q1", "Q2", "Q3", "Q4", "Q5", "Q6"], ["Units", "Returns", "Orders", "Visits", "Leads", "Calls"]]


class Table(Family):
    name = "table"
    description = "Data tables as images, from small and clean to dense with confusable row names."
    qtypes = ("lookup", "row_max", "col_sum", "count_above")

    def sample(self, rng, difficulty, trap, overrides=None):
        rows = {"easy": rng.randint(3, 4), "medium": rng.randint(5, 7), "hard": rng.randint(8, 10)}[difficulty]
        cols = {"easy": 3, "medium": 4, "hard": 5}[difficulty]
        trap_kinds = [rng.choice(["dense", "similar_names"])] if trap else []
        if "dense" in trap_kinds:
            rows, cols = 13, 6
        kind = "Store" if "similar_names" in trap_kinds else rng.choice(list(ENTITIES))
        if "similar_names" in trap_kinds:
            a, b = rng.sample(range(1, 10), 2)
            pool = [f"Store {a}{b}", f"Store {b}{a}", f"Store {a}", f"Store {b}", f"Store {a}{a}", f"Store {b}{b}"]
            names = pool + rng.sample([x for x in ENTITIES["Store"] if x not in pool], max(0, rows - len(pool)))
            names = rng.sample(names, rows)
        else:
            names = rng.sample(ENTITIES[kind], rows)
        headers = rng.sample(rng.choice(METRICS), cols)
        data = [[rng.randint(10, 99) for _ in range(cols)] for _ in range(rows)]
        return {"kind": kind, "rows": names, "cols": headers, "data": data, "trap_kinds": trap_kinds,
                "zebra": difficulty != "hard", "gridlines": difficulty == "easy" or rng.random() < 0.5,
                "difficulty": difficulty, "font": 18 if rows <= 7 else 15 if rows <= 10 else 13}

    def render(self, p, path):
        R, C = len(p["rows"]), len(p["cols"])
        f, fb = font(p["font"]), font(p["font"], "bold")
        row_h = min(40, 440 // (R + 1))
        first_w, col_w = 150, min(90, 470 // C)
        ox, oy = (640 - first_w - col_w * C) // 2, (480 - row_h * (R + 1)) // 2
        img = Image.new("RGB", (640, 480), (255, 255, 255))
        d = ImageDraw.Draw(img)
        boxes = {}
        d.rectangle([ox, oy, ox + first_w + col_w * C, oy + row_h], fill=(220, 228, 240))
        d.text((ox + 8, oy + row_h / 2), p["kind"], font=fb, fill=(0, 0, 0), anchor="lm")
        for j, h in enumerate(p["cols"]):
            x = ox + first_w + j * col_w
            d.text((x + col_w / 2, oy + row_h / 2), h, font=fb, fill=(0, 0, 0), anchor="mm")
        for i, name in enumerate(p["rows"]):
            y = oy + (i + 1) * row_h
            if p["zebra"] and i % 2:
                d.rectangle([ox, y, ox + first_w + col_w * C, y + row_h], fill=(244, 244, 244))
            d.text((ox + 8, y + row_h / 2), name, font=f, fill=(0, 0, 0), anchor="lm")
            for j in range(C):
                x = ox + first_w + j * col_w
                s = str(p["data"][i][j])
                d.text((x + col_w / 2, y + row_h / 2), s, font=f, fill=(0, 0, 0), anchor="mm")
                tb = d.textbbox((x + col_w / 2, y + row_h / 2), s, font=f, anchor="mm")
                boxes[(i, j)] = {"cell": [x, y, x + col_w, y + row_h], "text": list(tb), "value": s}
        if p["gridlines"]:
            for i in range(R + 2):
                d.line([ox, oy + i * row_h, ox + first_w + col_w * C, oy + i * row_h], fill=(170, 170, 170))
            for j in range(C + 1):
                x = ox + first_w + j * col_w
                d.line([x, oy, x, oy + row_h * (R + 1)], fill=(170, 170, 170))
        save_png(img, path)
        cells = []
        for (i, j), b in boxes.items():
            inside = b["text"][0] >= b["cell"][0] and b["text"][2] <= b["cell"][2] and \
                b["text"][1] >= b["cell"][1] and b["text"][3] <= b["cell"][3]
            cells.append({"r": i, "c": j, "value": int(b["value"]), "fits": inside,
                          "ink": round(ink_ratio(img, b["text"]), 3)})
        # row and column labels as drawn, in drawn order
        return {"rows": list(p["rows"]), "cols": list(p["cols"]), "cells": cells,
                "all_fit": all(c["fits"] for c in cells), "min_ink": min(c["ink"] for c in cells)}

    def pick_qtype(self, p, rng):
        if p["trap_kinds"]:
            return rng.choice(["lookup", "lookup", "row_max"])
        return rng.choice(self.qtypes)

    def ask(self, p, trace, rng, qtype):
        if not trace["all_fit"] or trace["min_ink"] < 0.05:
            raise Reject("text does not fit its cell")
        rows, cols, data = p["rows"], p["cols"], p["data"]
        noun = p["kind"].lower()
        if qtype == "lookup":
            i, j = rng.randrange(len(rows)), rng.randrange(len(cols))
            return Question(qtype, f"In the table, what is the {cols[j]} value for {rows[i]}?", data[i][j], "int", {},
                            None, {"row": rows[i], "col": cols[j]})
        if qtype == "row_max":
            j = rng.randrange(len(cols))
            col = [r[j] for r in data]
            if sorted(col)[-1] == sorted(col)[-2]:
                raise Reject("tie")
            return Question(qtype, f"Which {noun} has the highest {cols[j]}?", rows[col.index(max(col))], "label", {},
                            list(rows), {"col": cols[j]})
        if qtype == "col_sum":
            j = rng.randrange(len(cols))
            return Question(qtype, f"What is the sum of the {cols[j]} column over all rows?",
                            sum(r[j] for r in data), "int", {}, None, {"col": cols[j]})
        if qtype == "count_above":
            j = rng.randrange(len(cols))
            t = rng.choice([30, 40, 50, 60, 70])
            return Question(qtype, f"How many rows have a {cols[j]} value greater than {t}?",
                            sum(r[j] > t for r in data), "int", {}, None, {"col": cols[j], "t": t})
        raise ValueError(qtype)

    def solve(self, trace, qtype, q):
        grid = {}
        for c in trace["cells"]:
            grid[(trace["rows"][c["r"]], trace["cols"][c["c"]])] = c["value"]
        if qtype == "lookup":
            return grid[(q["row"], q["col"])]
        if qtype == "row_max":
            return max(trace["rows"], key=lambda r: grid[(r, q["col"])])
        if qtype == "col_sum":
            return sum(grid[(r, q["col"])] for r in trace["rows"])
        if qtype == "count_above":
            return sum(grid[(r, q["col"])] > q["t"] for r in trace["rows"])
        raise ValueError(qtype)
