"""Month calendars: weekday of a date, nth weekday, counting marked days."""
from __future__ import annotations

import calendar as pycal
import datetime as dt

from PIL import Image, ImageDraw

from ..core import Family, Question, Reject
from ..pil_utils import font, save_png

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
ORD = {1: "first", 2: "second", 3: "third", 4: "fourth"}


def ordinal(n: int) -> str:
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


class CalendarView(Family):
    name = "calendar"
    description = "Month calendar pages with marked days; week starts on Monday or Sunday."
    qtypes = ("weekday_of", "nth_weekday", "count_marked", "count_weekday")

    def sample(self, rng, difficulty, trap, overrides=None):
        year, month = rng.randint(2019, 2030), rng.randint(1, 12)
        trap_kinds = [rng.choice(["sunday_start", "marked_weekend"])] if trap else []
        first = 6 if "sunday_start" in trap_kinds or (difficulty == "hard" and rng.random() < 0.5) else 0
        ndays = pycal.monthrange(year, month)[1]
        n_marked = {"easy": rng.randint(2, 4), "medium": rng.randint(4, 7), "hard": rng.randint(7, 10)}[difficulty]
        marked = sorted(rng.sample(range(1, ndays + 1), n_marked))
        return {"year": year, "month": month, "first_weekday": first, "marked": marked, "trap_kinds": trap_kinds,
                "difficulty": difficulty, "abbrev": difficulty != "easy"}

    def render(self, p, path):
        img = Image.new("RGB", (640, 480), (255, 255, 255))
        d = ImageDraw.Draw(img)
        cal = pycal.Calendar(firstweekday=p["first_weekday"])
        weeks = cal.monthdayscalendar(p["year"], p["month"])
        order = [(p["first_weekday"] + k) % 7 for k in range(7)]
        cw, ch = 84, min(62, 360 // len(weeks))
        ox, oy = (640 - 7 * cw) // 2, 70
        d.text((320, 28), f"{pycal.month_name[p['month']]} {p['year']}", font=font(28, "bold"), fill=(0, 0, 0),
               anchor="mm")
        headers = []
        for k, wd in enumerate(order):
            label = DAYS[wd][:3]
            x = ox + k * cw + cw / 2
            d.text((x, oy + 14), label, font=font(16, "bold"), fill=(200, 40, 40) if wd >= 5 else (40, 40, 40),
                   anchor="mm")
            headers.append({"label": label, "x": x})
        cells = []
        for r, week in enumerate(weeks):
            for k, day in enumerate(week):
                x0, y0 = ox + k * cw, oy + 30 + r * ch
                d.rectangle([x0, y0, x0 + cw, y0 + ch], outline=(190, 190, 190))
                if day:
                    if day in p["marked"]:
                        d.ellipse([x0 + cw / 2 - 20, y0 + ch / 2 - 20, x0 + cw / 2 + 20, y0 + ch / 2 + 20],
                                  outline=(31, 119, 180), width=3)
                    d.text((x0 + cw / 2, y0 + ch / 2), str(day), font=font(18), fill=(0, 0, 0), anchor="mm")
                    cells.append({"day": day, "x": x0 + cw / 2, "marked": day in p["marked"]})
        save_png(img, path)
        return {"headers": headers, "cells": cells}

    def pick_qtype(self, p, rng):
        if "sunday_start" in p["trap_kinds"]:
            return rng.choice(["weekday_of", "nth_weekday"])
        if "marked_weekend" in p["trap_kinds"]:
            return "count_marked"
        return rng.choice(self.qtypes)

    def ask(self, p, trace, rng, qtype):
        y, m = p["year"], p["month"]
        ndays = pycal.monthrange(y, m)[1]
        if qtype == "weekday_of":
            day = rng.randint(1, ndays)
            return Question(qtype, f"According to this calendar, on which day of the week is the {ordinal(day)}?",
                            DAYS[dt.date(y, m, day).weekday()], "label", {}, DAYS, {"day": day})
        if qtype == "nth_weekday":
            wd, nth = rng.randrange(7), rng.randint(1, 4)
            dates = [d_ for d_ in range(1, ndays + 1) if dt.date(y, m, d_).weekday() == wd]
            return Question(qtype, f"What is the date of the {ORD[nth]} {DAYS[wd]} of this month? Answer with the day "
                            "number.", dates[nth - 1], "int", {}, None, {"wd": DAYS[wd], "nth": nth})
        if qtype == "count_marked":
            if "marked_weekend" in p["trap_kinds"]:
                n = sum(dt.date(y, m, d_).weekday() >= 5 for d_ in p["marked"])
                if n == 0:
                    raise Reject("no weekend marks")
                return Question(qtype, "How many of the circled dates fall on a Saturday or Sunday?", n, "int", {},
                                None, {"weekend": True})
            return Question(qtype, "How many dates are circled on this calendar?", len(p["marked"]), "int")
        if qtype == "count_weekday":
            wd = rng.randrange(7)
            return Question(qtype, f"How many {DAYS[wd]}s are there in this month?",
                            sum(dt.date(y, m, d_).weekday() == wd for d_ in range(1, ndays + 1)), "int", {}, None,
                            {"wd": DAYS[wd]})
        raise ValueError(qtype)

    def solve(self, trace, qtype, q):
        # weekday of each drawn cell = header drawn in the same column (no date library used here)
        col = {round(h["x"]): h["label"] for h in trace["headers"]}
        full = {dd[:3]: dd for dd in DAYS}
        wd_of = {c["day"]: full[col[round(c["x"])]] for c in trace["cells"]}
        if qtype == "weekday_of":
            return wd_of[q["day"]]
        if qtype == "nth_weekday":
            return sorted(d_ for d_, w in wd_of.items() if w == q["wd"])[q["nth"] - 1]
        if qtype == "count_marked":
            marked = [c["day"] for c in trace["cells"] if c["marked"]]
            if q.get("weekend"):
                return sum(wd_of[d_] in ("Saturday", "Sunday") for d_ in marked)
            return len(marked)
        if qtype == "count_weekday":
            return sum(w == q["wd"] for w in wd_of.values())
        raise ValueError(qtype)
