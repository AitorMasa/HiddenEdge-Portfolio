# HiddenEdge — Human-in-the-loop trendline detection

HiddenEdge turns discretionary visual analysis of one-minute market charts into a causal, auditable, and reproducible workflow. It generates trendline candidates, learns how an expert ranks them, and processes each session strictly from left to right without using future candles.

> Status: **offline research prototype**. It detects and ranks structures; it is not connected to a broker, does not manage real money, and is not financial advice.

## Main result

The frozen V7 system combines a causal geometric generator, domain constraints for the MA200/direction/angle/trading hours, evolving trendline families, a learned expert-feedback selector, and sequential inference with an audit trail.

Leave-one-session-out evaluation uses 157 reviewed examples from 45 sessions. Every prediction is produced by a model that did not train on the corresponding session.

| Model | ROC AUC | Average precision | Balanced accuracy | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Random Forest | **0.738** | 0.780 | 0.647 | 0.703 | **0.703** | **0.703** |
| Extra Trees | 0.729 | **0.792** | **0.673** | **0.747** | 0.648 | 0.694 |
| Logistic Regression | 0.652 | 0.723 | 0.584 | 0.652 | 0.637 | 0.644 |

Random Forest is retained as the V7 selector by ROC AUC. These are cross-session ranking metrics, not profitability claims.

## Frozen out-of-sample audit

V7 was frozen before opening July 2023. After excluding two calendar-specific sessions, the audit covered 19 eligible sessions and 31 proposed events.

| Audit measure | Result |
|---|---:|
| Sessions with at least one relevant setup found | 16 / 19 (84.2%) |
| Operationally accepted proposals | 27 / 31 (87.1%) |
| Strictly correct trendline geometry | 23 / 31 (74.2%) |
| Usable geometry, including minor adjustments | 28 / 31 (90.3%) |
| Correct direction and context | 28 / 31 (90.3%) |
| Correct causal break/entry among accepted judged events | 26 / 27 (96.3%) |

See the [final-test audit](docs/final_test_audit.md). July feedback was not used to retrain V7.

## Architecture

```mermaid
flowchart LR
    A[M1 candles + MA200] --> B[Causal generator]
    B --> C[Geometric candidates]
    C --> D[Structural features]
    D --> E[V7 selector]
    E --> F[Trendline families]
    F --> G[Sequential engine]
    G --> H[Events and audit trail]
    I[Expert corrections] --> D
    I --> E
```

Rendered charts support human review. The selector consumes candles and structured features; it does not learn from annotation pixels.

## Reproduce the pipeline

```powershell
py -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
py scripts/build_trendline_v6_dataset.py
py scripts/train_trendline_selector_v7.py
py scripts/run_portfolio_pipeline.py --stage verify
```

Offline inference on a locally available session:

```powershell
$env:PYTHONPATH = "src"
py scripts/infer_trendlines_day_v7.py --day 2023-07-03
```

Raw market data, private charts, real trades, feedback records, and serialized models are deliberately excluded from the public package.

## Documentation

- [Project scope](docs/project_scope.md)
- [Architecture](docs/architecture.md)
- [Trading grammar](docs/trading_grammar.md)
- [V7 model card](docs/model_card_v7.md)
- [Data card](docs/data_card.md)
- [Final-test audit](docs/final_test_audit.md)
- [Reproducibility](docs/reproducibility.md)
- [Script catalog](docs/script_catalog.md)
- [AI-assisted development](docs/ai_assisted_development.md)

## Authorship

The project owner supplied the strategy, data, domain rules, labels, visual corrections, evaluation decisions, and product direction. The source code was generated with an AI coding assistant under iterative human direction and review; the owner does **not** claim to have manually authored it. The portfolio demonstrates problem formulation, expert-knowledge transfer, evaluation design, and product direction.

## License and data rights

No redistribution rights are assumed for market history, private images, real trades, or derived datasets. A code license should be selected before publication, independently of any permission to share example data or images.
