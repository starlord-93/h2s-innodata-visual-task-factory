import json
import os

import pytest

from vtf.checker import score
from vtf.evaluate import evaluate
from vtf.factory import generate, load_tasks
from vtf.families import FAMILIES
from vtf.report import write_reports
from vtf.validate import validate


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    d = str(tmp_path_factory.mktemp("run"))
    generate(d, None, 9, 3, log=lambda *a: None)
    return d


def test_every_family_generates(run):
    tasks = load_tasks(run)
    assert {t.family for t in tasks} == set(FAMILIES)
    assert all(os.path.exists(os.path.join(run, t.image)) for t in tasks)


def test_validation_passes(run):
    rep = validate(run, log=lambda *a: None)
    assert rep["passed"], rep["failure_examples"]
    assert rep["checks"]["V3_negative_checked"] > 0


def test_same_seed_same_bytes(tmp_path):
    a, b = str(tmp_path / "a"), str(tmp_path / "b")
    generate(a, ["bar_chart", "clock", "counting"], 6, 42, log=lambda *x: None)
    generate(b, ["bar_chart", "clock", "counting"], 6, 42, log=lambda *x: None)
    ta = [json.loads(x) for x in open(os.path.join(a, "tasks.jsonl"))]
    tb = [json.loads(x) for x in open(os.path.join(b, "tasks.jsonl"))]
    assert [(t["image_sha"], t["answer"], t["question"]) for t in ta] == [(t["image_sha"], t["answer"], t["question"]) for t in tb]


def test_validator_catches_corrupted_keys(run, tmp_path):
    """Mutation test: change answer keys on purpose; V1 must flag every changed task."""
    src = os.path.join(run, "tasks.jsonl")
    rows = [json.loads(x) for x in open(src)]
    changed = 0
    for r in rows[::4]:
        if r["answer_type"] in ("int", "number"):
            r["answer"] = r["answer"] + 7
        elif r["answer_type"] == "label":
            r["answer"] = next(c for c in r["choices"] if c != r["answer"])
        elif r["answer_type"] == "time":
            h, m = map(int, r["answer"].split(":"))
            r["answer"] = f"{h % 12 + 1}:{m:02d}"
        elif r["answer_type"] == "text":
            r["answer"] = r["answer"][::-1] + "Q"
        changed += 1
    d = str(tmp_path / "corrupt")
    os.makedirs(d)
    os.symlink(os.path.join(run, "images"), os.path.join(d, "images"))
    with open(os.path.join(d, "tasks.jsonl"), "w") as f:
        f.writelines(json.dumps(r) + "\n" for r in rows)
    rep = validate(d, rebuild=False, log=lambda *a: None)
    assert not rep["passed"]
    assert rep["failures"]["V1_trace_agreement"] == changed


def test_oracle_is_perfect_and_random_is_low(run):
    evaluate(run, ["mock:oracle", "mock:random"], log=lambda *a: None)
    sc = write_reports(run, log=lambda *a: None)
    assert sc["models"]["mock-oracle"]["groups"]["all"]["acc"] == 1.0
    assert sc["models"]["mock-random"]["groups"]["all"]["acc"] < 0.4
    assert os.path.getsize(os.path.join(run, "dashboard.html")) > 10000


class T:
    def __init__(self, answer_type, answer, choices=None, tolerance=None):
        self.answer_type, self.answer, self.choices, self.tolerance = answer_type, answer, choices, tolerance or {}


@pytest.mark.parametrize("task,response,ok", [
    (T("int", 7), "I see seven.\nANSWER: 7", True),
    (T("int", 7), "ANSWER: seven", True),
    (T("int", 7), "ANSWER: 8", False),
    (T("number", 50.0, tolerance={"abs": 2}), "ANSWER: 51.5", True),
    (T("number", 50.0, tolerance={"abs": 2}), "ANSWER: 52.5", False),
    (T("number", 2.5, tolerance={"rel": 0.12}), "ANSWER: 2.7", True),
    (T("label", "Store 12", ["Store 1", "Store 12", "Store 21"]), "ANSWER: Store 1", False),
    (T("label", "Store 12", ["Store 1", "Store 12", "Store 21"]), "ANSWER: store 12.", True),
    (T("label", "yes", ["yes", "no"]), "ANSWER: Yes", True),
    (T("label", "yes", ["yes", "no"]), "ANSWER: yes or no", False),
    (T("time", "2:58", tolerance={"minutes": 1}), "ANSWER: 3:58", False),
    (T("time", "2:58", tolerance={"minutes": 1}), "ANSWER: 14:57", True),
    (T("text", "JS89SK57L"), "ANSWER: JS8-9SK-57L", True),
    (T("text", "AB0C"), "ANSWER: ABOC", False),
    (T("int", 3), "", False),
])
def test_checker(task, response, ok):
    assert score(task, response).correct is ok
