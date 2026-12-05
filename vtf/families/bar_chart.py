"""Bar charts: extremes, value reading, differences, ratios, thresholds."""
from __future__ import annotations

import random

from ..core import Family, Question, Reject, rround  # noqa: F401
from ..render_utils import DOMAINS, NAMED_COLORS, new_fig, save, to_px

MIN_PX_GAP = 3.0  # a fair extreme question needs the two longest bars to differ by >= 3 px


class BarChart(Family):
    name = "bar_chart"
    description = "Vertical or horizontal bar charts with known values."
    qtypes = ("argmax", "argmin", "value_of", "diff", "ratio", "count_above", "compare")
    sweeps = {"gap_pct": [30, 15, 8, 4, 2, 1]}

    def sample(self, rng, difficulty, trap, overrides=None):
        o = overrides or {}
        n = {"easy": rng.randint(4, 5), "medium": rng.randint(6, 8), "hard": rng.randint(9, 12)}[difficulty]
        trap_kinds = []
        if trap:
            trap_kinds = rng.sample(["near_equal", "truncated_axis", "legend_only", "many_bars"], k=rng.choice([1, 2]))
            if "truncated_axis" in trap_kinds and "near_equal" in trap_kinds:
                trap_kinds.remove("truncated_axis")
        if "gap_pct" in o and "near_equal" not in trap_kinds:
            trap_kinds.append("near_equal")
        if "many_bars" in trap_kinds and "legend_only" in trap_kinds:
            trap_kinds.remove("many_bars")
        if "many_bars" in trap_kinds:
            n = rng.randint(14, 18)
        n = o.get("n", n)
        title, unit, pool = rng.choice([d for d in DOMAINS if len(d[2]) >= n])
        cats = rng.sample(pool, n)
        scale = rng.choice([1, 1, 10, 100])
        base = [rng.randint(15, 95) for _ in range(n)]
        if "near_equal" in trap_kinds:
            gap = o.get("gap_pct", rng.choice([2, 3, 4])) / 100.0
            top = rng.randint(70, 95)
            i, j = rng.sample(range(n), 2)
            base = [rng.randint(15, int(top * (1 - gap)) - 8) for _ in range(n)]
            base[i] = top
            base[j] = top * (1 - gap)
        values = [rround(v * scale, 1 if scale == 1 and "near_equal" in trap_kinds else 0) for v in base]
        horizontal = difficulty == "hard" and rng.random() < 0.5 or "many_bars" in trap_kinds and rng.random() < 0.5
        value_labels = difficulty == "easy" and "near_equal" not in trap_kinds or (difficulty == "medium" and rng.random() < 0.3)
        colors = (
            [rng.choice(list(NAMED_COLORS.values()))] * n
            if rng.random() < 0.5 and "legend_only" not in trap_kinds
            else [list(NAMED_COLORS.values())[k % 12] for k in rng.sample(range(12), min(n, 12))] + [
                list(NAMED_COLORS.values())[k % 12] for k in range(max(0, n - 12))]
        )
        vmax = max(values)
        sv = sorted(values)
        if any(b - a < 0.025 * vmax for a, b in zip(sv, sv[1:])) and "near_equal" not in trap_kinds:
            raise Reject("tied values")
        if "legend_only" in trap_kinds and n > 12:
            raise Reject("legend needs unique colours")
        ymin = 0.0
        if "truncated_axis" in trap_kinds:
            ymin = rround(min(values) * rng.uniform(0.55, 0.85), 0)
        return {
            "title": title, "unit": unit, "categories": cats, "values": values, "colors": colors,
            "horizontal": horizontal, "value_labels": value_labels, "ymin": ymin, "ymax": rround(vmax * 1.12, 0),
            "grid": rng.random() < 0.6, "trap_kinds": trap_kinds, "difficulty": difficulty,
        }

    def render(self, p, path):
        fig, ax = new_fig()
        x = list(range(len(p["categories"])))
        if p["horizontal"]:
            bars = ax.barh(x, [v - p["ymin"] for v in p["values"]], left=p["ymin"], color=p["colors"], height=0.65)
            ax.set_xlim(p["ymin"], p["ymax"])
            ax.set_xlabel(p["unit"])
            ax.invert_yaxis()
        else:
            bars = ax.bar(x, [v - p["ymin"] for v in p["values"]], bottom=p["ymin"], color=p["colors"], width=0.65)
            ax.set_ylim(p["ymin"], p["ymax"])
            ax.set_ylabel(p["unit"])
        legend_only = "legend_only" in p["trap_kinds"]
        tick_setter = ax.set_yticks if p["horizontal"] else ax.set_xticks
        if legend_only:
            tick_setter([])
            ax.legend(bars, p["categories"], fontsize=8, loc="upper left", bbox_to_anchor=(1.01, 1.0), frameon=False)
        else:
            rot = 45 if (len(x) > 8 and not p["horizontal"]) else 0
            tick_setter(x, p["categories"], rotation=rot, ha="right" if rot else "center", fontsize=9)
        if p["value_labels"]:
            ax.bar_label(bars, labels=[f"{v:g}" for v in p["values"]], fontsize=8, padding=2)
        if p["grid"]:
            ax.grid(axis="x" if p["horizontal"] else "y", alpha=0.3)
            ax.set_axisbelow(True)
        ax.set_title(p["title"])
        fig.tight_layout()
        # ---- trace: read everything back from the drawn objects ----
        fig.canvas.draw()
        labels = [t.get_text() for t in (ax.get_yticklabels() if p["horizontal"] else ax.get_xticklabels())]
        if legend_only:
            labels = [t.get_text() for t in ax.get_legend().get_texts()]
        drawn = []
        for k, r in enumerate(bars.patches):
            if p["horizontal"]:
                val = r.get_x() + r.get_width()
                end_px = to_px(fig, ax, val, 0)[0]
            else:
                val = r.get_y() + r.get_height()
                end_px = -to_px(fig, ax, 0, val)[1]
            drawn.append({"label": labels[k], "value": rround(val, 3), "end_px": rround(end_px, 2),
                          "color": "#%02x%02x%02x" % tuple(int(c * 255) for c in r.get_facecolor()[:3])})
        ends = sorted(b["end_px"] for b in drawn)
        trace = {
            "bars": drawn,
            "top_gap_px": rround(ends[-1] - ends[-2], 2),
            "bottom_gap_px": rround(ends[1] - ends[0], 2),
            "axis_min": rround(ax.get_xlim()[0] if p["horizontal"] else ax.get_ylim()[0], 3),
            "px_per_unit": rround(abs(to_px(fig, ax, 1, 1)[0 if p["horizontal"] else 1]
                                      - to_px(fig, ax, 0, 0)[0 if p["horizontal"] else 1]), 4),
        }
        save(fig, path)
        return trace

    # ------------------------------------------------------------------ questions
    def pick_qtype(self, p, rng):
        t = p["trap_kinds"]
        if "near_equal" in t:
            return "argmax"
        if "truncated_axis" in t:
            return rng.choice(["ratio", "compare"])
        return rng.choice(self.qtypes)

    def ask(self, p, trace, rng, qtype):
        cats, vals = p["categories"], p["values"]
        span = p["ymax"] - p["ymin"]
        by = dict(zip(cats, vals))
        order = sorted(cats, key=lambda c: by[c])
        if qtype == "argmax":
            if trace["top_gap_px"] < MIN_PX_GAP:
                raise Reject("top bars not separable")
            t = rng.choice(["Which category has the highest value in the chart?",
                            "Which bar is the longest?", f"Which category has the largest {p['unit'].split(' (')[0].lower()}?"])
            return Question(qtype, t, order[-1], "label", {}, list(cats))
        if qtype == "argmin":
            if trace["bottom_gap_px"] < MIN_PX_GAP:
                raise Reject("bottom bars not separable")
            return Question(qtype, "Which category has the lowest value in the chart?", order[0], "label", {}, list(cats))
        if qtype == "value_of":
            c = rng.choice(cats)
            tol = {"abs": 0.5} if p["value_labels"] else {"abs": max(0.04 * span, 0.6)}
            return Question(qtype, f"What is the value for {c}? Answer with a number.", by[c], "number", tol, None, {"a": c})
        if qtype == "diff":
            a, b = rng.sample(cats, 2)
            if by[a] < by[b]:
                a, b = b, a
            if by[a] - by[b] < 0.1 * span:
                raise Reject("difference too small to read")
            tol = {"abs": 1.0} if p["value_labels"] else {"abs": max(0.06 * span, 1.0)}
            return Question(qtype, f"By how much does {a} exceed {b}? Answer with a number.",
                            rround(by[a] - by[b], 2), "number", tol, None, {"a": a, "b": b})
        if qtype == "ratio":
            a, b = rng.sample(cats, 2)
            if by[a] < by[b]:
                a, b = b, a
            if by[b] <= 0 or by[a] / by[b] > 6:
                raise Reject("ratio unreadable")
            return Question(qtype, f"How many times larger is the value of {a} than the value of {b}? "
                            "Answer with a number rounded to one decimal.", float(by[a] / by[b]), "number",
                            {"rel": 0.12}, None, {"a": a, "b": b})
        if qtype == "count_above":
            lo, hi = p["ymin"] + 0.1 * span, p["ymin"] + 0.85 * span
            for _ in range(30):
                step = 10 ** max(0, len(str(int(span))) - 2)
                thr = round(rng.uniform(lo, hi) / step) * step
                if all(abs(v - thr) > 0.05 * span for v in vals):
                    break
            else:
                raise Reject("no clean threshold")
            return Question(qtype, f"How many categories have a value greater than {thr:g}?",
                            sum(v > thr for v in vals), "int", {}, None, {"thr": thr})
        if qtype == "compare":
            a, b = rng.sample(cats, 2)
            to_gap = by[a] - by[b]
            if abs(to_gap) * trace["px_per_unit"] < MIN_PX_GAP:
                raise Reject("compare too close")
            return Question(qtype, f"Is the value of {a} greater than the value of {b}? Answer yes or no.",
                            "yes" if to_gap > 0 else "no", "label", {}, ["yes", "no"], {"a": a, "b": b})
        raise ValueError(qtype)

    def solve(self, trace, qtype, q):
        by = {b["label"]: b["value"] for b in trace["bars"]}
        if qtype == "argmax":
            return max(by, key=by.get)
        if qtype == "argmin":
            return min(by, key=by.get)
        if qtype == "value_of":
            return by[q["a"]]
        if qtype == "diff":
            return by[q["a"]] - by[q["b"]]
        if qtype == "ratio":
            return by[q["a"]] / by[q["b"]]
        if qtype == "count_above":
            return sum(v > q["thr"] for v in by.values())
        if qtype == "compare":
            return "yes" if by[q["a"]] > by[q["b"]] else "no"
        raise ValueError(qtype)
