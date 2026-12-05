"""Scatter plots: counting points, counting by region or colour, correlation sign."""
from __future__ import annotations

import math

from ..core import Family, Question, Reject, rround
from ..render_utils import NAMED_COLORS, new_fig, save


class ScatterPlot(Family):
    name = "scatter_plot"
    description = "Scatter plots with one or two groups of points."
    qtypes = ("count_points", "count_region", "count_group", "correlation")
    sweeps = {"n": [5, 10, 15, 20, 30, 40, 60]}

    def sample(self, rng, difficulty, trap, overrides=None):
        o = overrides or {}
        n = {"easy": rng.randint(5, 10), "medium": rng.randint(11, 18), "hard": rng.randint(19, 28)}[difficulty]
        trap_kinds = [rng.choice(["overlap", "dense"])] if trap else []
        if "dense" in trap_kinds:
            n = rng.randint(35, 50)
        n = o.get("n", n)
        groups = 2 if difficulty != "easy" and rng.random() < 0.6 else 1
        slope = rng.choice([-1, 1]) * rng.uniform(0.6, 1.2)
        min_d = 0.013 if "overlap" in trap_kinds else (0.035 if n > 30 else 0.06)
        pts = []
        tries = 0
        while len(pts) < n:
            tries += 1
            if tries > 20000:
                raise Reject("cannot place points")
            x = rng.uniform(5, 95)
            y = 50 + slope * (x - 50) + rng.gauss(0, 12)
            if not 3 < y < 97:
                continue
            if "overlap" in trap_kinds and pts and rng.random() < 0.5:
                bx, by = rng.choice(pts)[:2]
                ang = rng.uniform(0, 2 * math.pi)
                x, y = bx + 1.5 * math.cos(ang), by + 1.5 * math.sin(ang)
                if not (2 < x < 98 and 2 < y < 98):
                    continue
            if all(math.hypot((x - a) / 100, (y - b) / 100) >= min_d for a, b, _ in pts):
                pts.append((rround(x, 2), rround(y, 2), rng.randrange(groups)))
        gnames = rng.sample(["blue", "orange", "green", "purple", "red"], groups)
        return {"points": pts, "group_colors": gnames, "slope": rround(slope, 3), "trap_kinds": trap_kinds,
                "marker_size": 60 if n <= 30 else 36, "grid": rng.random() < 0.5, "difficulty": difficulty,
                "xlabel": rng.choice(["Hours studied", "Ad spend ($k)", "Temperature (C)", "Distance (km)"]),
                "ylabel": rng.choice(["Score", "Revenue ($k)", "Sales", "Time (min)"])}

    def render(self, p, path):
        fig, ax = new_fig()
        for g, cname in enumerate(p["group_colors"]):
            xs = [x for x, y, k in p["points"] if k == g]
            ys = [y for x, y, k in p["points"] if k == g]
            ax.scatter(xs, ys, s=p["marker_size"], color=NAMED_COLORS[cname], label=f"Group {cname}",
                       edgecolors="white" if "overlap" not in p["trap_kinds"] else "none", linewidths=0.5, alpha=0.9)
        ax.set_xlim(0, 100)
        ax.set_ylim(0, 100)
        ax.set_xlabel(p["xlabel"])
        ax.set_ylabel(p["ylabel"])
        if len(p["group_colors"]) > 1:
            ax.legend(fontsize=9, loc="upper left", bbox_to_anchor=(1.0, 1.0), frameon=False)
        if p["grid"]:
            ax.grid(alpha=0.3)
        fig.tight_layout()
        fig.canvas.draw()
        drawn = []
        for coll in ax.collections:
            col = "#%02x%02x%02x" % tuple(int(c * 255) for c in coll.get_facecolor()[0][:3])
            cname = next(k for k, v in NAMED_COLORS.items() if v == col)
            for x, y in coll.get_offsets():
                px, py = ax.transData.transform((x, y))
                drawn.append({"x": rround(x, 3), "y": rround(y, 3), "px": rround(px, 2),
                              "py": rround(fig.bbox.height - py, 2), "color": cname})
        dmin = min((math.hypot(a["px"] - b["px"], a["py"] - b["py"]) for i, a in enumerate(drawn)
                    for b in drawn[i + 1:]), default=999)
        radius_px = math.sqrt(p["marker_size"]) / 2 * 100 / 72
        trace = {"points": drawn, "min_center_dist_px": rround(dmin, 2), "marker_radius_px": rround(radius_px, 2),
                 "px_per_unit_x": rround(ax.transData.transform((1, 0))[0] - ax.transData.transform((0, 0))[0], 4)}
        save(fig, path)
        return trace

    def pick_qtype(self, p, rng):
        if p["trap_kinds"]:
            return rng.choice(["count_points", "count_points", "count_region"])
        return rng.choice(self.qtypes)

    def ask(self, p, trace, rng, qtype):
        pts = p["points"]
        if trace["min_center_dist_px"] < 1.0 * trace["marker_radius_px"]:
            raise Reject("two points nearly coincide")
        if qtype == "count_points":
            return Question(qtype, "How many points are shown in the scatter plot?", len(pts), "int")
        if qtype == "count_region":
            for _ in range(40):
                t = rng.choice(range(20, 85, 5))
                if all(abs(x - t) * trace["px_per_unit_x"] > 5 for x, _, _ in pts):
                    break
            else:
                raise Reject("no clean cut")
            return Question(qtype, f"How many points have an x value greater than {t}?",
                            sum(x > t for x, _, _ in pts), "int", {}, None, {"t": t})
        if qtype == "count_group":
            if len(p["group_colors"]) < 2:
                raise Reject("single group")
            g = rng.randrange(2)
            c = p["group_colors"][g]
            return Question(qtype, f"How many {c} points are there?", sum(k == g for *_, k in pts), "int", {}, None,
                            {"c": c})
        if qtype == "correlation":
            n = len(pts)
            mx, my = sum(x for x, _, _ in pts) / n, sum(y for _, y, _ in pts) / n
            sxy = sum((x - mx) * (y - my) for x, y, _ in pts)
            sxx = sum((x - mx) ** 2 for x, _, _ in pts)
            syy = sum((y - my) ** 2 for _, y, _ in pts)
            r = sxy / math.sqrt(sxx * syy)
            if abs(r) < 0.5 or (r > 0) != (p["slope"] > 0):
                raise Reject("relationship not clear")
            return Question(qtype, "Do the points show a positive or a negative relationship between x and y?",
                            "positive" if p["slope"] > 0 else "negative", "label", {}, ["positive", "negative"])
        raise ValueError(qtype)

    def solve(self, trace, qtype, q):
        pts = trace["points"]
        if qtype == "count_points":
            return len(pts)
        if qtype == "count_region":
            return sum(pt["x"] > q["t"] for pt in pts)
        if qtype == "count_group":
            return sum(pt["color"] == q["c"] for pt in pts)
        if qtype == "correlation":
            n = len(pts)
            mx = sum(pt["x"] for pt in pts) / n
            my = sum(pt["y"] for pt in pts) / n
            cov = sum((pt["x"] - mx) * (pt["y"] - my) for pt in pts)
            return "positive" if cov > 0 else "negative"
        raise ValueError(qtype)
