"""Scorecard and static HTML dashboard from cached responses."""
from __future__ import annotations

import base64
import glob
import html
import io
import json
import math
import os
from collections import Counter, defaultdict

from PIL import Image

from .factory import load_tasks


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - m) / d), min(1.0, (c + m) / d)


def failure_kind(task, rec) -> str:
    if rec["correct"]:
        return "correct"
    resp = (rec["response"] or "").lower()
    if not resp.strip():
        return "empty_response"
    if rec["parsed"] is None:
        if any(w in resp for w in ("cannot", "can't", "unable", "not possible", "not clear")):
            return "refusal_or_unsure"
        return "unparseable"
    at = task.answer_type
    if at in ("int", "number"):
        gv, pv = float(task.answer), float(rec["parsed"])
        if at == "int" and abs(pv - gv) == 1:
            return "off_by_one"
        allowed = max(task.tolerance.get("abs", 0), task.tolerance.get("rel", 0) * abs(gv), 1)
        return "near_miss" if abs(pv - gv) <= 3 * allowed else "large_numeric_error"
    if at == "time":
        h, m = map(int, str(task.answer).split(":"))
        ph, pm = map(int, str(rec["parsed"]).split(":"))
        if pm == m or abs(pm - m) <= 2:
            return "hour_hand_misread"
        if ph == h or (h - ph) % 12 in (1, 11):
            return "minute_hand_misread"
        return "hands_swapped_or_other"
    if at == "label":
        if task.choices and rec["parsed"] not in task.choices:
            return "answer_not_in_choices"
        return "wrong_choice"
    if at == "text":
        g, p = str(task.answer).upper(), str(rec["parsed"]).upper()
        if len(g) == len(p):
            diffs = [(a, b) for a, b in zip(g, p) if a != b]
            conf = set("0O1IL5S8B2Z")
            if diffs and all(a in conf and b in conf for a, b in diffs):
                return "lookalike_characters"
            return "wrong_characters"
        return "missing_or_extra_characters"
    return "wrong"


def load_responses(run_dir: str) -> dict:
    out = {}
    for path in sorted(glob.glob(os.path.join(run_dir, "responses", "*.jsonl"))):
        recs = {}
        with open(path) as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    if not r.get("error"):
                        recs[r["task_id"]] = r
        if recs:
            name = next(iter(recs.values()))["model"]
            out[name] = recs
    return out


def aggregate(run_dir: str) -> dict:
    tasks = {t.task_id: t for t in load_tasks(run_dir)}
    resp = load_responses(run_dir)
    models = {}
    for name, recs in resp.items():
        groups = defaultdict(lambda: [0, 0])
        kinds = Counter()
        tag_stats = defaultdict(lambda: [0, 0])
        for tid, r in recs.items():
            t = tasks.get(tid)
            if t is None:
                continue
            keys = ["all", f"family:{t.family}", f"difficulty:{t.difficulty}", f"trap:{'trap' if t.trap else 'clean'}",
                    f"qtype:{t.family}/{t.qtype}", f"family_trap:{t.family}|{'trap' if t.trap else 'clean'}"]
            for k in keys:
                groups[k][0] += int(r["correct"])
                groups[k][1] += 1
            for tag in t.tags:
                tag_stats[f"{t.family}:{tag}"][0] += int(r["correct"])
                tag_stats[f"{t.family}:{tag}"][1] += 1
            kinds[failure_kind(t, r)] += 1
        first = next(iter(recs.values()))
        lat = [r["latency_s"] for r in recs.values()]
        toks_in = [r["usage"].get("input_tokens") or 0 for r in recs.values()]
        toks_out = [r["usage"].get("output_tokens") or 0 for r in recs.values()]
        models[name] = {
            "simulated": first.get("simulated", False), "is_mock": first.get("is_mock", False),
            "groups": {k: {"correct": c, "n": n, "acc": round(c / n, 4), "ci95": [round(x, 4) for x in wilson(c, n)]}
                       for k, (c, n) in groups.items()},
            "trap_kinds": {k: {"correct": c, "n": n, "acc": round(c / n, 4)} for k, (c, n) in tag_stats.items()},
            "failure_kinds": dict(kinds),
            "parse_modes": dict(Counter(r["parse_mode"] for r in recs.values())),
            "latency_median_s": sorted(lat)[len(lat) // 2] if lat else None,
            "tokens": {"input": sum(toks_in), "output": sum(toks_out)},
        }
    return {"tasks": tasks, "responses": resp, "models": models}


def thumb_b64(path: str, width: int = 300) -> str:
    im = Image.open(path).convert("RGB")
    im.thumbnail((width, width))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=80)
    return base64.b64encode(buf.getvalue()).decode()


