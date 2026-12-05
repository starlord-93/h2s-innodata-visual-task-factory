"""Command line: python -m vtf <command> ..."""
from __future__ import annotations

import argparse
import sys

from .families import FAMILIES


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="vtf", description="Visual Task Factory: synthetic visual tasks with verified answers.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="build a dataset")
    g.add_argument("--out", required=True)
    g.add_argument("--n", type=int, default=30, help="tasks per family")
    g.add_argument("--seed", type=int, default=7)
    g.add_argument("--trap-ratio", type=float, default=0.3)
    g.add_argument("--families", nargs="*", choices=sorted(FAMILIES))

    v = sub.add_parser("validate", help="prove the answer keys and the checker are correct")
    v.add_argument("run_dir")
    v.add_argument("--no-rebuild", action="store_true", help="skip the determinism rebuild (faster)")

    e = sub.add_parser("evaluate", help="ask models and score them")
    e.add_argument("run_dir")
    e.add_argument("--model", action="append", required=True, help="model spec, repeatable (see vtf/models.py)")
    e.add_argument("--workers", type=int, default=4)
    e.add_argument("--limit", type=int)
    e.add_argument("--families", nargs="*", choices=sorted(FAMILIES))

    r = sub.add_parser("report", help="write scorecard and dashboard")
    r.add_argument("run_dir")

    s = sub.add_parser("sweep", help="breaking-point sweep over one knob")
    s.add_argument("run_dir")
    s.add_argument("--family", required=True, choices=sorted(f for f in FAMILIES if FAMILIES[f].sweeps))
    s.add_argument("--knob", required=True)
    s.add_argument("--model", action="append", required=True)
    s.add_argument("--n", type=int, default=20)
    s.add_argument("--workers", type=int, default=4)

    d = sub.add_parser("demo", help="one command, offline: generate, validate, evaluate mock models, sweeps, report")
    d.add_argument("--out", default="runs/demo")
    d.add_argument("--n", type=int, default=30)
    d.add_argument("--seed", type=int, default=7)
    d.add_argument("--model", action="append", help="add real models to the demo run (specs as in evaluate)")

    sub.add_parser("families", help="list task families and question types")

    a = ap.parse_args(argv)
    if a.cmd == "families":
        for f in FAMILIES.values():
            print(f"{f.name:<13} {f.description}\n{'':<13} question types: {', '.join(f.qtypes)}"
                  + (f"\n{'':<13} sweeps: {', '.join(f.sweeps)}" if f.sweeps else ""))
        return 0
    if a.cmd == "generate":
        from .factory import generate
        print(f"Generating into {a.out}")
        generate(a.out, a.families, a.n, a.seed, a.trap_ratio)
        return 0
    if a.cmd == "validate":
        from .validate import validate
        rep = validate(a.run_dir, rebuild=not a.no_rebuild)
        return 0 if rep["passed"] else 1
    if a.cmd == "evaluate":
        from .evaluate import evaluate
        evaluate(a.run_dir, a.model, a.workers, a.limit, a.families)
        return 0
    if a.cmd == "report":
        from .report import write_reports
        write_reports(a.run_dir)
        return 0
    if a.cmd == "sweep":
        from .sweep import run_sweep
        run_sweep(a.run_dir, a.family, a.knob, a.model, a.n, workers=a.workers)
        from .report import write_reports
        write_reports(a.run_dir)
        return 0
    if a.cmd == "demo":
        from .evaluate import evaluate
        from .factory import generate
        from .report import write_reports
        from .sweep import run_sweep
        from .validate import validate
        models = ["mock:oracle", "mock:random", "cv:pixel"] + (a.model or [])
        print(f"[1/5] Generating {a.n} tasks per family into {a.out}")
        generate(a.out, None, a.n, a.seed)
        print("[2/5] Validating answer keys, determinism and the checker")
        rep = validate(a.out)
        print("[3/5] Evaluating models: " + ", ".join(models))
        evaluate(a.out, models)
        print("[4/5] Breaking-point sweeps")
        for fam, knob in [("bar_chart", "gap_pct"), ("counting", "n"), ("scatter_plot", "n")]:
            run_sweep(a.out, fam, knob, models[1:], n=20)
        print("[5/5] Writing scorecard and dashboard")
        write_reports(a.out)
        print(f"Done. Open {a.out}/dashboard.html")
        return 0 if rep["passed"] else 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
