# Technical write-up: Visual Task Factory

## 1. Problem

Visual benchmarks built from real images have two problems. People label the answers by hand, so some keys are wrong. Models may have seen the images during training, so a high score can show memory, not sight.

Visual Task Factory removes both problems. It draws every image from parameters that it knows. It computes each answer from those parameters. It then proves, for every task, that the drawn image shows those parameters.

## 2. Pipeline

```
seed -> sample -> render -> ask -> validate -> evaluate -> report
```

1. **Sample.** A family draws scene parameters from a seeded random generator: values, labels, colours, positions and a difficulty level. Trap mode adds one or more named visual tricks.
2. **Render.** matplotlib or Pillow draws a 640 x 480 PNG. The renderer returns a **trace**: the values read back from what was drawn. For charts, the trace comes from the matplotlib artists (bar heights, wedge angles, marker positions). For scenes, it comes from the image pixels or from an object-id mask that is drawn with the image.
3. **Ask.** The family selects a question type, writes the question and computes the answer key from the parameters.
4. **Validate.** Five checks run on every task (section 4).
5. **Evaluate.** Every model gets the same prompt and image through one adapter interface. The harness saves each raw response.
6. **Report.** The scorecard, the trap analysis, the failure taxonomy and the sweep curves go to Markdown, JSON and one static HTML file.

Each task stores its seed, its requested question type and its parameter overrides. The validator can rebuild any task from these values alone.

## 3. Coverage

| Family | Question types | Trap kinds |
|---|---|---|
| bar_chart | argmax, argmin, value_of, diff, ratio, count_above, compare | near_equal, truncated_axis, legend_only, many_bars |
| line_chart | peak_x, value_at, compare_at, trend, count_increases | log_scale, dual_axis, similar_colors |
| pie_chart | largest, smallest, percent_of, compare | near_equal, similar_colors, many_slices |
| scatter_plot | count_points, count_region, count_group, correlation | overlap, dense |
| table | lookup, row_max, col_sum, count_above | dense, similar_names |
| counting | count_color_shape, count_shape, count_color, most_common_shape, count_total | occlusion, similar_colors, size_jitter |
| clock | read_time, minutes_until_hour | near_hour, similar_hands, second_hand |
| spatial | left_of, above, nearest, extreme, count_right_of | near_tie, same_shape |
| grid_map | shortest_path, cell_lookup, count_walls_row | detour, no_labels_half |
| ocr_text | read_code, count_char | confusable, rotation, noise |
| calendar | weekday_of, nth_weekday, count_marked, count_weekday | sunday_start, marked_weekend |

Total: 11 families, 45 question types, 29 trap kinds, 3 difficulty levels.

The task skills are chart reading, table lookup, counting, time reading, spatial relations, path finding, character recognition and date arithmetic. Each trap targets one known weakness of vision-language models, for example the hour hand near the next numeral, the digit 0 and the letter O, or a y-axis that does not start at zero.

### Variation that matters

Variation is controlled, not random noise:

- **Difficulty** changes the number of elements, the gaps between values and the amount of clutter.
- **Trap mode** adds a named trick. The scorecard reports accuracy for each trap kind against the clean tasks of the same family.
- **Sweeps** change one knob and keep everything else fixed. Three sweeps come with the tool: the gap between the two largest bars (30% down to 1%), the number of objects to count (4 to 40) and the number of scatter points (5 to 60). Each sweep gives a breaking-point curve for each model.
- **Balance.** Question types rotate across tasks. The validation report gives the score of a model that always gives the most common answer for each question type (30.9% on the sample run). A real model must score clearly above this level.

## 4. Validation

| Check | Method | Result on the sample run (330 tasks) |
|---|---|---|
| V1 trace agreement | An independent `solve` function recomputes the answer from the trace only. The result must equal the key (relative error 1e-6 or less). The clock family alone allows the scoring tolerance, because its trace comes from a pixel scan. | 330 checked, 0 failures |
| V2 determinism | The validator rebuilds each task from its seed. Parameters, question, answer and PNG bytes must be identical. | 330 checked, 0 failures |
| V3 checker self-test | The checker must accept 3 or 4 correct phrasings of each answer and reject near misses and every wrong choice. | 1299 accepted, 1147 rejected, 0 errors |
| V4 fairness | Legibility guards for each family (table below). | 0 violations |
| V5 dataset health | No duplicate image hashes. Majority-guess score per question type. | 0 duplicates, majority guess 30.9% |

