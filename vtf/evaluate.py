"""Runs models on a dataset, caches every raw response, and scores it with the checker."""
from __future__ import annotations

import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from .checker import score
from .factory import load_tasks
from .models import build_prompt, call_with_retry, make_model


def slug(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)


def evaluate(run_dir: str, model_specs: list[str], workers: int = 4, limit: int | None = None,
             families: list[str] | None = None, log=print) -> dict:
    tasks = load_tasks(run_dir)
    if families:
        tasks = [t for t in tasks if t.family in families]
    if limit:
        tasks = tasks[:limit]
    out_dir = os.path.join(run_dir, "responses")
    os.makedirs(out_dir, exist_ok=True)
    summary = {}
    for spec in model_specs:
        model = make_model(spec)
        path = os.path.join(out_dir, f"{slug(model.name)}.jsonl")
        done = {}
        if os.path.exists(path):
            with open(path) as f:
                for line in f:
                    if line.strip():
                        r = json.loads(line)
                        if not r.get("error"):
                            done[r["task_id"]] = r
        todo = [t for t in tasks if t.task_id not in done and (not hasattr(model, "supports") or model.supports(t))]
        log(f"  {model.name}: {len(todo)} calls ({len(done)} cached)")
        lock = threading.Lock()

        def run(t):
            prompt = build_prompt(t)
            with open(os.path.join(run_dir, t.image), "rb") as f:
                img = f.read()
            t0 = time.time()
            err = None
            try:
                if hasattr(model, "ask_task"):
                    text, usage = model.ask_task(t, img, prompt)
                else:
                    text, usage = call_with_retry(lambda: model.ask(img, prompt))
            except Exception as e:  # noqa: BLE001
                text, usage, err = "", {}, f"{type(e).__name__}: {e}"[:400]
            s = score(t, text)
            rec = {"task_id": t.task_id, "model": model.name, "simulated": getattr(model, "simulated", False),
                   "is_mock": spec.startswith("mock:"),
                   "prompt": prompt, "response": text, "parsed": s.parsed, "parse_mode": s.parse_mode,
                   "correct": s.correct, "reason": s.reason, "latency_s": round(time.time() - t0, 3),
                   "usage": usage, "error": err}
            with lock:
                with open(path, "a") as f:
                    f.write(json.dumps(rec) + "\n")
            return rec

        with ThreadPoolExecutor(max_workers=1 if hasattr(model, "ask_task") else workers) as ex:
            recs = list(ex.map(run, todo))
        errors = sum(1 for r in recs if r["error"])
        allr = list(done.values()) + [r for r in recs if not r["error"]]
        acc = sum(r["correct"] for r in allr) / max(1, len(allr))
        summary[model.name] = {"n": len(allr), "accuracy": round(acc, 4), "errors_this_run": errors}
        log(f"  {model.name}: accuracy {acc * 100:.1f}% on {len(allr)} tasks" + (f", {errors} errors (rerun to retry)" if errors else ""))
    return summary
