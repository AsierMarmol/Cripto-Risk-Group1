# Crypto Volatility Early-Warning System

> Test whether a reproducible volatility score helps analysts assess risk faster while meeting the same quality standard.

## 1. Business case

### Context

At the hypothetical crypto fund, the **Head of Market Risk** would fund the pilot and decide on day 10 whether to continue. A Senior Risk Analyst leads two analysts, an independent Risk Manager grades their work, ML support freezes scores, and Asier records the decision. Assume existing tools and limited model-release experience.

### Problem and baseline

Analysts investigate price and volume alerts manually. Assessment time is unmeasured. **Days 1–3:** agree the checklist and critical errors, time four manual practice cases, then introduce the score. **Days 4–7:** replay 20 preselected post-training scenarios across the three assets. For each, one analyst works manually and the other sees the frozen score. Each completes 10 cases per workflow and sees each case once. Balance difficulty and workflow order. Use identical decision-time evidence, exposure briefs and templates. Hide future outcomes.

### Goal and success metrics

| Type | Metric (exact name) | Baseline | Target or threshold |
| --- | --- | --- | --- |
| Business | Median assessment time in seconds, from opening to submission, including score wait and corrections | Median of 20 formal manual assessments; practice cases excluded | By business day 10, assisted median at most 85% of manual median |
| Quality | Mean checklist score and share of usable assessments | Same reviewer and checklist for both workflows | Both measures at least as high as manual; zero critical assisted errors |
| ML | `average_precision`, equal-weight mean across BTC, ETH and SOL | Past-60-candle realized volatility on the same validation rows: 0.408660 | At least 1.20 × benchmark (0.490392); measured model 0.514824 (+25.98%) |
| Operational | Live latency, freshness and cost per prediction | Local replay only | Set limits before serving |

Award one point each for facts and timestamps, interpretation, exposure implications, uncertainty and justified action. A usable assessment scores at least 4/5 with no critical error. Mask workflow labels during review where possible. Retain all failures and rework, exclude scheduled breaks and reviewer queues from timing, and report results by analyst.

### Solution

For BTCUSDT, ETHUSDT or SOLUSDT, a versioned model uses 60 completed one-minute candles to score unusual volatility over the next 15 minutes. During historical replay, analysts see an uncalibrated score, retain decision authority and can use manual review.

### Data

