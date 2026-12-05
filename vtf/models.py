"""Model adapters. A model is any object with ``name`` and ``ask(image_bytes, prompt) -> (text, usage)``.

Specs (``vtf evaluate --model SPEC``):
  mock:oracle             always right (pipeline check, must score 100%)
  mock:random             random guess (chance baseline)
  cv:pixel                classical computer-vision baseline that reads only pixels (counting tasks only)
  mock:simulated          SIMULATED vision model: errors grow with difficulty and traps. Not a real result.
  bedrock:<model-id>      Amazon Bedrock Converse API (Claude, Nova, Llama vision...). Uses the AWS credential chain.
  openai:<model>          Any OpenAI-compatible chat endpoint (OpenAI, vLLM, Ollama, OpenRouter, Gemini compat).
                          Env: OPENAI_API_KEY, optional OPENAI_BASE_URL.
  anthropic:<model>       Anthropic Messages API. Env: VTF_ANTHROPIC_API_KEY (or ANTHROPIC_API_KEY),
                          optional VTF_ANTHROPIC_BASE_URL.
A spec may carry a display name: ``nova-lite=bedrock:amazon.nova-lite-v1:0``.
"""
from __future__ import annotations

import base64
import json
import os
import random
import time
import urllib.request

SYSTEM = ("You answer questions about images. Look carefully. You may reason briefly, but the last line of your "
          "reply must be exactly 'ANSWER: <your answer>'.")


def build_prompt(task) -> str:
    at = task.answer_type
    if at == "int":
        fmt = "The answer is a whole number. Give digits only."
    elif at == "number":
        fmt = "Give a number only, without units."
    elif at == "time":
        fmt = "Give the time as H:MM."
    elif at == "text":
        fmt = "Give the exact characters, without spaces or dashes."
    else:
        fmt = "Choose exactly one of: " + ", ".join(map(str, task.choices)) + "." if task.choices else ""
    return f"Question: {task.question}\n{fmt}\nEnd with a last line in the form: ANSWER: <your answer>"


class MockModel:
    """Offline models for testing the pipeline and for baselines. They read the answer key, so they
    are never reported as model results; ``simulated`` is clearly labelled as such."""

    def __init__(self, kind: str, seed: int = 0):
        self.kind = kind
        self.name = f"mock-{kind}"
        self.simulated = kind == "simulated"
        self.seed = seed

    def ask_task(self, task, image_bytes, prompt):
        rng = random.Random(f"{self.seed}|{self.kind}|{task.task_id}")
        g = task.answer
        if self.kind == "oracle":
            return f"ANSWER: {g}", {}
        if self.kind == "random":
            return f"ANSWER: {self._wrong_or_random(task, rng, any_value=True)}", {}
        # simulated perception: error rate grows with difficulty and trap mode
        p_err = {"easy": 0.08, "medium": 0.22, "hard": 0.38}[task.difficulty] + (0.3 if task.trap else 0.0)
        p_err += {"counting": 0.1, "clock": 0.15, "scatter_plot": 0.1, "ocr_text": 0.05}.get(task.family, 0.0)
        if rng.random() < 0.03:
            return "I cannot determine this from the image.", {}
        if rng.random() < p_err:
            return f"Looking at the image...\nANSWER: {self._wrong_or_random(task, rng)}", {}
        return f"Looking at the image...\nANSWER: {g}", {}

    @staticmethod
    def _wrong_or_random(task, rng, any_value=False):
        g = task.answer
        at = task.answer_type
        if at == "label":
            opts = list(task.choices or [g])
            return rng.choice(opts if any_value else [c for c in opts if c != g] or opts)
        if at in ("int", "number"):
            if any_value:
                return rng.randint(0, 100)
            gv = float(g)
            off = max(abs(gv) * rng.uniform(0.15, 0.4), 2.0 + task.tolerance.get("abs", 0))
            return round(gv + rng.choice([-1, 1]) * off, 1 if at == "number" else 0)
        if at == "time":
            if any_value:
                return f"{rng.randint(1, 12)}:{rng.randint(0, 59):02d}"
            h, m = map(int, g.split(":"))
            return f"{(h % 12) + 1}:{m:02d}" if rng.random() < 0.6 else f"{h}:{(m + 5) % 60:02d}"
        if at == "text":
            s = list(g)
            i = rng.randrange(len(s))
            s[i] = rng.choice("0O1I5S8B")
            return "".join(s)
        return g


