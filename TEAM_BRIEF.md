# Team brief
## Project and scientific contract
Business case: README.md section 1; approved and merged into dev via PR #1; shared setup merged via PR #2.
Use case: hypothetical fund's Market Risk Management assesses risk using scores; no automated trades.
Notebook: notebooks/crypto_volatility_ml.ipynb, finalized standalone reference; original source files unchanged.
Target: high_volatility | Problem type: classification | ID: symbol + candle opening UTC time.
Feature groups: numeric: 1/5/15/30 returns, 5/15/30 RV, 59-return benchmark, range/activity ratios, cyclical UTC hour/weekday -> scale for logistic only.
Feature groups: symbol -> one-hot encoding; unsupported symbols are rejected.
Excluded columns: future_rv, high_volatility and timestamps (future leakage/identifiers).
Model: histogram gradient boosting, 100 iterations, 31 leaves, learning_rate .1, min_samples_leaf=100, seed42, early_stopping=False.
Metric: average_precision; exactly BTC/ETH/SOL equal mean; validation >=1.20 x same-row past-60-candle RV benchmark.
Split: train Apr2025–Mar2026; validation Apr–Jun2026; final Jul–Sep2026; UTC decision-time boundaries, label-end purging; no shuffle/stratification.
Validation rules: finite positive OHLC, UTC minute grid, finite nonnegative volume, integer nonnegative trades, valid candle duration; exact duplicates removable, conflicts rejected.
Proposed client pilot (README §1): Head of Market Risk decides on business day 10. Target ≥15% lower median assessment time with both quality measures preserved and zero critical assisted errors. Budget ceiling €2,500. Asier coordinates; client participation and business results are unconfirmed.
## Interfaces and settings
features.py signature: get_feature_preprocessor(numeric_columns,categorical_columns,scale=True); configured windows in config.yaml.
Agreed extra parameters: optional candle roles/rules and loader file-schema settings; optional evaluate group_column/expected_groups; chronological split_settings/time_column/horizon/frequency.
utils.py helpers: load_csv, save_csv, save_model, load_model; private compatibility helpers support implementation tests.
Environment: Python3.12; environment.yml defines the native environment and conda-lock.yml pins the Linux build; use the same interpreter throughout.
Decisions: 60 candles contain 59 returns; y strictly exceeds per-asset eligible-training linear RV90; labels never enter X; risk scores uncalibrated.
Decisions: inference never silently drops rows; raw training-candle cleanup explicitly opts into dropping invalid rows before labels exist.
Decisions: src/config.py loads config.yaml; src/logger.py configures console and file logging. A failed validation gate returns 1 and saves metrics only.
Decisions: final period has prior analytical exposure; time-block rather than independent-row uncertainty is needed if added later.
## First-deliverable assignments and review
Owners (team): utils.py -> Gabriel; reviewer Asier; branch gabrielstec/feature.
Owners (team): load_data.py/clean_data.py -> Gabriel; reviewer Maria Alejandra; branch gabrielstec/feature.
Assigned validation owner: Christian (planned reviewer: Selin). Gabriel authored the original tests (`5ca4b49`) and implementation (`0e48b5d`). Christian opened [PR #7](https://github.com/AsierMarmol/Cripto-Risk-Group1/pull/7), which integrated validation into `dev`.
Owners (team): target.py/features.py/candle_contract.py -> Maria Alejandra with Selin for inference handoff; reviewer Gabriel; branch ale/feature.
Owners (team): train.py/evaluate.py/infer.py -> Selin; reviewer Christian; branch selin/features.
Owners (team): main.py/setup -> Asier; reviewers Gabriel(setup)/Selin(main); branch asier/feature.
Owners (team): notebooks -> Selin; reviewer Asier; branch selin/features.
Decisions: README PR -> team setup -> utils -> load/clean -> validate -> target/features -> model -> main -> notebooks; each waits for prior dev merge.
Decisions: squash reviewed feature/* PRs into dev; use a reviewed dev-to-main merge commit for release.
The first-deliverable team reused member branches across milestones.
Decisions: PRs #10–#13 merged into dev; Selin approved #13; dev d1ae374 reverified; PR #15 merged the first source release from dev into main (b3f4a2c).
First-deliverable snapshot: 150 tests passed; branch coverage99.29%, Pylint9.75, complexityA/max10; actual scores/rows in README; gate pass never approves live use.
After changing dependencies in `environment.yml`, regenerate `conda-lock.yml` and recreate the local environment before tracking training runs in W&B.

## CI/CD ownership and review

| Responsibility | Owner and evidence |
| --- | --- |
| Implementation | Asier handled configuration, logging, the quality gate, W&B tracking and registry, deployment and recovery. Gabriel handled the environment, DVC, the serving API, prediction tracing, Docker and CI. He independently smoke-tested the first live release. [Delivery checklist](docs/DELIVERY_CHECKLIST.md#technical-delivery-order) |
| Final verification and submission | Asier owns clean-checkout reproduction, public access checks, the final live smoke test and the release evidence. Record the tested tag, commit, model version and results under [final release sign-off](docs/DELIVERY_CHECKLIST.md#final-release-sign-off). |
| Pull request approval | A second teammate with write access reviews each release change. For Asier's PRs, Gabriel can provide that approval. Squash feature PRs into `dev` and use a merge commit for `dev` into `main`. |

A passing training gate permits saving an uncalibrated candidate. Registry promotion requires a separate model review. The team selected `crypto-volatility-model:v1` for historical replay. [Model selection](https://github.com/AsierMarmol/Cripto-Risk-Group1/pull/34#pullrequestreview-6148897638)
