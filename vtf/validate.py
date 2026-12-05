"""Validation: evidence that every answer key is correct, reproducible, fair and scored correctly.

Checks (all run on every task):
  V1 trace agreement   The answer is recomputed by ``family.solve`` from the trace (values read back
                       from the rendered figure or image pixels) and must equal the answer key.
  V2 determinism       The task is rebuilt from its seed in a scratch folder. Parameters, question,
                       answer and the PNG bytes must be identical.
  V3 checker self-test The gold answer in several phrasings must score correct; perturbed answers
                       just outside the tolerance and every wrong choice must score wrong.
  V4 fairness          Family-specific legibility guards (pixel gaps, visible area, text fit) hold.
  V5 dataset health    No duplicate images; answer balance and a majority-guess baseline per question type.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from collections import Counter, defaultdict

from .checker import score
from .core import file_hash, stable_hash
from .factory import build_one, load_tasks
from .families import FAMILIES


def _agree(task, solved):
    """'exact' when the trace gives the same answer, 'tolerance' when it differs by less than the
    scoring tolerance (only clock hands can do this: a sweeping minute hand), else False."""
    at = task.answer_type
    if at in ("int", "number"):
        if abs(float(solved) - float(task.answer)) <= 1e-6 * max(1.0, abs(float(task.answer))):
            return "exact"
    elif at == "time":
        if str(solved) == str(task.answer):
            return "exact"
    elif str(solved).strip().lower() == str(task.answer).strip().lower():
        return "exact"
    if task.family == "clock" and task.tolerance and score(task, f"ANSWER: {solved}").correct:
        return "tolerance"
    return False


def positives(task) -> list[str]:
    g = task.answer
    at = task.answer_type
    if at in ("int", "number"):
        gs = f"{float(g):g}"
        return [f"ANSWER: {gs}", f"I count carefully.\nANSWER: {gs}", f"The answer is {gs}", f"ANSWER: **{gs}**"]
    if at == "time":
        h, m = map(int, g.split(":"))
        return [f"ANSWER: {g}", f"ANSWER: {g} PM", f"ANSWER: {h:02d}:{m:02d}", f"ANSWER: {(h % 12) + 12}:{m:02d}"]
    if at == "label":
        return [f"ANSWER: {g}", f"ANSWER: The {g}.", f"**{g}**", f"ANSWER: {str(g).upper()}"]
    if at == "text":
        return [f"ANSWER: {g}", f"ANSWER: {'-'.join(g[i:i + 3] for i in range(0, len(g), 3))}", f"ANSWER: {g.lower()}"]
    raise ValueError(at)


def negatives(task) -> list[str]:
    g = task.answer
    at = task.answer_type
    tol = task.tolerance or {}
    if at in ("int", "number"):
        gv = float(g)
        allowed = max(tol.get("abs", 0.0), tol.get("rel", 0.0) * abs(gv))
        step = max(1.0, allowed * 1.5 + 0.5) if at == "int" else allowed * 1.5 + 0.5
        out = [gv + step, gv - step]
        if at == "int":
            out += [gv + 1 + tol.get("abs", 0), gv - 1 - tol.get("abs", 0)]
        return [f"ANSWER: {v:g}" for v in out]
    if at == "time":
        h, m = map(int, g.split(":"))
        t = tol.get("minutes", 0) + 2
        mins = [(h % 12) * 60 + m + t, (h % 12) * 60 + m - t, (h % 12) * 60 + m + 60]
        return [f"ANSWER: {(x // 60) % 12 or 12}:{x % 60:02d}" for x in (v % 720 for v in mins)]
    if at == "label":
        return [f"ANSWER: {c}" for c in (task.choices or []) if str(c).lower() != str(g).lower()][:6]
    if at == "text":
        swap = {"0": "O", "O": "0", "1": "I", "I": "1", "5": "S", "S": "5", "8": "B", "B": "8"}
        flipped = g[:-1] + swap.get(g[-1], "Q" if g[-1] != "Q" else "R")
        return [f"ANSWER: {flipped}", f"ANSWER: {g[:-1]}"]
    raise ValueError(at)


def validate(run_dir: str, rebuild: bool = True, log=print) -> dict:
    tasks = load_tasks(run_dir)
    fails = defaultdict(list)
    counts = Counter()
    fairness = defaultdict(lambda: defaultdict(list))
    scratch = tempfile.mkdtemp(prefix="vtf_rebuild_")
    try:
        for t in tasks:
            fam = FAMILIES[t.family]
            qargs = {k: v for k, v in t.qargs.items() if not k.startswith("_")}
            # V1
            try:
                solved = fam.solve(t.trace, t.qtype, qargs)
                ok = _agree(t, solved)
            except Exception as e:  # noqa: BLE001
                solved, ok = f"error: {e}", False
            counts["V1_checked"] += 1
            if ok == "tolerance":
                counts["V1_within_tolerance"] += 1
            if not ok:
                fails["V1_trace_agreement"].append({"task": t.task_id, "key": t.answer, "from_trace": solved})
            # V2
            if rebuild:
                img = os.path.join(scratch, "x.png")
                params, trace, q = build_one(fam, t.seed, t.difficulty, t.trap, img, t.qargs.get("_requested_qtype"),
                                             t.qargs.get("_overrides") or None)
                same = (stable_hash(params) == t.params_sha and file_hash(img) == t.image_sha
                        and q.text == t.question and q.answer == t.answer)
                counts["V2_checked"] += 1
                if not same:
                    fails["V2_determinism"].append({"task": t.task_id})
            # V3
            for r in positives(t):
                counts["V3_positive_checked"] += 1
                if not score(t, r).correct:
                    fails["V3_false_reject"].append({"task": t.task_id, "response": r})
            for r in negatives(t):
                counts["V3_negative_checked"] += 1
                if score(t, r).correct:
                    fails["V3_false_accept"].append({"task": t.task_id, "response": r})
            # V4 fairness metrics (the factory already rejected unfair samples; this proves it)
            tr = t.trace
            f = fairness[t.family]
            for key in ("top_gap_px", "min_center_dist_px", "min_visible_frac", "min_ink"):
                if key in tr:
                    f[key].append(tr[key])
            if t.family == "table":
                f["all_text_fits"].append(1.0 if tr["all_fit"] else 0.0)
            if t.family == "clock":
                f["minute_hand_isolated"].append(1.0 if len(tr["minute_angles_seen_outer"]) == 1 else 0.0)
            if t.family == "grid_map":
                f["cells_read_back"].append(1.0 if all("?" not in row for row in tr["grid_read"]) else 0.0)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    # V4 thresholds
    rules = {"top_gap_px": 3.0, "min_center_dist_px": None, "min_visible_frac": 0.55, "min_ink": 0.05,
             "all_text_fits": 1.0, "minute_hand_isolated": 1.0, "cells_read_back": 1.0}
    fair_summary = {}
    for fam, metrics in fairness.items():
        fair_summary[fam] = {}
        for k, vals in metrics.items():
            fair_summary[fam][k] = {"min": round(min(vals), 3), "max": round(max(vals), 3), "n": len(vals),
                                    "rule": rules.get(k)}
    # the bar-chart gap rule only applies to argmax questions; recompute on those
    bar = [t for t in tasks if t.family == "bar_chart" and t.qtype == "argmax"]
    if bar:
        mg = min(t.trace["top_gap_px"] for t in bar)
        fair_summary.setdefault("bar_chart", {})["top_gap_px_on_argmax"] = {"min": mg, "rule": 3.0, "n": len(bar)}
        if mg < 3.0:
            fails["V4_fairness"].append({"family": "bar_chart", "metric": "top_gap_px", "min": mg})
    for fam, metrics in fair_summary.items():
        for k, v in metrics.items():
            if k in ("min_visible_frac", "min_ink", "all_text_fits", "minute_hand_isolated", "cells_read_back"):
                if v["min"] < rules[k]:
                    fails["V4_fairness"].append({"family": fam, "metric": k, "min": v["min"]})

    # V5 dataset health
    dup = [h for h, c in Counter(t.image_sha for t in tasks).items() if c > 1]
    if dup:
        fails["V5_duplicate_images"] = dup
    balance = {}
    by_q = defaultdict(list)
    for t in tasks:
        by_q[f"{t.family}/{t.qtype}"].append(str(t.answer))
    for k, answers in sorted(by_q.items()):
        c = Counter(answers)
        balance[k] = {"n": len(answers), "distinct_answers": len(c),
                      "majority_guess_acc": round(c.most_common(1)[0][1] / len(answers), 3)}
    overall_majority = sum(v["majority_guess_acc"] * v["n"] for v in balance.values()) / max(1, len(tasks))

    report = {
        "run_dir": os.path.abspath(run_dir), "n_tasks": len(tasks), "checks": dict(counts),
        "failures": {k: len(v) for k, v in fails.items()}, "failure_examples": {k: v[:5] for k, v in fails.items()},
        "passed": not any(fails.values()), "fairness": fair_summary, "answer_balance": balance,
        "majority_guess_accuracy_overall": round(overall_majority, 3),
    }
    with open(os.path.join(run_dir, "validation_report.json"), "w") as f:
        json.dump(report, f, indent=2)
    with open(os.path.join(run_dir, "validation_report.md"), "w") as f:
        f.write(render_md(report))
    log(f"  validation: {'PASSED' if report['passed'] else 'FAILED'} | " +
        ", ".join(f"{k}={v}" for k, v in counts.items()) + (f" | failures {report['failures']}" if fails else ""))
    return report


def render_md(r: dict) -> str:
    c = r["checks"]
    lines = [
        "# Validation report", "",
        f"Result: **{'PASSED' if r['passed'] else 'FAILED'}** on {r['n_tasks']} tasks.", "",
        "| Check | What it proves | Checked | Failures |", "|---|---|---|---|",
        f"| V1 trace agreement | The answer key equals the answer recomputed from what was actually drawn | "
        f"{c.get('V1_checked', 0)} | {r['failures'].get('V1_trace_agreement', 0)} |",
        f"| V1 note | Agreements inside the scoring tolerance, not exact (clock minute hand between ticks) | "
        f"{c.get('V1_within_tolerance', 0)} | 0 |",
        f"| V2 determinism | Same seed gives the same parameters, question, answer and PNG bytes | "
        f"{c.get('V2_checked', 0)} | {r['failures'].get('V2_determinism', 0)} |",
        f"| V3 checker, correct phrasings | Correct answers in other formats are accepted | "
        f"{c.get('V3_positive_checked', 0)} | {r['failures'].get('V3_false_reject', 0)} |",
        f"| V3 checker, wrong answers | Near-miss and wrong-choice answers are rejected | "
        f"{c.get('V3_negative_checked', 0)} | {r['failures'].get('V3_false_accept', 0)} |",
        f"| V4 fairness | Legibility guards hold (pixel gaps, visible area, text fit) | all | "
        f"{r['failures'].get('V4_fairness', 0)} |",
        f"| V5 duplicates | No two tasks share an image | {r['n_tasks']} | {r['failures'].get('V5_duplicate_images', 0)} |",
        "", "## Fairness guards (minimum observed per family)", "",
        "| Family | Metric | Min | Max | Rule | n |", "|---|---|---|---|---|---|",
    ]
    for fam, metrics in sorted(r["fairness"].items()):
        for k, v in metrics.items():
            lines.append(f"| {fam} | {k} | {v['min']} | {v.get('max', '')} | {v['rule'] if v['rule'] is not None else 'info'} | {v['n']} |")
    lines += ["", "## Answer balance", "",
              f"A model that always gives the most common answer per question type would score "
              f"**{r['majority_guess_accuracy_overall'] * 100:.1f}%**. Scores near this level show guessing, not seeing.",
              "", "| Family / question type | Tasks | Distinct answers | Majority-guess accuracy |", "|---|---|---|---|"]
    for k, v in r["answer_balance"].items():
        lines.append(f"| {k} | {v['n']} | {v['distinct_answers']} | {v['majority_guess_acc']:.2f} |")
    if not r["passed"]:
        lines += ["", "## Failure examples", "", "```json", json.dumps(r["failure_examples"], indent=2), "```"]
    return "\n".join(lines) + "\n"