Public Binance Spot archives supply 54 monthly CSVs with 2,367,360 asset-minute candles from April 2025 through September 2026. A positive label requires future volatility above that asset’s training-only 90th percentile. Evaluation is chronological and purges labels crossing split boundaries. The historical final period has prior analytical exposure. Module owners are listed in `TEAM_BRIEF.md`. [Binance archives](https://data.binance.vision/)

### Value, cost and risks

**Proposed budget:** 36 staff hours valued at €1,980 across five roles: coordination 6 h × €30, ML support 10 h × €60, analysts combined 12 h × €50, independent review 6 h × €70, and sponsor 2 h × €90. A 20% reserve adds 7.2 h (€396). Existing equipment gives expected extra cash spending of €0, capped at €100. Total allowance €2,476; rounded ceiling **€2,500**. Rates are illustrative and student time has a notional value.

At 200 assessments/month, an assumed **mean** saving of 1.5 minutes frees 5 analyst hours (€250). After one support hour (€60), net capacity value is €190/month: **13.2 months** to recover the ceiling. A 12-month payback needs at least 215 assessments/month under these assumptions. Measure mean time saved, workload and support effort before deciding. These are estimates of staff capacity.

| Risk | Mitigation |
| --- | --- |
| Bad or stale inputs, misleading scores | Validate candle windows, reject invalid inputs and retain manual review. |
| Recall bias or hindsight | Freeze model and scenarios before sessions, vary order and conceal outcomes. |
| Critical error or weaker assessment quality | Stop the trial and retain manual assessment. |

### Open gaps

Confirm participants, rates, case selection and the start date before timing. On **days 8–10**, grade the 40 assessments and review actual effort and costs. Fund a larger trial only if timing, quality, the ML gate and the owner’s economic case all pass. For safe but inconclusive results, revise and retest on fresh cases. Stop if the workflow is unreliable or the economics are untenable. A student rehearsal supplies practice only. Live deployment requires calibration review and independent future evidence.

## Live links

The source and release history are on [GitHub](https://github.com/AsierMarmol/Cripto-Risk-Group1/releases). The [tracked baseline run](https://wandb.ai/asiermarmol-ie-university/crypto-volatility/runs/gm3aepnl) records the model and validation metrics. The team will add the verified DVC remote and Render service as they become available.

## Quick start

From the repository root, activate the team environment and run the offline tests. Training uses the 54 monthly files. Set up tracking below first, or set `WANDB_MODE=disabled` in your local `.env` for training without an account.

```sh
conda activate crypto-volatility-mlops
python -m pytest --cov=src --cov-branch
python -m src.main --config config.yaml
```

## How the pipeline works

Load Binance archives, normalize UTC opening times, clean and validate candles, and compute the trailing features and forward volatility. Split chronologically and purge labels crossing a split boundary. Fit the per-asset 90th percentiles and the estimator on eligible training rows. Compare validation macro AP with the trailing-60-candle benchmark on the same rows. Only a passing run proceeds to a final-period diagnostic and writes a model.

## Configuration and secrets

`config.yaml` defines paths, schema, windows, dates, estimator, logging and gate. Relative paths resolve from the YAML file. `ML_RAW_DIR` can point to existing archives. Copy `.env.example` to `.env` for local settings. The training CLI reads it at startup and gives existing environment variables priority. For automated runs, set Actions secrets `DAGSHUB_TOKEN` and `WANDB_API_KEY` and variables `DAGSHUB_USER` and `WANDB_ENTITY`. Keep local credentials in ignored files.

## Setup

Create the native environment with `conda env create -f environment.yml`. Use the current file for experiment tracking. The exact Linux x86-64 build for CI and Docker is recorded in `conda-lock.yml`. After editing dependencies regenerate the lock and commit both files.

## Get the data

Place the monthly BTCUSDT, ETHUSDT and SOLUSDT archives under `data/raw/<symbol>/` or set `ML_RAW_DIR`. The loader accepts the original headerless one-minute CSVs. Gabriel will document the tested DVC pull command and remote here. [Raw data layout](data/raw/README.md)

## Run

`python -m src.main` uses the repository configuration. A successful gate returns exit code 0 and saves `models/model.joblib`, clean candles, the pre-test selection record, predictions and metrics. A failed gate returns 1, logs the decision and writes `reports/metrics.json` with `artifact: null`. Previous outputs may still exist. Read the current report before loading a model. Logs append to `logs/pipeline.log`.

Run `python -m flake8 --isolated --max-line-length=120 --extend-ignore=E203 src tests` for the course lint check. Use the notebooks for the research comparison and modular replay. [Tests](tests/README.md) · [Notebook instructions](notebooks/README.md)

## Tracking and registry

Set `WANDB_ENTITY` and your private `WANDB_API_KEY` in the ignored `.env`. Run `python -m src.main` with `WANDB_MODE=online` to log the training revision, configuration, per-asset and mean AP, benchmark, gate and final-period diagnostics. Each available committed DVC pointer supplies an asset checksum. Missing pointers are recorded as null. The run also records a fingerprint of the SHA-256 manifest of the files actually read.

Only a passing validation run publishes a model artifact. A reviewer checks the gate, chooses a concrete version of `crypto-volatility-model` and assigns the `prod` alias in W&B. The model remains uncalibrated. With `WANDB_ENTITY` and `WANDB_API_KEY` available in the shell, run `python scripts/fetch_prod_model.py` to download that alias, verify its SHA-256 and print the resolved `MODEL_VERSION`. Use `--output` to download to a separate file for verification.

## API

Gabriel will publish the tested `/health` and `/predict` interfaces. Local replay already accepts a window of 60 completed candles. [Input contract](data/inference/README.md)

## Docker

Gabriel will document the Linux image build and smoke test once the serving image exists.

## CI/CD

Gabriel owns lint, training, tests and image-build CI. Asier owns release-triggered CD. Squash reviewed `feature/*` PRs into `dev`. For release, review `dev` into `main` and create a merge commit. Require the named CI checks after they have run.

## Releases and rollback

After green CI on `main`, release the reviewed baseline and verify the image, service and concrete model version. Compare a second candidate on identical validation data before deciding on promotion. Record both run links and the selection reason. Exercise rollback and roll-forward with the published image tags, verifying `/health` and a prediction each time. Retain at least 20 traceable predictions, correlation IDs and the monitoring evidence for the course demonstration.

## Model card

Histogram Gradient Boosting uses BTC, ETH and SOL data. The training period is April 2025 through March 2026, validation is April through June 2026, and the historical final period is July through September 2026. Recorded Windows results follow.

| Asset | Validation model AP | Validation benchmark AP | Historical final model AP | Historical final benchmark AP |
| --- | --- | --- | --- | --- |
| BTCUSDT | 0.599152 | 0.512730 | 0.509162 | 0.363260 |
| ETHUSDT | 0.442872 | 0.328590 | 0.311698 | 0.223243 |
| SOLUSDT | 0.502448 | 0.384659 | 0.422982 | 0.314534 |
| Equal-weight mean | 0.514824 | 0.408660 | 0.414614 | 0.300345 |

The final period has prior analytical exposure. The score is uncalibrated. Time savings, operational limits and independent future confirmation remain open. [Calibration review](https://github.com/AsierMarmol/Cripto-Risk-Group1/issues/19)

## Repository structure

| Location | Contents |
| --- | --- |
| `src/`, `tests/` | Configuration, logging, pipeline, inference and automated checks |
| `data/raw/`, `data/processed/`, `data/inference/` | Input inventory, generated clean candles and replay schema |
| `models/`, `reports/`, `logs/` | Local fitted bundle, evaluation and diagnostics |
| `notebooks/`, `docs/figures/` | Research reference, modular walkthrough and figures |
| `config.yaml`, `environment.yml`, `conda-lock.yml` | Runtime settings, environment and Linux lock |

## Team

Asier owns config, logging, quality gate, tracking, CD and release recovery. Gabriel owns the environment, DVC, serving, Docker, CI and monitoring integration. Each reviews the other's PRs. [Team brief and original contributors](TEAM_BRIEF.md)

## Changelog

- `v1.0.0` records the first source release. The first-deliverable evidence and original five-person assignments remain in its history.
- PR #18 addressed business and inference feedback. PR #20 introduced the Linux dependency lock.
- A1 moves runtime settings to YAML, adds persistent logs and prevents failed runs from publishing a new model.
- A2 trained the candidate for the planned first live release (`v2.0.0`) at Git revision `d3594d9`. Validation macro AP was 0.514824 against a 0.490392 gate. The public W&B run records the selected baseline. The release downloader resolved the reviewed `prod` alias to `crypto-volatility-model:v0` and verified its SHA-256. Replay with the downloaded version reproduced one saved historical score per asset. The run fingerprint covers 54 input files. Asset DVC pointers were unavailable at that revision. [Baseline experiment](https://wandb.ai/asiermarmol-ie-university/crypto-volatility/runs/gm3aepnl)
