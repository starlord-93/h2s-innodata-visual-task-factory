"""Core data model and the family interface.

Every task is built in three steps:
1. ``sample``   draws a full scene description (``params``) from a seeded RNG.
2. ``render``   draws the image from ``params`` and returns a ``trace``: the values that
                were actually drawn, read back from the plotting objects or the canvas.
3. ``ask``      builds a question and computes the answer key from ``params``.

The validator later recomputes every answer from the ``trace`` with a separate code path
(``solve``) and checks that both agree. Because the image is drawn from known values,
the answer is correct by construction, and the trace check proves that the image shows
those values.
"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import asdict, dataclass, field
from typing import Any

DIFFICULTIES = ("easy", "medium", "hard")


class Reject(Exception):
    """Raised by a family when a sampled scene is ambiguous or not fair. The factory resamples."""


@dataclass
class Question:
    qtype: str
    text: str
    answer: Any
    answer_type: str  # int | number | label | time | text
    tolerance: dict = field(default_factory=dict)
    choices: list | None = None
    qargs: dict = field(default_factory=dict)


@dataclass
class Task:
    task_id: str
    family: str
    qtype: str
    difficulty: str
    trap: bool
    seed: int
    question: str
    answer: Any
    answer_type: str
    tolerance: dict
    choices: list | None
    qargs: dict
    image: str
    tags: list
    params: dict
    trace: dict
    params_sha: str = ""
    image_sha: str = ""

    def to_json(self) -> str:
        return json.dumps(asdict(self), sort_keys=True)

    @staticmethod
    def from_dict(d: dict) -> "Task":
        return Task(**d)


class Family:
    """Base class for a task family."""

    name: str = "base"
    description: str = ""
    qtypes: tuple = ()
    #: knobs that ``vtf sweep`` can vary, with the values to try
    sweeps: dict = {}

    def sample(self, rng: random.Random, difficulty: str, trap: bool, overrides: dict | None = None) -> dict:
        raise NotImplementedError

    def render(self, params: dict, path: str) -> dict:
        raise NotImplementedError

    def ask(self, params: dict, trace: dict, rng: random.Random, qtype: str) -> Question:
        raise NotImplementedError

    def solve(self, trace: dict, qtype: str, qargs: dict) -> Any:
        """Recompute the answer from the rendered trace only (independent of ``ask``)."""
        raise NotImplementedError

    def tags(self, params: dict) -> list:
        return list(params.get("trap_kinds", []))


def stable_hash(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]


def file_hash(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def derive_seed(*parts: Any) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


def rround(x: float, nd: int = 2) -> float:
    return float(round(float(x), nd))
