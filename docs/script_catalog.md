# Script catalog

## Entry points

| Script | Purpose |
|---|---|
| `scripts/build_trendline_v6_dataset.py` | Build structured candidate and feedback tables from compatible local inputs. |
| `scripts/train_trendline_selector_v7.py` | Train and evaluate V7 selectors with session-grouped validation. |
| `scripts/infer_trendlines_day_v7.py` | Run causal, session-level V7 inference and render audit outputs. |
| `scripts/run_portfolio_pipeline.py` | Orchestrate verification, build, training, and reporting stages. |

## Core package

| Module | Purpose |
|---|---|
| `trendline.py` | Trendline geometry and shared primitives. |
| `trendline_engine.py` | Base candidate-generation logic. |
| `trendline_engine_v6.py` | Evolving families, filters, and later geometric rules. |
| `teacher_ranker.py` | Feature construction, ranker loading, and scoring. |
| `entry_rules.py` | Directional and causal entry constraints. |
| `trade_outcomes.py` | Post-entry outcome measurement. |
| `exit_management.py` | Causal exit-policy experiments. |
| `exit_model.py` | Learned exit-model utilities. |
| `manifest.py` | Dataset and artifact metadata helpers. |
| `settings.py` | Project path and configuration helpers. |

## Tests

The public tests cover trendline generation, ranking utilities, trade outcomes, and exit management. They are engineering checks, not financial-performance validation.

