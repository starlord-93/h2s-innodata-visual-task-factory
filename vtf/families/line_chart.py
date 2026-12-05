"""Line charts: peaks, point reading, trends, step counting, comparing series."""
from __future__ import annotations

from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter

from ..core import Family, Question, Reject, rround
from ..render_utils import CONFUSABLE, MONTHS, NAMED_COLORS, new_fig, save

MIN_PX = 4.0
SERIES_NAMES = ["Online", "Retail", "Wholesale", "Store A", "Store B", "Store C", "Alpha", "Beta", "Gamma",
                "North", "South", "Export", "Domestic"]


class LineChart(Family):
    name = "line_chart"
    description = "One to three series over months or years, with optional log or dual axes."
    qtypes = ("peak_x", "value_at", "compare_at", "trend", "count_increases")

    def sample(self, rng, difficulty, trap, overrides=None):
        n_series = {"easy": 1, "medium": rng.randint(1, 2), "hard": rng.randint(2, 3)}[difficulty]
        if rng.random() < 0.6:
            xs = MONTHS[:]
        else:
            start = rng.randint(2008, 2014)
            xs = [str(y) for y in range(start, start + rng.randint(8, 12))]
        trap_kinds = []
        if trap:
            trap_kinds = [rng.choice(["log_scale", "dual_axis", "similar_colors"])]
            if trap_kinds[0] in ("dual_axis", "similar_colors"):
                n_series = 2
        names = rng.sample(SERIES_NAMES, n_series)
        series = []
        for k in range(n_series):
            if "log_scale" in trap_kinds:
                v = rng.uniform(5, 50)
                vals = []
                for _ in xs:
                    vals.append(rround(v, 1))
                    v *= rng.choice([rng.uniform(1.15, 2.2), rng.uniform(0.5, 0.85)])
                    v = max(v, 2)
            else:
                v = rng.uniform(20, 80)
                vals = []
                for _ in xs:
                    vals.append(round(v))
                    v += rng.choice([-1, 1]) * rng.uniform(4, 14)
                    v = min(max(v, 5), 120)
            series.append(vals)
        if "dual_axis" in trap_kinds:
            f = rng.choice([8, 12, 20, 0.1, 0.08])
            series[1] = [rround(x * f * rng.uniform(0.85, 1.15), 1) for x in series[0][::-1]]
        if "similar_colors" in trap_kinds:
            colors = [NAMED_COLORS[c] for c in rng.choice(CONFUSABLE)]
        else:
            colors = [NAMED_COLORS[c] for c in rng.sample(["blue", "red", "green", "purple", "orange", "black"], n_series)]
        return {
            "x": xs, "series_names": names, "series": series, "colors": colors, "trap_kinds": trap_kinds,
            "markers": difficulty != "hard", "grid": rng.random() < 0.7, "title": rng.choice(
                ["Monthly sales", "Active users", "Orders over time", "Shipments", "Average daily output"]),
            "unit": rng.choice(["Units", "Users (k)", "Orders", "Tonnes"]), "difficulty": difficulty,
        }

    def render(self, p, path):
        fig, ax = new_fig()
        x = list(range(len(p["x"])))
        axes = [ax]
        mk = "o" if p["markers"] else None
        dual = "dual_axis" in p["trap_kinds"]
        ax.plot(x, p["series"][0], marker=mk, color=p["colors"][0], label=p["series_names"][0], lw=2, ms=4)
        if dual:
            ax2 = ax.twinx()
            axes.append(ax2)
            ax2.plot(x, p["series"][1], marker=mk, color=p["colors"][1], label=p["series_names"][1], lw=2, ms=4,
                     ls="--")
            ax.set_ylabel(f"{p['series_names'][0]} ({p['unit']})", color=p["colors"][0])
            ax2.set_ylabel(f"{p['series_names'][1]} ({p['unit']})", color=p["colors"][1])
            ax2.spines["right"].set_visible(True)
        else:
            for k in range(1, len(p["series"])):
                ax.plot(x, p["series"][k], marker=mk, color=p["colors"][k], label=p["series_names"][k], lw=2, ms=4)
            ax.set_ylabel(p["unit"])
        if "log_scale" in p["trap_kinds"]:
            ax.set_yscale("log")
            ax.yaxis.set_major_locator(LogLocator(base=10, subs=(1.0, 2.0, 5.0)))
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
            ax.yaxis.set_minor_formatter(NullFormatter())
        ax.set_xticks(x, p["x"], fontsize=9, rotation=45 if len(x) > 10 and not p["x"][0].isalpha() else 0)
        if p["grid"]:
            ax.grid(alpha=0.3)
        if len(p["series"]) > 1:
            handles = [ln for a in axes for ln in a.get_lines()]
            ax.legend(handles, [h.get_label() for h in handles], fontsize=9, loc="upper left",
                      bbox_to_anchor=(0, 1.0), framealpha=0.9)
        ax.set_title(p["title"])
        fig.tight_layout()
        fig.canvas.draw()
        trace_series = []
        for a in axes:
            for ln in a.get_lines():
                ys = [float(y) for y in ln.get_ydata()]
                px = [float(fig.bbox.height - a.transData.transform((xx, yy))[1]) for xx, yy in zip(ln.get_xdata(), ys)]
                trace_series.append({"name": ln.get_label(), "y": [rround(y, 3) for y in ys], "py": [rround(v, 2) for v in px]})
        trace = {"x": [t.get_text() for t in ax.get_xticklabels()], "series": trace_series,
                 "yscale": ax.get_yscale(), "n_axes": len(axes)}
        save(fig, path)
        return trace

    def pick_qtype(self, p, rng):
        if "dual_axis" in p["trap_kinds"] or "similar_colors" in p["trap_kinds"]:
            return "compare_at"
        if "log_scale" in p["trap_kinds"]:
            return rng.choice(["value_at", "count_increases"])
        return rng.choice(self.qtypes)

    def ask(self, p, trace, rng, qtype):
        k = rng.randrange(len(p["series"]))
        name, ys, py = p["series_names"][k], p["series"][k], trace["series"][k]["py"]
        multi = len(p["series"]) > 1
        of = f" for {name}" if multi else ""
        if qtype == "peak_x":
            order = sorted(range(len(ys)), key=lambda i: ys[i])
            if abs(py[order[-1]] - py[order[-2]]) < MIN_PX:
                raise Reject("peak not separable")
            return Question(qtype, f"In which {'month' if p['x'][0].isalpha() else 'year'} is the value{of} highest?",
                            p["x"][order[-1]], "label", {}, list(p["x"]), {"s": name})
        if qtype == "value_at":
            i = rng.randrange(len(ys))
            tol = {"rel": 0.15} if "log_scale" in p["trap_kinds"] else {"abs": max(4.0, 0.06 * (max(ys) - min(ys)))}
            return Question(qtype, f"What is the value{of} at {p['x'][i]}? Answer with a number.", ys[i], "number",
                            tol, None, {"s": name, "x": p["x"][i]})
        if qtype == "compare_at":
            if not multi:
                raise Reject("needs two series")
            j = rng.randrange(len(ys))
            a, b = rng.sample(range(len(p["series"])), 2)
            va, vb = p["series"][a][j], p["series"][b][j]
            if abs(va - vb) < 0.05 * max(va, vb):
                raise Reject("too close")
            if "dual_axis" not in p["trap_kinds"]:
                pa, pb = trace["series"][a]["py"][j], trace["series"][b]["py"][j]
                if abs(pa - pb) < MIN_PX:
                    raise Reject("too close in px")
            win = p["series_names"][a] if va > vb else p["series_names"][b]
            return Question(qtype, f"At {p['x'][j]}, which series has the higher value: "
                            f"{p['series_names'][a]} or {p['series_names'][b]}?", win, "label", {},
                            [p["series_names"][a], p["series_names"][b]],
                            {"x": p["x"][j], "a": p["series_names"][a], "b": p["series_names"][b]})
        if qtype == "trend":
            if abs(py[-1] - py[0]) < 30:
                raise Reject("trend unclear")
            return Question(qtype, f"Is the value{of} higher at the last point ({p['x'][-1]}) than at the first "
                            f"point ({p['x'][0]})? Answer yes or no.", "yes" if ys[-1] > ys[0] else "no", "label", {},
                            ["yes", "no"], {"s": name})
        if qtype == "count_increases":
            steps = [py[i] - py[i + 1] for i in range(len(py) - 1)]  # pixel rise (image y grows downward)
            if any(abs(s) < MIN_PX for s in steps):
                raise Reject("a step is too flat")
            unit = "month" if p["x"][0].isalpha() else "year"
            return Question(qtype, f"In how many {unit}s did the value{of} increase compared with the previous {unit}?",
                            sum(ys[i + 1] > ys[i] for i in range(len(ys) - 1)), "int", {}, None, {"s": name})
        raise ValueError(qtype)

    def solve(self, trace, qtype, q):
        by = {s["name"]: s["y"] for s in trace["series"]}
        xs = trace["x"]
        ys = by.get(q.get("s")) if q.get("s") else None
        if qtype == "peak_x":
            return xs[max(range(len(ys)), key=lambda i: ys[i])]
        if qtype == "value_at":
            return ys[xs.index(q["x"])]
        if qtype == "compare_at":
            j = xs.index(q["x"])
            return q["a"] if by[q["a"]][j] > by[q["b"]][j] else q["b"]
        if qtype == "trend":
            return "yes" if ys[-1] > ys[0] else "no"
        if qtype == "count_increases":
            return sum(b > a for a, b in zip(ys, ys[1:]))
        raise ValueError(qtype)
