# Scorecard

Accuracy with 95% Wilson interval. Mock and simulated rows test the pipeline; they are not model results.

| Model | Overall | Clean | Trap | Easy | Medium | Hard |
|---|---|---|---|---|---|---|
| gemini-3.1-flash-lite | 90.0% [86-93] | 93.9% | 80.8% | 95.5% | 90.9% | 83.6% |
| gemini-3.5-flash-lite | 88.8% [85-92] | 93.1% | 78.8% | 93.6% | 89.1% | 83.6% |

## By family

| Model | bar_chart | calendar | clock | counting | grid_map | line_chart | ocr_text | pie_chart | scatter_plot | spatial | table |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gemini-3.1-flash-lite | 97% | 100% | 70% | 93% | 70% | 100% | 97% | 90% | 83% | 90% | 100% |
| gemini-3.5-flash-lite | 97% | 100% | 63% | 97% | 63% | 93% | 93% | 87% | 87% | 97% | 100% |

## Failure kinds

- **gemini-3.1-flash-lite**: large_numeric_error 11, hour_hand_misread 6, near_miss 5, off_by_one 5, wrong_choice 4, hands_swapped_or_other 1, lookalike_characters 1
- **gemini-3.5-flash-lite**: large_numeric_error 10, wrong_choice 6, unparseable 6, near_miss 5, hour_hand_misread 5, off_by_one 2, minute_hand_misread 1, refusal_or_unsure 1, lookalike_characters 1