class BedrockModel:
    def __init__(self, model_id: str, region: str | None = None, max_tokens: int = 600):
        import boto3  # imported here so offline use needs no AWS SDK
        from botocore.config import Config

        self.name = f"bedrock:{model_id}"
        self.model_id = model_id
        self.max_tokens = max_tokens
        self.client = boto3.client("bedrock-runtime", region_name=region or os.environ.get("AWS_REGION", "us-east-1"),
                                   config=Config(retries={"max_attempts": 6, "mode": "adaptive"}, read_timeout=120))

    def ask(self, image_bytes: bytes, prompt: str):
        r = self.client.converse(
            modelId=self.model_id,
            system=[{"text": SYSTEM}],
            messages=[{"role": "user", "content": [{"image": {"format": "png", "source": {"bytes": image_bytes}}},
                                                   {"text": prompt}]}],
            inferenceConfig={"maxTokens": self.max_tokens, "temperature": 0.0},
        )
        text = "".join(c.get("text", "") for c in r["output"]["message"]["content"])
        u = r.get("usage", {})
        return text, {"input_tokens": u.get("inputTokens"), "output_tokens": u.get("outputTokens")}


def _post(url: str, headers: dict, body: dict, timeout: int = 120) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"content-type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


class OpenAICompatModel:
    def __init__(self, model: str, max_tokens: int = 600):
        self.name = f"openai:{model}"
        self.model = model
        self.max_tokens = max_tokens
        self.base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        self.key = os.environ.get("OPENAI_API_KEY", "")

    def ask(self, image_bytes: bytes, prompt: str):
        b64 = base64.b64encode(image_bytes).decode()
        body = {"model": self.model, "temperature": 0, "max_tokens": self.max_tokens, "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": [{"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                                         {"type": "text", "text": prompt}]}]}
        r = _post(f"{self.base}/chat/completions", {"authorization": f"Bearer {self.key}"}, body)
        u = r.get("usage") or {}
        return r["choices"][0]["message"]["content"] or "", {"input_tokens": u.get("prompt_tokens"),
                                                            "output_tokens": u.get("completion_tokens")}


class AnthropicModel:
    def __init__(self, model: str, max_tokens: int = 600):
        self.name = f"anthropic:{model}"
        self.model = model
        self.max_tokens = max_tokens
        self.base = os.environ.get("VTF_ANTHROPIC_BASE_URL", "https://api.anthropic.com").rstrip("/")
        self.key = os.environ.get("VTF_ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_API_KEY", "")

    def ask(self, image_bytes: bytes, prompt: str):
        b64 = base64.b64encode(image_bytes).decode()
        body = {"model": self.model, "max_tokens": self.max_tokens, "temperature": 0, "system": SYSTEM, "messages": [
            {"role": "user", "content": [{"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                                      "data": b64}},
                                         {"type": "text", "text": prompt}]}]}
        r = _post(f"{self.base}/v1/messages", {"x-api-key": self.key, "anthropic-version": "2023-06-01"}, body)
        text = "".join(c.get("text", "") for c in r.get("content", []) if c.get("type") == "text")
        u = r.get("usage") or {}
        return text, {"input_tokens": u.get("input_tokens"), "output_tokens": u.get("output_tokens")}


def make_model(spec: str):
    display = None
    if "=" in spec.split(":")[0]:
        display, spec = spec.split("=", 1)
    kind, _, arg = spec.partition(":")
    if kind == "cv":
        from .baselines import PixelBaseline
        m = PixelBaseline()
    elif kind == "mock":
        m = MockModel(arg or "simulated")
    elif kind == "bedrock":
        m = BedrockModel(arg)
    elif kind == "openai":
        m = OpenAICompatModel(arg)
    elif kind == "anthropic":
        m = AnthropicModel(arg)
    else:
        raise ValueError(f"unknown model spec {spec!r}")
    if display:
        m.name = display
    return m


def call_with_retry(fn, attempts: int = 4):
    delay = 2.0
    for i in range(attempts):
        try:
            return fn()
        except Exception:  # noqa: BLE001
            if i == attempts - 1:
                raise
            time.sleep(delay)
            delay *= 2