def color_for(acc: float) -> str:
    # red (0) -> amber (0.5) -> green (1)
    if acc < 0.5:
        r, g = 220, int(60 + 300 * acc)
    else:
        r, g = int(220 - 360 * (acc - 0.5)), 180
    return f"rgb({max(r, 40)},{min(g, 190)},90)"


def write_reports(run_dir: str, log=print) -> dict:
    agg = aggregate(run_dir)
    tasks, resp, models = agg["tasks"], agg["responses"], agg["models"]
    families = sorted({t.family for t in tasks.values()})
    manifest = json.load(open(os.path.join(run_dir, "manifest.json")))
    vpath = os.path.join(run_dir, "validation_report.json")
    validation = json.load(open(vpath)) if os.path.exists(vpath) else None
    sweeps = {}
    for sp in glob.glob(os.path.join(run_dir, "sweeps", "*", "sweep.json")):
        s = json.load(open(sp))
        sweeps[f"{s['family']}:{s['knob']}"] = s
    score = {"manifest": manifest, "validation_passed": validation["passed"] if validation else None,
             "models": models, "sweeps": sweeps}
    with open(os.path.join(run_dir, "scorecard.json"), "w") as f:
        json.dump(score, f, indent=2)
    with open(os.path.join(run_dir, "scorecard.md"), "w") as f:
        f.write(scorecard_md(models, families))
    with open(os.path.join(run_dir, "dashboard.html"), "w") as f:
        f.write(dashboard_html(run_dir, tasks, resp, models, families, manifest, validation, sweeps))
    log(f"  wrote scorecard.json, scorecard.md, dashboard.html in {run_dir}")
    return score


def _label(name, m):
    return name + (" (SIMULATED)" if m["simulated"] else " (mock)" if m["is_mock"] else "")


def scorecard_md(models: dict, families: list) -> str:
    if not models:
        return "# Scorecard\n\nNo model responses yet. Run `vtf evaluate`.\n"
    lines = ["# Scorecard", "", "Accuracy with 95% Wilson interval. Mock and simulated rows test the pipeline; "
             "they are not model results.", "", "| Model | Overall | Clean | Trap | Easy | Medium | Hard |",
             "|---|---|---|---|---|---|---|"]
    for name, m in models.items():
        g = m["groups"]

        def a(k):
            return f"{g[k]['acc'] * 100:.1f}%" if k in g else "-"
        o = g["all"]
        lines.append(f"| {_label(name, m)} | {o['acc'] * 100:.1f}% [{o['ci95'][0] * 100:.0f}-{o['ci95'][1] * 100:.0f}] "
                     f"| {a('trap:clean')} | {a('trap:trap')} | {a('difficulty:easy')} | {a('difficulty:medium')} "
                     f"| {a('difficulty:hard')} |")
    lines += ["", "## By family", "", "| Model | " + " | ".join(families) + " |", "|---" * (len(families) + 1) + "|"]
    for name, m in models.items():
        g = m["groups"]
        lines.append(f"| {_label(name, m)} | " + " | ".join(
            f"{g[f'family:{f}']['acc'] * 100:.0f}%" if f"family:{f}" in g else "-" for f in families) + " |")
    lines += ["", "## Failure kinds", ""]
    for name, m in models.items():
        fk = {k: v for k, v in m["failure_kinds"].items() if k != "correct"}
        lines.append(f"- **{_label(name, m)}**: " + (", ".join(f"{k} {v}" for k, v in sorted(fk.items(), key=lambda x: -x[1])) or "none"))
    return "\n".join(lines) + "\n"


