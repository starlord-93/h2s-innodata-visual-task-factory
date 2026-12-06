# Scorecard

Accuracy with 95% Wilson interval. Mock and simulated rows test the pipeline; they are not model results.

| Model | Overall | Clean | Trap | Easy | Medium | Hard |
|---|---|---|---|---|---|---|
| gemini-3.1-flash-lite | 96.3% [82-99] | 100.0% | 83.3% | 100.0% | 100.0% | 88.9% |
| gemini-3.5-flash-lite | 88.0% [84-91] | 92.8% | 76.8% | 94.5% | 87.8% | 82.1% |

## By family

| Model | bar_chart | calendar | clock | counting | grid_map | line_chart | ocr_text | pie_chart | scatter_plot | spatial | table |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gemini-3.1-flash-lite | 96% | - | - | - | - | - | - | - | - | - | - |
| gemini-3.5-flash-lite | 97% | 100% | 62% | 96% | 62% | 92% | 96% | 87% | 85% | 96% | 100% |

## Failure kinds

- **gemini-3.1-flash-lite**: wrong_choice 1
- **gemini-3.5-flash-lite**: large_numeric_error 10, wrong_choice 5, near_miss 5, hour_hand_misread 5, unparseable 4, off_by_one 1, minute_hand_misread 1, refusal_or_unsure 1, lookalike_characters 1
