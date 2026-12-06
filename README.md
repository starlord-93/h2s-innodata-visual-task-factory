# Visual Task Factory

Visual Task Factory generates visual questions with answers that are correct by construction. It then tests how accurately multimodal AI models read images, and it shows where they fail.

The system draws every image from known values. It computes the answer from the same values. A validator then reads the drawn image back and proves that the image shows those values.

Entry for the Innodata AI Hackathon, Challenge 02: Visual Task Factory.

**Documentation:** [Technical write-up](docs/TECHNICAL.md) · [Architecture (HLD and LLD)](docs/ARCHITECTURE.md) · [Cost estimate](docs/COST.md) · [Sample validation report](samples/demo/validation_report.md)

**Live dashboards:** [Gemini results](https://starlord-93.github.io/h2s-innodata-visual-task-factory/samples/gemini/dashboard.html) · [Offline demo](https://starlord-93.github.io/h2s-innodata-visual-task-factory/samples/demo/dashboard.html) · [Architecture](https://starlord-93.github.io/h2s-innodata-visual-task-factory/docs/architecture.html)

## Results

Two Google Gemini models, all 330 tasks (11 families, 99 trap tasks), seed 7. Full scorecard: [samples/gemini/scorecard.md](samples/gemini/scorecard.md).

| Model | Overall (95% CI) | Clean | Trap | Easy | Medium | Hard | Weakest families |
|---|---|---|---|---|---|---|---|
| Gemini 3.1 Flash Lite | 90.0% [86-93] | 93.9% | 80.8% | 95.5% | 90.9% | 83.6% | clock 70%, grid_map 70% |
| Gemini 3.5 Flash Lite | 88.8% [85-92] | 93.1% | 78.8% | 93.6% | 89.1% | 83.6% | clock 63%, grid_map 63% |

- Trap images cost both models 13 to 14 points. Accuracy falls 10 to 12 points from easy to hard tasks.
- Clock reading and grid-map paths are the hardest skills. The most common failure kinds are large numeric errors and hour-hand misreads.
- The newer model is not more accurate on this set: the confidence intervals overlap.

## What it does

1. **Generates** synthetic images and questions in 11 task families, with 45 question types, 3 difficulty levels and a trap mode.
2. **Verifies** every answer key with 5 automatic checks (see [Validation](#validation)).
3. **Evaluates** models through one interface: Amazon Bedrock, any OpenAI-compatible endpoint, the Anthropic API, a pixel-only computer-vision baseline and offline mock models.
4. **Reports** a scorecard with confidence intervals, a failure taxonomy, a trap analysis, breaking-point curves and a static HTML dashboard.

## Task families

| Family | Example question | Trap mode |
|---|---|---|
| `bar_chart` | Which category has the highest value? How many times larger is A than B? | near-equal bars, truncated axis, legend-only labels, 14 to 18 bars |
| `line_chart` | In which month is the value highest? In how many months did it increase? | log scale, dual y-axis, look-alike line colours |
| `pie_chart` | Which slice is the biggest? What percentage is X? | near-equal slices, look-alike colours, 10 to 12 slices |
| `scatter_plot` | How many points are there? How many have x greater than 40? | overlapping markers, 35 to 50 points |
| `table` | What is the Q3 value for Store 12? Which store has the highest Q4? | 13 x 6 dense table, row names such as Store 12, Store 21, Store 1 |
| `counting` | How many red triangles are in the image? | occlusion, look-alike colours, size jitter |
| `clock` | What time does the clock show? | minute 52 to 58 (hour hand near the next numeral), hands of similar length, second hand |
| `spatial` | Is the blue square to the left of the red circle? Which object is closest to the green star? | near ties, all objects share one shape |
| `grid_map` | What is the minimum number of moves from S to G? What is in cell C4? | long detours, half the coordinate labels removed |
| `ocr_text` | What is the serial number printed on the label? | look-alike characters (0/O, 1/I, 5/S, 8/B), rotation, noise lines |
| `calendar` | On which day of the week is the 17th? What is the date of the third Friday? | week starts on Sunday, circled dates that fall on weekends |

Run `python -m vtf families` to list all question types.

## Quick start

Requirements: Python 3.10 or later.

1. Install the dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Run the offline demo. It needs no API key:
   ```bash
   python -m vtf demo --out runs/demo
   ```
3. Open `runs/demo/dashboard.html` in a browser.

The demo generates 330 tasks, validates them, scores 3 offline models, runs 3 breaking-point sweeps and writes the reports. It takes about 2 minutes on a laptop.

## Run real models

Each model spec has the form `kind:model-id`. You can add a display name: `gemini-flash-lite=openai:gemini-3.1-flash-lite`.

### Google Gemini (used for the results above)

Create an API key in Google AI Studio. The free tier is enough for a full run. Gemini serves an OpenAI-compatible endpoint, so no extra adapter is needed:

```bash
export OPENAI_API_KEY=<your Gemini API key>
export OPENAI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
python -m vtf generate --out runs/main --n 30
python -m vtf validate runs/main
python -m vtf evaluate runs/main --workers 2 \
  --model "gemini-3.1-flash-lite=openai:gemini-3.1-flash-lite" \
  --model "gemini-3.5-flash-lite=openai:gemini-3.5-flash-lite"
python -m vtf report runs/main
```

On Windows PowerShell, set the variables with `$env:OPENAI_API_KEY="..."` and `$env:OPENAI_BASE_URL="..."`.

The free tier limits requests per minute. Calls that fail with HTTP 429 are not scored. Run the same `evaluate` command again, with `--workers 1`, to retry only those calls.

### Amazon Bedrock

1. Enable model access for the vision models in the Bedrock console.
2. Set your AWS credentials and region:
   ```bash
   export AWS_PROFILE=your-profile      # or AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY
   export AWS_REGION=us-east-1
   ```
3. Run the evaluation. Use model IDs or inference profile IDs that your account can call:
   ```bash
   python -m vtf generate --out runs/main --n 30
   python -m vtf validate runs/main
   python -m vtf evaluate runs/main \
     --model "nova-lite=bedrock:amazon.nova-lite-v1:0" \
     --model "nova-pro=bedrock:amazon.nova-pro-v1:0" \
     --model "llama4-maverick=bedrock:us.meta.llama4-maverick-17b-instruct-v1:0"
   python -m vtf report runs/main
   ```

The harness uses the Bedrock Converse API, so one adapter works for every Bedrock vision model. Amazon Nova and Meta Llama need no AWS Marketplace subscription. Llama models are called through their `us.` cross-region inference profile IDs.

If every call fails with `Error 002: Access to Bedrock models is not allowed for this account`, the account has an account-level restriction. Only AWS Support can remove it.

### OpenAI-compatible endpoints

```bash
export OPENAI_API_KEY=...
export OPENAI_BASE_URL=https://api.openai.com/v1   # or a vLLM, Ollama, OpenRouter or Gemini-compatible URL
python -m vtf evaluate runs/main --model openai:gpt-4o-mini
```

### Anthropic API

```bash
export VTF_ANTHROPIC_API_KEY=...
python -m vtf evaluate runs/main --model anthropic:<model-name>
```

### Breaking-point sweeps

A sweep changes one knob and keeps all other settings the same. The curve shows the point where a model stops seeing correctly.

```bash
python -m vtf sweep runs/main --family bar_chart --knob gap_pct --model nova-pro=bedrock:amazon.nova-pro-v1:0
python -m vtf sweep runs/main --family counting --knob n --model nova-pro=bedrock:amazon.nova-pro-v1:0
python -m vtf sweep runs/main --family scatter_plot --knob n --model nova-pro=bedrock:amazon.nova-pro-v1:0
```

### Cost and repeat runs

A full run on the Gemini free tier costs nothing. On Bedrock, one full run costs less than USD 3 per model for most vision models. See [docs/COST.md](docs/COST.md).


- The harness writes every raw response to `responses/<model>.jsonl`. A repeat run sends only the tasks that have no saved response, so an interrupted run continues where it stopped.
- Use `--limit 50` or `--families bar_chart clock` to test a model on a small set first.
- One full run is 330 calls per model. Each call sends one 640 x 480 PNG image and asks for at most 600 output tokens.

## Validation

`python -m vtf validate <run>` runs 5 checks on every task and writes `validation_report.md` and `validation_report.json`. The command exits with code 1 if one check fails.

| Check | What it proves |
|---|---|
| V1 trace agreement | A separate solver reads the values back from the drawn figure or from the image pixels and recomputes the answer. The result must equal the answer key exactly. |
| V2 determinism | The validator rebuilds each task from its seed. The parameters, question, answer and PNG bytes must be identical. |
| V3 checker self-test | The checker must accept the correct answer in 3 or 4 phrasings. It must reject answers just outside the tolerance and every wrong choice. |
| V4 fairness | Legibility guards must hold. Examples: the two longest bars differ by at least 3 px, each object keeps at least 55% of its area visible, table text fits its cell. |
| V5 dataset health | No duplicate images. The report gives the score of a model that always gives the most common answer for each question type. |

The test suite also includes a mutation test. It changes answer keys on purpose and checks that the validator detects every change:

```bash
python -m pytest -q
```

## How answers are scored

- The prompt asks the model to end with the line `ANSWER: <value>`. If that line is missing, the checker reads the last line and records the fallback.
- Integers must match exactly. Numbers that the model must read from an axis have a tolerance that the task stores and the report shows.
- Times accept `2:58`, `02:58`, `2:58 PM` and `14:58`. An error of exactly one hour is wrong.
- Labels must name exactly one choice. An answer that names two choices is wrong.
- Text answers ignore spaces and dashes. Look-alike characters such as `0` and `O` are different.

The scorecard puts each wrong answer into one failure kind, for example `off_by_one`, `near_miss`, `hour_hand_misread`, `lookalike_characters`, `wrong_choice` or `unparseable`.

## Outputs of a run

```
runs/<name>/
  images/                  PNG images, 640 x 480
  tasks.jsonl              one task per line: question, answer, tolerance, parameters, trace, seed, hashes
  manifest.json            counts by family, question type, difficulty and trap
  validation_report.md     V1 to V5 results
  responses/<model>.jsonl  prompt, raw response, parsed answer, score, latency, tokens
  sweeps/                  breaking-point datasets and curves
  scorecard.md / .json     accuracy with 95% intervals, by family, difficulty, trap kind and failure kind
  dashboard.html           single-file report with images
```

## Sample outputs

`samples/demo/` contains a complete offline run. Open `samples/demo/dashboard.html`. The models in that run are:

- `mock-oracle` reads the answer key. It must score 100%. This proves that the checker and the report work.
- `mock-random` guesses. It gives the chance level.
- `cv-pixel-baseline` reads only the image pixels with colour segmentation and connected components. It answers counting questions only.

The demo run contains no results from AI models.

`samples/gemini/` contains the scorecard, dashboard and validation report of the Gemini run in [Results](#results).

## Project layout

```
vtf/
  families/      one file per task family: sample, render, ask, solve
  factory.py     seeded generation, balancing and rejection of unfair samples
  validate.py    checks V1 to V5
  checker.py     answer extraction and scoring
  models.py      model adapters and the prompt
  baselines.py   pixel-only computer-vision baseline
  evaluate.py    parallel, cached evaluation
  sweep.py       breaking-point sweeps
  report.py      scorecard and dashboard
tests/           pytest suite, including the mutation test
docs/TECHNICAL.md     design and validation write-up
docs/ARCHITECTURE.md  HLD and LLD (diagrams in docs/architecture.html)
docs/COST.md          Bedrock cost estimate per model
```

## Add a task family

1. Create a class in `vtf/families/` that extends `Family`.
2. Write 4 methods: `sample` (draw parameters from a seeded RNG), `render` (draw the image and return a trace of what was drawn), `ask` (build the question and the answer key from the parameters) and `solve` (recompute the answer from the trace only).
3. Raise `Reject` in `sample` or `ask` when a scene is ambiguous. The factory then draws a new scene.
4. Add the class to `vtf/families/__init__.py`.
5. Run `python -m vtf validate` on a new run. V1 to V5 then check the new family.

## Licence

MIT. See [LICENSE](LICENSE).