CSS = """
body{font-family:Inter,Segoe UI,Arial,sans-serif;margin:0;background:#f6f7f9;color:#1d2330}
header{background:#132238;color:#fff;padding:28px 40px}header h1{margin:0 0 6px;font-size:26px}
header p{margin:0;color:#c9d3e3}main{padding:24px 40px;max-width:1300px}
section{background:#fff;border-radius:10px;padding:20px 24px;margin-bottom:22px;box-shadow:0 1px 3px rgba(0,0,0,.08)}
h2{font-size:19px;margin:0 0 12px}table{border-collapse:collapse;font-size:14px;width:100%}
th,td{padding:7px 9px;border-bottom:1px solid #e6e8ec;text-align:left}th{background:#f0f2f5;font-weight:600}
td.c{text-align:center;color:#fff;font-weight:600}.badge{display:inline-block;padding:3px 10px;border-radius:12px;
font-size:13px;font-weight:600}.ok{background:#d8f3dc;color:#1b5e20}.bad{background:#fde2e1;color:#8a1c1c}
.warn{background:#fff4d6;color:#7a5200;padding:10px 14px;border-radius:8px;margin-bottom:14px;font-size:14px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px}
.card{border:1px solid #e3e6eb;border-radius:8px;overflow:hidden;background:#fff;font-size:13px}
.card img{width:100%;display:block;border-bottom:1px solid #eee}.card div{padding:8px 10px}
.muted{color:#6b7380}.tag{display:inline-block;background:#eef1f6;border-radius:4px;padding:1px 6px;margin:2px 2px 0 0;font-size:12px}
.kpi{display:flex;gap:16px;flex-wrap:wrap}.kpi div{background:#f0f4fa;border-radius:8px;padding:12px 16px;min-width:150px}
.kpi b{display:block;font-size:22px}code{background:#f0f2f5;padding:1px 4px;border-radius:3px}
"""


