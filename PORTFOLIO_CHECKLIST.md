# HiddenEdge publication checklist

## Completed

- [x] Outcome-oriented English README.
- [x] English architecture, causal, data, model, and reproducibility documentation.
- [x] Transparent AI-assisted-development statement.
- [x] Public-copy allowlist: `src/`, `scripts/`, `tests/`, `docs/`, README, requirements, and `.gitignore`.
- [x] Private data and generated artifacts excluded through `.gitignore`.
- [x] Frozen July 2023 audit completed without retraining V7.
- [x] Final audit metrics kept separate from leave-one-session-out model metrics.

## Before publishing on GitHub

- [ ] Remove local caches such as `__pycache__`.
- [ ] Run tests and verification in a clean environment.
- [ ] Confirm that no absolute paths, personal names, account data, raw CSV/Parquet files, private PNG files, or serialized models are tracked.
- [ ] Choose a code license. Keep the repository unlicensed if you do not want to grant reuse rights yet; otherwise review MIT or Apache-2.0.
- [ ] Add two to four synthetic or explicitly approved, de-identified example images.
- [ ] Create the repository from this clean folder, not from the private project root.
- [ ] Inspect `git status` and the staged file list before the first push.

## Interview narrative

1. Translate tacit visual expertise into auditable rules.
2. Structure M1 data and expert feedback with strict temporal handling.
3. Combine a causal generator, learned selector, and evolving trendline families.
4. Hold out entire sessions; never use a random row split.
5. Report useful out-of-sample agreement without making profitability claims.
6. Analyze ranges, volatility, missing candidates, ambiguous geometry, and calendar exceptions.
7. Disclose AI-generated implementation under human domain direction.

## Safe claim

“I directed and evaluated a human-in-the-loop system that converts discretionary chart-reading knowledge into causal, ranked, and auditable trendline proposals.”

Do not claim that this is a production-ready or demonstrably profitable autonomous trading bot.

