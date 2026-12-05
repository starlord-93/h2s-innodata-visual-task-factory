"""Pie charts: largest and smallest share, share reading, comparisons."""
from __future__ import annotations

from ..core import Family, Question, Reject, rround
from ..render_utils import CONFUSABLE, DOMAINS, NAMED_COLORS, new_fig, save


class PieChart(Family):
    name = "pie_chart"
    description = "Pie charts with wedge labels or legend-only labels."
    qtypes = ("largest", "smallest", "percent_of", "compare")

    def sample(self, rng, difficulty, trap, overrides=None):
        n = {"easy": rng.randint(3, 4), "medium": rng.randint(5, 6), "hard": rng.randint(7, 8)}[difficulty]
        trap_kinds = [rng.choice(["near_equal", "similar_colors", "many_slices"])] if trap else []
        if "many_slices" in trap_kinds:
            n = rng.randint(10, 12)
        title, _, pool = rng.choice([d for d in DOMAINS if len(d[2]) >= n])
        cats = rng.sample(pool, n)
        for _ in range(200):
            cuts = sorted(rng.sample(range(1, 100), n - 1))
            vals = [b - a for a, b in zip([0] + cuts, cuts + [100])]
            if min(vals) < 2:
                continue
            sv = sorted(vals)
            if "near_equal" in trap_kinds:
                if 1 <= sv[-1] - sv[-2] <= 2 and len(set(sv[:-1])) == len(sv) - 1:
                    break
            elif all(b - a >= 2 for a, b in zip(sv, sv[1:])) and sv[-1] - sv[-2] >= 4 and sv[1] - sv[0] >= 3:
                break
        else:
            raise Reject("no fair split")
        if "similar_colors" in trap_kinds:
            pair = rng.choice(CONFUSABLE)
            base = [NAMED_COLORS[c] for c in NAMED_COLORS if c not in pair]
            colors = rng.sample(base, n - 2) + [NAMED_COLORS[pair[0]], NAMED_COLORS[pair[1]]]
            # give the confusable pair to the two largest slices
            order = sorted(range(n), key=lambda i: vals[i])
            cl = [None] * n
            cl[order[-1]], cl[order[-2]] = colors[-2], colors[-1]
            rest = iter(colors[:-2])
            colors = [c if c else next(rest) for c in cl]
        else:
            palette = list(NAMED_COLORS.values())
            colors = [palette[i % len(palette)] for i in rng.sample(range(len(palette)), min(n, 12))]
            colors += palette[: n - len(colors)]
        legend = difficulty != "easy" or "similar_colors" in trap_kinds or "many_slices" in trap_kinds
        return {"title": title, "categories": cats, "values": vals, "colors": colors, "legend": legend,
                "show_pct": difficulty == "easy" and not trap_kinds, "start": rng.choice([0, 90, 45, 140]),
                "trap_kinds": trap_kinds, "difficulty": difficulty}

    def render(self, p, path):
        fig, ax = new_fig()
        kw = {"autopct": "%1.0f%%", "pctdistance": 0.75} if p["show_pct"] else {}
        res = ax.pie(p["values"], labels=None if p["legend"] else p["categories"], colors=p["colors"],
                     startangle=p["start"], counterclock=False, wedgeprops={"edgecolor": "white", "linewidth": 1},
                     textprops={"fontsize": 9}, **kw)
        wedges = res[0]
        if p["legend"]:
            ax.legend(wedges, p["categories"], loc="center left", bbox_to_anchor=(1.0, 0.5), fontsize=9, frameon=False)
        ax.set_title(p["title"])
        ax.axis("equal")
        fig.tight_layout()
        fig.canvas.draw()
        labels = [t.get_text() for t in ax.get_legend().get_texts()] if p["legend"] else [t.get_text() for t in res[1]]
        trace = {"wedges": [{"label": labels[i], "pct": rround(abs(w.theta2 - w.theta1) / 3.6, 3),
                             "color": "#%02x%02x%02x" % tuple(int(c * 255) for c in w.get_facecolor()[:3])}
                            for i, w in enumerate(wedges)]}
        save(fig, path)
        return trace

    def pick_qtype(self, p, rng):
        if p["trap_kinds"] and p["trap_kinds"][0] in ("near_equal", "similar_colors"):
            return "largest"
        return rng.choice(self.qtypes)

    def ask(self, p, trace, rng, qtype):
        by = dict(zip(p["categories"], p["values"]))
        order = sorted(by, key=by.get)
        if qtype == "largest":
            return Question(qtype, rng.choice(["Which category has the largest share of the pie?",
                                               "Which slice is the biggest?"]), order[-1], "label", {}, list(p["categories"]))
        if qtype == "smallest":
            return Question(qtype, "Which category has the smallest share of the pie?", order[0], "label", {},
                            list(p["categories"]))
        if qtype == "percent_of":
            c = rng.choice(p["categories"])
            tol = {"abs": 1.0} if p["show_pct"] else {"abs": 4.0}
            return Question(qtype, f"What percentage of the whole does {c} represent? Answer with a number.",
                            by[c], "number", tol, None, {"a": c})
        if qtype == "compare":
            a, b = rng.sample(p["categories"], 2)
            if abs(by[a] - by[b]) < 3:
                raise Reject("too close")
            return Question(qtype, f"Is the {a} slice larger than the {b} slice? Answer yes or no.",
                            "yes" if by[a] > by[b] else "no", "label", {}, ["yes", "no"], {"a": a, "b": b})
        raise ValueError(qtype)

    def solve(self, trace, qtype, q):
        by = {w["label"]: w["pct"] for w in trace["wedges"]}
        if qtype == "largest":
            return max(by, key=by.get)
        if qtype == "smallest":
            return min(by, key=by.get)
        if qtype == "percent_of":
            return by[q["a"]]
        if qtype == "compare":
            return "yes" if by[q["a"]] > by[q["b"]] else "no"
        raise ValueError(qtype)
