# Scorecard

Accuracy with 95% Wilson interval. Mock and simulated rows test the pipeline; they are not model results.

| Model | Overall | Clean | Trap | Easy | Medium | Hard |
|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | 97.6% [87-100] | 100.0% | 88.9% | 100.0% | 100.0% | 92.3% |
| gemini-3.8-flash | 100.0% [21-100] | 100.0% | - | - | 100.0% | - |

## By family

| Model | bar_chart | calendar | clock | counting | grid_map | line_chart | ocr_text | pie_chart | scatter_plot | spatial | table |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | 97% | - | - | - | - | 100% | - | - | - | - | - |
| gemini-3.8-flash | 100% | - | - | - | - | - | - | - | - | - | - |

## Failure kinds

- **gemini-3.5-flash-lite**: wrong_choice 1
- **gemini-3.8-flash**: none
