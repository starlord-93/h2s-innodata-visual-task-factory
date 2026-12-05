"""Answer extraction and scoring.

Models answer in free text. The prompt asks for a last line ``ANSWER: <value>``. The checker
1. extracts the answer span (the ANSWER line, or a documented fallback),
2. normalises it for the answer type,
3. compares it with the key using the task's tolerance.

Every score records *how* the answer was parsed, so parse failures are visible and are not
confused with perception errors.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

NUM_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty".split())}
NUM_WORDS.update({"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60})
LABEL_ALIASES = {"true": "yes", "y": "yes", "correct": "yes", "false": "no", "n": "no", "incorrect": "no",
                 "positively": "positive", "negatively": "negative", "blank": "empty", "open": "empty",
                 "nothing": "empty"}
ANSWER_RE = re.compile(r"answer\s*[:=\-]\s*(.+)", re.IGNORECASE)
NUM_RE = re.compile(r"-?\d[\d,]*\.?\d*|-?\.\d+")


@dataclass
class Score:
    correct: bool
    parsed: object
    parse_mode: str  # answer_line | fallback_last_line | empty
    reason: str = ""


def extract_span(text: str) -> tuple[str, str]:
    if not text or not text.strip():
        return "", "empty"
    matches = ANSWER_RE.findall(text)
    if matches:
        return matches[-1].strip(), "answer_line"
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    return lines[-1], "fallback_last_line"


def norm_text(s: str) -> str:
    s = s.strip().strip("*`'\"").strip()
    s = re.sub(r"[.!]+$", "", s)
    s = s.lower()
    s = re.sub(r"^(the|a|an)\s+", "", s)
    s = re.sub(r"\s+", " ", s)
    return s


def parse_number(span: str):
    s = span.replace("$", "").replace("%", " ")
    m = NUM_RE.search(s)
    if m:
        try:
            return float(m.group(0).replace(",", ""))
        except ValueError:
            pass
    w = norm_text(s).split()
    if w and w[0] in NUM_WORDS:
        return float(NUM_WORDS[w[0]])
    return None


def parse_time(span: str):
    m = re.search(r"(\d{1,2})\s*[:.h]\s*(\d{2})", span)
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2))
    if mi >= 60 or h > 24:
        return None
    return (h % 12) * 60 + mi


def match_label(span: str, choices: list | None):
    s = norm_text(span)
    s = LABEL_ALIASES.get(s, s)
    if not choices:
        return s
    by_norm = {norm_text(c): c for c in choices}
    if s in by_norm:
        return by_norm[s]
    # exactly one choice named inside the span (whole-word match), e.g. "Banana (the tallest)"
    hits = [c for n, c in by_norm.items() if re.search(r"(?<![\w])" + re.escape(n) + r"(?![\w])", s)]
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        return None  # names several choices: ambiguous, scored wrong
    return s  # not one of the choices: kept for the error log, scored wrong


def score(task, response: str) -> Score:
    span, mode = extract_span(response)
    if mode == "empty":
        return Score(False, None, mode, "empty response")
    at = task.answer_type
    tol = task.tolerance or {}
    if at in ("int", "number"):
        v = parse_number(span)
        if v is None:
            return Score(False, None, mode, "no number found")
        gold = float(task.answer)
        if at == "int" and not tol:
            return Score(abs(v - gold) < 1e-9, v, mode)
        allowed = max(tol.get("abs", 0.0), tol.get("rel", 0.0) * abs(gold), 1e-9)
        return Score(abs(v - gold) <= allowed + 1e-9, v, mode, f"|{v:g}-{gold:g}|>{allowed:g}" if abs(v - gold) > allowed + 1e-9 else "")
    if at == "time":
        v = parse_time(span)
        if v is None:
            return Score(False, None, mode, "no time found")
        h, mi = map(int, str(task.answer).split(":"))
        gold = (h % 12) * 60 + mi
        diff = min(abs(v - gold), 720 - abs(v - gold))
        return Score(diff <= tol.get("minutes", 0), f"{v // 60 or 12}:{v % 60:02d}", mode,
                     f"off by {diff} min" if diff > tol.get("minutes", 0) else "")
    if at == "label":
        v = match_label(span, task.choices)
        if v is None:
            return Score(False, None, mode, "named more than one choice")
        return Score(norm_text(str(v)) == norm_text(str(task.answer)), v, mode)
    if at == "text":
        v = re.sub(r"[\s\-_]", "", span.strip().strip("*`'\".")).upper()
        return Score(v == str(task.answer).upper(), v, mode)
    raise ValueError(at)
