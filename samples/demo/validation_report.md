# Validation report

Result: **PASSED** on 330 tasks.

| Check | What it proves | Checked | Failures |
|---|---|---|---|
| V1 trace agreement | The answer key equals the answer recomputed from what was actually drawn | 330 | 0 |
| V1 note | Agreements inside the scoring tolerance, not exact (clock minute hand between ticks) | 1 | 0 |
| V2 determinism | Same seed gives the same parameters, question, answer and PNG bytes | 330 | 0 |
| V3 checker, correct phrasings | Correct answers in other formats are accepted | 1299 | 0 |
| V3 checker, wrong answers | Near-miss and wrong-choice answers are rejected | 1147 | 0 |
| V4 fairness | Legibility guards hold (pixel gaps, visible area, text fit) | all | 0 |
| V5 duplicates | No two tasks share an image | 330 | 0 |

## Fairness guards (minimum observed per family)

| Family | Metric | Min | Max | Rule | n |
|---|---|---|---|---|---|
| bar_chart | top_gap_px | 10.74 | 204.07 | 3.0 | 30 |
| bar_chart | top_gap_px_on_argmax | 10.74 |  | 3.0 | 7 |
| clock | minute_hand_isolated | 1.0 | 1.0 | 1.0 | 30 |
| counting | min_visible_frac | 0.821 | 1.0 | 0.55 | 30 |
| grid_map | cells_read_back | 1.0 | 1.0 | 1.0 | 30 |
| scatter_plot | min_center_dist_px | 6.02 | 72.58 | info | 30 |
| table | min_ink | 0.25 | 0.435 | 0.05 | 30 |
| table | all_text_fits | 1.0 | 1.0 | 1.0 | 30 |

## Answer balance

A model that always gives the most common answer per question type would score **30.9%**. Scores near this level show guessing, not seeing.

| Family / question type | Tasks | Distinct answers | Majority-guess accuracy |
|---|---|---|---|
| bar_chart/argmax | 7 | 7 | 0.14 |
| bar_chart/argmin | 4 | 4 | 0.25 |
| bar_chart/compare | 3 | 2 | 0.67 |
| bar_chart/count_above | 5 | 3 | 0.40 |
| bar_chart/diff | 3 | 3 | 0.33 |
| bar_chart/ratio | 4 | 4 | 0.25 |
| bar_chart/value_of | 4 | 4 | 0.25 |
| calendar/count_marked | 11 | 6 | 0.46 |
| calendar/count_weekday | 3 | 2 | 0.67 |
| calendar/nth_weekday | 8 | 4 | 0.38 |
| calendar/weekday_of | 8 | 5 | 0.38 |
| clock/minutes_until_hour | 9 | 8 | 0.22 |
| clock/read_time | 21 | 20 | 0.10 |
| counting/count_color | 4 | 3 | 0.50 |
| counting/count_color_shape | 9 | 3 | 0.44 |
| counting/count_shape | 10 | 6 | 0.30 |
| counting/count_total | 4 | 4 | 0.25 |
| counting/most_common_shape | 3 | 3 | 0.33 |
| grid_map/cell_lookup | 9 | 3 | 0.67 |
| grid_map/count_walls_row | 6 | 3 | 0.50 |
| grid_map/shortest_path | 15 | 10 | 0.20 |
| line_chart/compare_at | 8 | 5 | 0.25 |
| line_chart/count_increases | 4 | 4 | 0.25 |
| line_chart/peak_x | 7 | 5 | 0.29 |
| line_chart/trend | 3 | 1 | 1.00 |
| line_chart/value_at | 8 | 8 | 0.12 |
| ocr_text/count_char | 9 | 2 | 0.89 |
| ocr_text/read_code | 21 | 21 | 0.05 |
| pie_chart/compare | 3 | 2 | 0.67 |
| pie_chart/largest | 15 | 14 | 0.13 |
| pie_chart/percent_of | 6 | 6 | 0.17 |
| pie_chart/smallest | 6 | 6 | 0.17 |
| scatter_plot/correlation | 3 | 1 | 1.00 |
| scatter_plot/count_group | 4 | 4 | 0.25 |
| scatter_plot/count_points | 12 | 9 | 0.25 |
| scatter_plot/count_region | 11 | 10 | 0.18 |
| spatial/above | 9 | 2 | 0.56 |
| spatial/count_right_of | 5 | 3 | 0.40 |
| spatial/extreme | 3 | 3 | 0.33 |
| spatial/left_of | 10 | 2 | 0.60 |
| spatial/nearest | 3 | 3 | 0.33 |
| table/col_sum | 6 | 6 | 0.17 |
| table/count_above | 3 | 2 | 0.67 |
| table/lookup | 11 | 11 | 0.09 |
| table/row_max | 10 | 10 | 0.10 |
