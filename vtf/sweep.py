"""Breaking-point sweeps: vary one knob, hold everything else, and find where models fail."""
from __future__ import annotations

import json
import os

from .evaluate import evaluate
from .families import FAMILIES
from .factory import generate
from .report import load_responses

SWEEP_QTYPE = {"bar_chart": "argmax", "counting": "count_total", "scatter_plot": "count_points"}


def run_sweep(run_dir: str, family: str, knob: str, models: list[str], n: int = 20, seed: int = 101,
              workers: int = 4, log=print) -> dict:
    fam = FAMILIES[family]
    values = fam.sweeps[knob]
    root = os.path.join(run_dir, "sweeps", f"{family}_{knob}")
    results: dict[str, list] = {}
    for v in values:
        d = os.path.join(root, f"{knob}_{v}")
        if not os.path.exists(os.path.join(d, "tasks.jsonl")):
            generate(d, [family], n, seed, trap_ratio=0.0, overrides={knob: v}, force_qtype=SWEEP_QTYPE.get(family),
                     difficulties=("medium",), log=lambda *a: None)
        evaluate(d, models, workers=workers, log=lambda *a: None)
        for name, recs in load_responses(d).items():
            acc = sum(r["correct"] for r in recs.values()) / max(1, len(recs))
            results.setdefault(name, []).append(round(acc, 4))
        log(f"  sweep {family}.{knob}={v}: " + ", ".join(f"{m} {a[-1] * 100:.0f}%" for m, a in results.items()))
    out = {"family": family, "knob": knob, "values": values, "n_per_value": n, "qtype": SWEEP_QTYPE.get(family),
           "results": results}
    with open(os.path.join(root, "sweep.json"), "w") as f:
        json.dump(out, f, indent=2)
    return out