### Fairness guards

A hard task must be hard to see, not impossible to see. The factory rejects a scene and draws a new one when a guard fails:

- **bar_chart**: the two bars that decide argmax or argmin differ by at least 3 px on screen. Tied values are rejected.
- **counting**: every object keeps at least 55% of its area visible after occlusion. The id mask measures this.
- **clock**: the minute hand must be found on the outer ring scan without the hour hand.
- **table**: every cell's text must fit inside its cell.
- **grid_map**: every cell must be read back correctly from the pixels.
- **spatial**: a near tie still has a clear winner by a fixed pixel margin.
- **scatter_plot**: correlation questions need |r| of 0.5 or more. Region counts reject points near the cut line.
- **line_chart** and **pie_chart**: compared values must differ by a visible margin.

### Mutation test

`tests/test_pipeline.py` changes every fourth answer key on purpose. The validator must detect each changed key and no other key. This test proves that V1 can fail, so a pass means something.

## 5. Scoring

The prompt asks for a final line `ANSWER: <value>`. The checker then:

- reads that line, or the last line when it is missing, and records which rule it used,
- parses integers, decimals, number words, times (12 h and 24 h) and labels,
- uses the tolerance stored with each task for values read from an axis,
- marks a label answer wrong when it names more than one choice.

Each wrong answer gets one failure kind: `off_by_one`, `near_miss`, `large_numeric_error`, `wrong_choice`, `hour_hand_misread`, `minute_hand_misread`, `lookalike_characters`, `wrong_characters`, `unparseable` and others. The kind tells a model team what to fix, not only that the model failed.

Accuracy carries a 95% Wilson interval, so small cells do not look more certain than they are.

## 6. Models

| Spec | Adapter |
|---|---|
| `bedrock:<model-id>` | Amazon Bedrock Converse API. One adapter for every Bedrock vision model. |
| `openai:<model>` | Any OpenAI-compatible chat endpoint (`OPENAI_BASE_URL`). |
| `anthropic:<model>` | Anthropic Messages API (`VTF_ANTHROPIC_API_KEY`). |
| `cv:pixel` | Pixel-only baseline: colour segmentation and connected components. It answers counting and scatter-count questions only. |
| `mock:oracle`, `mock:random` | Offline checks of the pipeline. The oracle must score 100%. Random gives the chance level. |

The harness retries with back-off, runs calls in parallel and saves every response. A repeat run skips the tasks that already have a response.

The pixel baseline is a reference point. When a large model scores below a few lines of classic computer vision on counting, the problem is perception, not reasoning.

## 7. Sample results

The `samples/demo` run uses only offline models:

| Model | Accuracy | Note |
|---|---|---|
| mock-oracle | 100.0% | Proves that the checker and the report agree with the keys. |
| mock-random | 10.0% | Chance level. |
| cv-pixel-baseline | 79.2% on 24 tasks | 94.4% on clean tasks, 33.3% on trap tasks. Counting accuracy falls from 100% at 4 objects to 90% at 40. |

These rows test the pipeline. They are not results from AI models. To get those, run the Bedrock, OpenAI-compatible or Anthropic adapters as the README shows.

## 8. Practical use

- **Model selection.** A team can compare candidate vision models on the exact skills its product needs, for example invoice tables or dashboard charts, before it pays for a full integration.
- **Regression testing.** The same seed gives the same dataset, so a new model version gets a fair comparison with the old one.
- **Training data.** The factory can produce any number of verified question-answer pairs with known difficulty, for fine-tuning or for reward models.
- **Data quality.** Every key has a machine proof, so no human labelling is needed and no label errors enter the data.

## 9. Limits

- Images are synthetic. They test perception of charts, tables and simple scenes. They do not test photographs.
- Clock readings come from a pixel scan. V1 accepts agreement within the scoring tolerance for this family only. The sample run had one such case.
- The pixel baseline covers counting questions only.
- The sample run contains no results from AI models, because this build had no model credentials.

## 10. Extend

Add a class in `vtf/families/` with four methods: `sample`, `render`, `ask` and `solve`. Register it in `vtf/families/__init__.py`. V1 to V5 then check the new family with no other change.
