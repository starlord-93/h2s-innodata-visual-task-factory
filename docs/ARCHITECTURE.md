# Architecture: Visual Task Factory

This document gives the high-level design (HLD) and the low-level design (LLD) of Visual Task Factory. `docs/architecture.html` shows the same content with drawn diagrams.

## 1. High-level design

### 1.1 Context

Visual Task Factory is one Python package (`vtf`) with a command-line interface. It runs on a laptop or on one server. It has no database and no web server. All state is files in a run folder. The only external calls go to the model endpoints that the operator selects.

```mermaid
flowchart LR
  OP[Operator] -->|python -m vtf| CLI[vtf CLI]
  CLI --> RUN[(Run folder: PNG, JSONL, reports)]
  CLI -->|Converse API| BR[Amazon Bedrock]
  CLI -->|chat completions| OA[OpenAI-compatible endpoint]
  CLI -->|Messages API| AN[Anthropic API]
  RUN --> DASH[dashboard.html in a browser]
```

### 1.2 Components

| Component | Module | Responsibility |
|---|---|---|
| Task families | `vtf/families/*.py` | Draw scene parameters, render the image, write the question and answer, solve from the trace |
| Factory | `vtf/factory.py` | Seeded generation, difficulty and trap mix, question-type rotation, rejection of unfair scenes |
| Validator | `vtf/validate.py` | Checks V1 to V5 on every task |
| Checker | `vtf/checker.py` | Extract and score a model answer |
| Model adapters | `vtf/models.py`, `vtf/baselines.py` | One interface for Bedrock, OpenAI-compatible, Anthropic, pixel baseline and mock models |
| Evaluator | `vtf/evaluate.py` | Parallel calls, retry, response cache, resume |
| Sweeps | `vtf/sweep.py` | Change one knob, keep all other settings, measure the breaking point |
| Reporter | `vtf/report.py` | Scorecard (MD, JSON) and a single-file HTML dashboard |
| CLI | `vtf/__main__.py` | Commands `generate`, `validate`, `evaluate`, `sweep`, `report`, `demo`, `families` |

### 1.3 Data flow

```mermaid
flowchart LR
  S[Seed] --> SA[sample]
  SA -->|params| RE[render]
  RE -->|PNG + trace| AS[ask]
  AS -->|question + answer key| T[(tasks.jsonl)]
  T --> V[validate V1-V5]
  V --> VR[(validation_report)]
  T --> E[evaluate]
  E -->|image + prompt| M[model adapter]
  M -->|raw text| C[checker]
  C --> R[(responses/model.jsonl)]
  R --> P[report]
  VR --> P
  SW[(sweeps)] --> P
  P --> D[(scorecard + dashboard.html)]
```

1. The factory derives one seed for each task from the run seed, the family name and the task index.
2. The family `sample` step draws the parameters. It raises `Reject` when a scene is ambiguous. The factory then tries again with a new seed (60 attempts at most).
3. The `render` step draws the PNG and returns a trace of what was drawn.
4. The `ask` step writes the question and computes the answer key from the parameters.
5. The validator recomputes the answer from the trace only, rebuilds the task from its seed, tests the checker and checks the fairness guards.
6. The evaluator sends the image and prompt to each model and scores the reply.
7. The reporter joins tasks, responses, validation and sweeps into the scorecard and the dashboard.

### 1.4 Design decisions

| Decision | Reason |
|---|---|
| Answer from parameters, proof from the trace | Two separate paths must agree. A bug in one path shows as a V1 failure. |
| Seeded, byte-identical rebuild | Any task can be checked again later. Two model versions see the same dataset. |
| Files, not a database | No setup. The run folder is the submission evidence. |
| One adapter interface | A new model provider needs about 20 lines. |
| Response cache | An interrupted run costs nothing to resume. No call is paid twice. |
| Static HTML dashboard | Opens offline. Images are embedded. No server to host. |

### 1.5 Deployment options

| Option | When to use | Extra AWS cost |
|---|---|---|
| Laptop with AWS credentials | Normal use. 330 tasks per model. | None besides Bedrock calls |
| EC2 or Cloud9 in the Bedrock region | Large runs or a shared team box | Instance hours only |
| AWS Batch or Step Functions with S3 | Thousands of tasks, many models, nightly regression | S3, compute, CloudWatch (small) |

The code needs no change for the first two options. The third needs the run folder on S3 or on EFS.

## 2. Low-level design

### 2.1 File layout

```
vtf/
  __main__.py      CLI and the demo pipeline
  core.py          Question, Task, Family base class, Reject, seeds, hashes
  render_utils.py  matplotlib setup, colours, label pools
  pil_utils.py     Pillow drawing, shapes, id-mask canvas
  families/        11 families, one file each
  factory.py       build_one, generate, load_tasks
  validate.py      validate, positives, negatives, render_md
  checker.py       extract_span, parse_number, parse_time, match_label, score
  models.py        build_prompt, adapters, make_model, call_with_retry
  baselines.py     PixelBaseline
  evaluate.py      evaluate
  sweep.py         run_sweep
  report.py        aggregate, failure_kind, wilson, scorecard_md, dashboard_html
tests/test_pipeline.py
docs/
samples/demo/
```

