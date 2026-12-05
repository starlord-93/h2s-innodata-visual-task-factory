"""Builds a dataset: seeded, balanced over families, question types, difficulty and trap mode."""
from __future__ import annotations

import json
import os
import platform
import random
import time
from collections import Counter

from . import __version__
from .core import DIFFICULTIES, Reject, Task, derive_seed, file_hash, stable_hash
from .families import FAMILIES

MAX_ATTEMPTS = 60


def build_one(fam, seed: int, difficulty: str, trap: bool, img_path: str, qtype: str | None,
              overrides: dict | None = None):
    """Build one task from one seed. Same inputs always give the same task and image bytes."""
    rng = random.Random(seed)
    params = fam.sample(rng, difficulty, trap, overrides)
    trace = fam.render(params, img_path)
    if qtype is None:
        qtype = fam.pick_qtype(params, rng) if hasattr(fam, "pick_qtype") else rng.choice(fam.qtypes)
    q = fam.ask(params, trace, rng, qtype)
    return params, trace, q


def generate(out_dir: str, family_names=None, n_per_family: int = 30, seed: int = 7,
             trap_ratio: float = 0.3, overrides: dict | None = None, force_qtype: str | None = None,
             difficulties=DIFFICULTIES, log=print) -> list[Task]:
    os.makedirs(os.path.join(out_dir, "images"), exist_ok=True)
    fams = [FAMILIES[n] for n in (family_names or FAMILIES)]
    tasks: list[Task] = []
    rejects = Counter()
    t0 = time.time()
    for fam in fams:
        n_trap = round(n_per_family * trap_ratio)
        for i in range(n_per_family):
            difficulty = difficulties[i % len(difficulties)]
            trap = i >= n_per_family - n_trap
            preferred = force_qtype or (None if trap else fam.qtypes[(i // 3) % len(fam.qtypes)])
            task_id = f"{fam.name}-{i:04d}"
            img_rel = os.path.join("images", f"{task_id}.png")
            img_path = os.path.join(out_dir, img_rel)
            for attempt in range(MAX_ATTEMPTS):
                s = derive_seed(seed, fam.name, i, attempt)
                qtype = preferred if (attempt < 8 or force_qtype) else None
                try:
                    params, trace, q = build_one(fam, s, difficulty, trap, img_path, qtype, overrides)
                    break
                except Reject as e:
                    rejects[f"{fam.name}:{e}"] += 1
            else:
                raise RuntimeError(f"could not build a fair task for {task_id}")
            task = Task(
                task_id=task_id, family=fam.name, qtype=q.qtype, difficulty=difficulty, trap=trap, seed=s,
                question=q.text, answer=q.answer, answer_type=q.answer_type, tolerance=q.tolerance,
                choices=q.choices, qargs=q.qargs, image=img_rel, tags=fam.tags(params), params=params,
                trace=trace, params_sha=stable_hash(params), image_sha=file_hash(img_path),
            )
            task.qargs["_overrides"] = overrides or {}
            task.qargs["_requested_qtype"] = qtype  # None means the family picked it; needed to rebuild exactly
            tasks.append(task)
        log(f"  {fam.name:<12} {n_per_family} tasks")
    with open(os.path.join(out_dir, "tasks.jsonl"), "w") as f:
        for t in tasks:
            f.write(t.to_json() + "\n")
    manifest = {
        "generator_version": __version__, "seed": seed, "n_per_family": n_per_family, "trap_ratio": trap_ratio,
        "families": [f.name for f in fams], "n_tasks": len(tasks), "overrides": overrides or {},
        "rejected_samples": dict(rejects), "seconds": round(time.time() - t0, 1),
        "python": platform.python_version(),
        "by_family": Counter(t.family for t in tasks), "by_qtype": Counter(f"{t.family}/{t.qtype}" for t in tasks),
        "by_difficulty": Counter(t.difficulty for t in tasks), "trap_tasks": sum(t.trap for t in tasks),
    }
    with open(os.path.join(out_dir, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
    return tasks


def load_tasks(run_dir: str) -> list[Task]:
    with open(os.path.join(run_dir, "tasks.jsonl")) as f:
        return [Task.from_dict(json.loads(line)) for line in f if line.strip()]