def dashboard_html(run_dir, tasks, resp, models, families, manifest, validation, sweeps) -> str:
    e = html.escape
    out = [f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>Visual Task Factory results</title>"
           f"<meta name='viewport' content='width=device-width,initial-scale=1'><style>{CSS}</style></head><body>"]
    out.append("<header><h1>Visual Task Factory: results dashboard</h1>"
               f"<p>{manifest['n_tasks']} tasks, {len(manifest['families'])} task families, seed {manifest['seed']}, "
               f"{manifest['trap_tasks']} trap tasks. Every answer is computed from the parameters that drew the image.</p></header><main>")
    # KPIs + validation
    vbadge = ("<span class='badge ok'>PASSED</span>" if validation and validation["passed"] else
              "<span class='badge bad'>FAILED</span>" if validation else "<span class='badge bad'>not run</span>")
    out.append("<section><h2>Dataset and validation</h2><div class='kpi'>")
    out.append(f"<div>Tasks<b>{manifest['n_tasks']}</b></div><div>Families<b>{len(manifest['families'])}</b></div>"
               f"<div>Question types<b>{len(manifest['by_qtype'])}</b></div><div>Trap tasks<b>{manifest['trap_tasks']}</b></div>")
    if validation:
        c = validation["checks"]
        out.append(f"<div>Validation<b>{vbadge}</b></div><div>Checker probes<b>{c.get('V3_positive_checked', 0) + c.get('V3_negative_checked', 0)}</b></div>"
                   f"<div>Majority-guess baseline<b>{validation['majority_guess_accuracy_overall'] * 100:.1f}%</b></div>")
    out.append("</div>")
    if validation:
        out.append("<p class='muted'>V1 answer key equals the answer recomputed from the drawn image; V2 rebuild from seed "
                   "is byte-identical; V3 the checker accepts correct phrasings and rejects near misses; V4 legibility guards; "
                   "V5 no duplicates. Full detail: <code>validation_report.md</code>.</p><table><tr><th>Check</th><th>Checked</th><th>Failures</th></tr>")
        for k, label in [("V1_checked", "V1 trace agreement"), ("V2_checked", "V2 determinism"),
                         ("V3_positive_checked", "V3 correct phrasings accepted"),
                         ("V3_negative_checked", "V3 wrong answers rejected")]:
            fkey = {"V1_checked": "V1_trace_agreement", "V2_checked": "V2_determinism",
                    "V3_positive_checked": "V3_false_reject", "V3_negative_checked": "V3_false_accept"}[k]
            out.append(f"<tr><td>{label}</td><td>{c.get(k, 0)}</td><td>{validation['failures'].get(fkey, 0)}</td></tr>")
        out.append("</table>")
    out.append("</section>")
    # leaderboard
    out.append("<section><h2>Leaderboard</h2>")
    if any(m["simulated"] or m["is_mock"] for m in models.values()):
        out.append("<div class='warn'>Rows marked <b>SIMULATED</b> or <b>mock</b> come from offline test models that "
                   "read the answer key. They show how the pipeline and the dashboard work. They are not results of "
                   "any real AI model.</div>")
    if not models:
        out.append("<p>No responses yet. Run <code>python -m vtf evaluate</code>.</p>")
    else:
        out.append("<table><tr><th>Model</th><th>Overall (95% CI)</th><th>Clean</th><th>Trap</th><th>Trap penalty</th>"
                   "<th>Easy</th><th>Medium</th><th>Hard</th><th>Median latency</th></tr>")
        for name, m in sorted(models.items(), key=lambda kv: -kv[1]["groups"]["all"]["acc"]):
            g = m["groups"]
            a = lambda k: g[k]["acc"] if k in g else None  # noqa: E731
            fmt = lambda v: f"{v * 100:.1f}%" if v is not None else "-"  # noqa: E731
            pen = (a("trap:clean") - a("trap:trap")) if a("trap:clean") is not None and a("trap:trap") is not None else None
            o = g["all"]
            out.append(f"<tr><td><b>{e(_label(name, m))}</b></td><td>{fmt(o['acc'])} "
                       f"<span class='muted'>[{o['ci95'][0] * 100:.0f}-{o['ci95'][1] * 100:.0f}]</span></td>"
                       f"<td>{fmt(a('trap:clean'))}</td><td>{fmt(a('trap:trap'))}</td>"
                       f"<td>{'-' if pen is None else f'{pen * 100:+.1f} pts'}</td><td>{fmt(a('difficulty:easy'))}</td>"
                       f"<td>{fmt(a('difficulty:medium'))}</td><td>{fmt(a('difficulty:hard'))}</td>"
                       f"<td>{m['latency_median_s']}s</td></tr>")
        out.append("</table></section>")
        # heatmap
        out.append("<section><h2>Where each model succeeds or struggles</h2><table><tr><th>Model</th>" +
                   "".join(f"<th>{e(f)}</th>" for f in families) + "</tr>")
        for name, m in models.items():
            out.append(f"<tr><td>{e(_label(name, m))}</td>")
            for f in families:
                gk = m["groups"].get(f"family:{f}")
                out.append(f"<td class='c' style='background:{color_for(gk['acc'])}'>{gk['acc'] * 100:.0f}%</td>"
                           if gk else "<td>-</td>")
            out.append("</tr>")
        out.append("</table><p class='muted'>Cell = accuracy on that task family. Clean versus trap per family is in "
                   "<code>scorecard.json</code>.</p></section>")
        # trap kinds
        out.append("<section><h2>Trap analysis: which visual tricks hurt</h2><table><tr><th>Family: trap kind</th>" +
                   "".join(f"<th>{e(_label(n, m))}</th>" for n, m in models.items()) + "</tr>")
        allk = sorted({k for m in models.values() for k in m["trap_kinds"]})
        for k in allk:
            out.append(f"<tr><td>{e(k)}</td>" + "".join(
                f"<td class='c' style='background:{color_for(m['trap_kinds'][k]['acc'])}'>{m['trap_kinds'][k]['acc'] * 100:.0f}% "
                f"<span style='font-weight:400'>(n={m['trap_kinds'][k]['n']})</span></td>" if k in m["trap_kinds"] else "<td>-</td>"
                for m in models.values()) + "</tr>")
        out.append("</table></section>")
        # failure kinds
        out.append("<section><h2>Failure kinds</h2><table><tr><th>Model</th><th>Failure kinds (count)</th><th>Parse modes</th></tr>")
        for name, m in models.items():
            fk = sorted(((k, v) for k, v in m["failure_kinds"].items() if k != "correct"), key=lambda x: -x[1])
            out.append(f"<tr><td>{e(_label(name, m))}</td><td>{', '.join(f'{e(k)} {v}' for k, v in fk) or 'none'}</td>"
                       f"<td>{', '.join(f'{e(k)} {v}' for k, v in m['parse_modes'].items())}</td></tr>")
        out.append("</table></section>")
    # sweeps
    if sweeps:
        out.append("<section><h2>Breaking-point sweeps</h2><p class='muted'>One knob changes, everything else is held "
                   "constant. The curve shows where perception fails.</p>")
        for key, s in sweeps.items():
            out.append(f"<h3 style='font-size:15px'>{e(s['family'])}: {e(s['knob'])}</h3>" + sweep_svg(s))
        out.append("</section>")
    # failure gallery
    out.append("<section><h2>Failure gallery</h2><div class='grid'>")
    shown = 0
    for name, recs in resp.items():
        per_fam = Counter()
        for tid, r in recs.items():
            if r["correct"] or shown >= 36 or per_fam[tasks[tid].family] >= 2:
                continue
            t = tasks[tid]
            per_fam[t.family] += 1
            shown += 1
            out.append(card(run_dir, t, f"<b>{e(_label(name, models[name]))}</b> answered <b>{e(str(r['parsed']))}</b> "
                            f"<span class='muted'>({e(failure_kind(t, r))})</span>"))
    if shown == 0:
        out.append("<p>No failures to show.</p>")
    out.append("</div></section>")
    # sample tasks
    out.append("<section><h2>Sample tasks (one per family and difficulty)</h2><div class='grid'>")
    seen = set()
    for t in tasks.values():
        key = (t.family, t.difficulty, t.trap)
        if key in seen or (t.trap and (t.family, "trap") in seen):
            continue
        seen.add(key)
        if t.trap:
            seen.add((t.family, "trap"))
        out.append(card(run_dir, t, ""))
    out.append("</div></section></main></body></html>")
    return "".join(out)


