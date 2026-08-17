# Model Card — Trendline Selector V7

## Intended Use

Prioritize causally generated trendline candidates and approximate which ones the expert would retain. It is a research and visual-assistance component, not a direct price predictor or a trading order.

## Evaluation Dataset

- 157 reviewed candidates.
- 45 complete sessions.
- 91 positive and 66 negative examples.
- Geometric and causal-context features.
- Displayed classification threshold: 0.50.

The June 2023 corrections increased context diversity and target difficulty. Therefore, metrics similar to V6 do not indicate a lack of progress: the dataset is larger and contains more difficult negative examples.

## Protocol

*Leave-one-session-out*: to predict a row, the model is retrained without any observations from that row's session. Intervals are estimated using 2,000 resamples of complete sessions.

| Model | ROC AUC | AP | Bal. acc. | Precision | Recall | F1 | MCC |
|---|---:|---:|---:|---:|---:|---:|---:|
| Random Forest | **0.738** | 0.780 | 0.647 | 0.703 | **0.703** | **0.703** | 0.294 |
| Extra Trees | 0.729 | **0.792** | **0.673** | **0.747** | 0.648 | 0.694 | **0.341** |
| Logistic Regression | 0.652 | 0.723 | 0.584 | 0.652 | 0.637 | 0.644 | 0.167 |

Random Forest: TN 39, FP 27, FN 27, TP 64. Bootstrap 95% intervals: ROC AUC 0.649–0.820, AP 0.661–0.891, and balanced accuracy 0.570–0.720.

## Most Influential Random Forest Features

1. `early_anchor_ratio` — 0.118
2. `first_anchor_bars_ago` — 0.107
3. `slope_atr` — 0.092
4. `directional_efficiency_60` — 0.090
5. `angle_degrees` — 0.078
6. `break_distance_atr` — 0.064
7. `min_ma_margin_atr` — 0.050
8. `span_bars` — 0.041

Tree-based feature importance does not express causality or effect direction.

## Limitations

- Small sample from a single expert.
- The classes do not cover every market condition.
- The generator limits what the selector can choose.
- LOSO measures generalization within the reviewed dataset; a completely untouched final test is still required.
- The 0.50 threshold is not calibrated for economic cost.
- There is no prospective validation, slippage, latency, or broker execution.

## Prohibited Uses

- claiming profitability from these metrics;
- trading real capital without paper trading and additional controls;
- presenting ROC AUC as a percentage of winning trades;
- mixing images containing future information into inference inputs.

## Traceability

Training stores the exact CSV SHA-256, out-of-fold predictions, metrics, feature importances, and seed 23 in `artifacts/models/trendline_teacher_v7`. Binary artifacts should not be published by default.