### 2.2 Family interface

```python
class Family:
    name: str
    description: str
    qtypes: list[str]
    sweeps: dict          # knob -> values

    def sample(self, rng, difficulty, trap, overrides=None) -> dict   # params
    def render(self, params, path) -> dict                            # trace
    def ask(self, params, trace, rng, qtype) -> Question
    def solve(self, trace, qtype, qargs) -> Any                       # independent answer
    def tags(self, params) -> list                                    # trap kinds
```

Rules for a family:

- `sample` and `ask` may raise `Reject`.
- `render` must read the trace back from matplotlib artists or from pixels. It must not copy the parameters.
- `solve` may use the trace and `qargs` only.

### 2.3 Data schemas

**Task** (one line in `tasks.jsonl`):

| Field | Type | Meaning |
|---|---|---|
| `task_id` | str | Family name and index, for example `calendar-0029` |
| `family`, `qtype`, `difficulty` | str | Task class |
| `trap` | bool | Trap mode on |
| `tags` | list | Trap kinds used |
| `seed` | int | Seed that rebuilds the task |
| `question`, `answer` | str, any | Text and key |
| `answer_type` | str | `int`, `number`, `time`, `label` or `text` |
| `tolerance` | dict | Allowed error: `abs`, `rel` or `minutes`. Empty means exact. |
| `choices` | list or null | Valid labels |
| `qargs` | dict | Question arguments, requested question type, overrides |
| `params`, `trace` | dict | What was planned, what was drawn |
| `image`, `image_sha`, `params_sha` | str | PNG path and hashes |

**Response** (one line in `responses/<model>.jsonl`):

| Field | Meaning |
|---|---|
| `task_id`, `model` | Keys |
| `prompt`, `response` | Exact text sent and received |
| `parsed`, `parse_mode` | Value read, and the rule used (`answer_line`, `fallback_last_line` or `empty`) |
| `correct`, `reason` | Score and the reason |
| `latency_s`, `usage` | Time and token counts from the provider |
| `error` | Provider error, if any. Failed calls are not cached, so a rerun retries them. |
| `is_mock`, `simulated` | Marks rows that are not real model results |

### 2.4 Model adapter interface

Every adapter has `name` and one of two methods:

```python
def ask(self, image_bytes: bytes, prompt: str) -> tuple[str, dict]       # real models
def ask_task(self, task, image_bytes, prompt) -> tuple[str, dict]        # baselines and mocks
def supports(self, task) -> bool                                         # optional
```

`make_model(spec)` maps a spec string to an adapter:

| Spec | Class | Transport |
|---|---|---|
| `bedrock:<model-id>` | `BedrockModel` | boto3 `bedrock-runtime` Converse, PNG bytes, temperature 0, 600 output tokens at most |
| `openai:<model>` | `OpenAICompatModel` | HTTPS POST `/chat/completions`, image as a data URL |
| `anthropic:<model>` | `AnthropicModel` | HTTPS POST `/v1/messages`, image as base64 |
| `cv:pixel` | `PixelBaseline` | Local numpy and scipy |
| `mock:oracle`, `mock:random` | `MockModel` | Local |

`call_with_retry` retries 4 times with back-off of 2, 4 and 8 seconds.

### 2.5 Validator

| Check | Function | Pass rule |
|---|---|---|
| V1 | `family.solve(trace)` against `answer` | Equal, relative error 1e-6 or less (clock: within tolerance) |
| V2 | `build_one` with the stored seed | Same params hash, question, answer and PNG hash |
| V3 | `positives(task)`, `negatives(task)` through `score` | All positives correct, all negatives wrong |
| V4 | Guard metrics in the trace | Each metric meets its rule |
| V5 | Image hashes, answer counts | No duplicates; majority-guess score is reported |

### 2.6 Checker

1. `extract_span` takes the text after the last `ANSWER:`. If there is none, it takes the last non-empty line.
2. The parser for `answer_type` reads the value: `parse_number` (digits and number words), `parse_time` (12 h and 24 h), `match_label` (exactly one choice) or `norm_text`.
3. `score` compares the value with the key and the tolerance and returns `Score(correct, parsed, parse_mode, reason)`.

### 2.7 Reporter

- `aggregate` groups responses by model, family, difficulty, trap kind and question type.
- `wilson` gives the 95% interval for each accuracy.
- `failure_kind` puts each wrong answer into one class.
- `dashboard_html` writes one HTML file with embedded thumbnails, the leaderboard, the heatmap, the trap analysis, the sweep curves and a failure gallery.

### 2.8 Concurrency and failure handling

- The evaluator uses a thread pool (`--workers`, default 4) for real models.
- One lock guards the append to the response file.
- A failed call is written with its error and is not cached. The next run retries it.
- The factory never writes a task that fails its guards.

### 2.9 Security

- The tool reads API keys from the environment or from the AWS credential chain. It writes no key to disk.
- The run folder holds only synthetic images and model replies.
- The dashboard is a static file with no scripts from other hosts.