def card(run_dir, t, extra) -> str:
    e = html.escape
    tags = "".join(f"<span class='tag'>{e(x)}</span>" for x in [t.family, t.difficulty] + (["trap"] if t.trap else []) + t.tags)
    tol = f" <span class='muted'>(tolerance {e(json.dumps(t.tolerance))})</span>" if t.tolerance else ""
    return (f"<div class='card'><img alt='{e(t.task_id)}' src='data:image/jpeg;base64,{thumb_b64(os.path.join(run_dir, t.image))}'>"
            f"<div><span class='muted'>{e(t.task_id)}</span><br>{e(t.question)}<br>Answer key: <b>{e(str(t.answer))}</b>{tol}"
            f"<br>{extra}<br>{tags}</div></div>")


def sweep_svg(s: dict) -> str:
    w, h, pad, legend_w = 720, 240, 44, 190
    plot_r = w - legend_w
    xs = s["values"]
    series = s["results"]  # model -> list of acc
    cols = ["#1f77b4", "#d62728", "#2ca02c", "#9467bd", "#ff7f0e"]
    parts = [f"<svg viewBox='0 0 {w} {h}' width='100%' style='max-width:{w}px' role='img' aria-label='breaking-point sweep'>"
             f"<rect width='{w}' height='{h}' fill='white'/>"]
    for k in range(5):
        y = pad + (h - 2 * pad) * k / 4
        parts.append(f"<line x1='{pad}' x2='{plot_r}' y1='{y}' y2='{y}' stroke='#eee'/>"
                     f"<text x='{pad - 6}' y='{y + 4}' font-size='11' text-anchor='end'>{100 - 25 * k}%</text>")
    n = len(xs)
    xpos = lambda i: pad + (plot_r - pad) * i / max(1, n - 1)
    for i, v in enumerate(xs):
        parts.append(f"<text x='{xpos(i)}' y='{h - pad + 16}' font-size='11' text-anchor='middle'>{v}</text>")
    for j, (mname, accs) in enumerate(series.items()):
        c = cols[j % len(cols)]
        pts = " ".join(f"{xpos(i)},{pad + (h - 2 * pad) * (1 - a)}" for i, a in enumerate(accs))
        parts.append(f"<polyline points='{pts}' fill='none' stroke='{c}' stroke-width='2'/>")
        for i, a in enumerate(accs):
            parts.append(f"<circle cx='{xpos(i)}' cy='{pad + (h - 2 * pad) * (1 - a)}' r='3' fill='{c}'>"
                         f"<title>{html.escape(mname)}: {xs[i]} -> {a:.0%}</title></circle>")
        ly = pad + 18 * j
        parts.append(f"<line x1='{plot_r + 16}' x2='{plot_r + 34}' y1='{ly - 4}' y2='{ly - 4}' stroke='{c}' stroke-width='3'/>"
                     f"<text x='{plot_r + 40}' y='{ly}' font-size='12'>{html.escape(mname)}</text>")
    parts.append(f"<text x='{(pad + plot_r) / 2}' y='{h - 6}' font-size='12' text-anchor='middle'>{html.escape(s['knob'])}</text></svg>")
    return "".join(parts)
