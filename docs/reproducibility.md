# Reproducibility

## Environment

Use Python 3.11 or newer from the repository root.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
```

## Tests

```powershell
pytest -q
py scripts/run_portfolio_pipeline.py --stage verify
```

## Rebuild and train

Compatible local market and expert-feedback data are required.

```powershell
py scripts/build_trendline_v6_dataset.py
py scripts/train_trendline_selector_v7.py
```

## Inference

```powershell
py scripts/infer_trendlines_day_v7.py --day 2023-07-03
```

## Evaluation protocol

- Keep every session intact.
- Fit on all reviewed sessions except one and predict the held-out session.
- Aggregate out-of-fold predictions for reported LOSO metrics.
- Freeze the selected version before opening the final period.
- Never use final-period corrections to revise the reported frozen model.

July 2023 followed this last rule. Its human audit is documented separately from the LOSO metrics.

## Expected exclusions

Raw data and trained artifacts are intentionally absent. The scripts fail clearly when required local inputs are unavailable; this is preferable to silently substituting synthetic data.

