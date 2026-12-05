# Scorecard

Accuracy with 95% Wilson interval. Mock and simulated rows test the pipeline; they are not model results.

| Model | Overall | Clean | Trap | Easy | Medium | Hard |
|---|---|---|---|---|---|---|
| cv-pixel-baseline | 79.2% [60-91] | 94.4% | 33.3% | 87.5% | 75.0% | 75.0% |
| mock-oracle (mock) | 100.0% [99-100] | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| mock-random (mock) | 10.0% [7-14] | 10.4% | 9.1% | 10.9% | 8.2% | 10.9% |

## By family

| Model | bar_chart | calendar | clock | counting | grid_map | line_chart | ocr_text | pie_chart | scatter_plot | spatial | table |
|---|---|---|---|---|---|---|---|---|---|---|---|
| cv-pixel-baseline | - | - | - | 100% | - | - | - | - | 69% | - | - |
| mock-oracle (mock) | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| mock-random (mock) | 7% | 7% | 0% | 0% | 3% | 23% | 0% | 23% | 7% | 33% | 7% |

## Failure kinds

- **cv-pixel-baseline**: off_by_one 3, large_numeric_error 1, near_miss 1
- **mock-oracle (mock)**: none
- **mock-random (mock)**: large_numeric_error 160, wrong_choice 84, wrong_characters 19, hands_swapped_or_other 13, near_miss 11, minute_hand_misread 6, hour_hand_misread 2, lookalike_characters 2
