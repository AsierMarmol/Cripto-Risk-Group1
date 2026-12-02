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
| ML | `average_precision`, equal-weight mean across BTC, ETH and SOL | Past-60-candle realized volatility on the same validation rows: 0.408660 | At least 1.20 × benchmark (0.490392); released Linux model 0.515145 (+26.06%) |
| Operational | Live latency, freshness and cost per prediction | Classroom API supports historical replay | Measure costs and agree operating limits before operational use |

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

The classroom API serves an uncalibrated risk score for historical replay. The live health endpoint identifies its commit and model. [Render health](https://cripto-risk-group1.onrender.com/health) · [Released model training run](https://wandb.ai/asiermarmol-ie-university/crypto-volatility/runs/maixx649) · [DVC storage](https://dagshub.com/AsierMarmol/cripto-risk-group1) · [GitHub releases](https://github.com/AsierMarmol/Cripto-Risk-Group1/releases)

From the repository root, run the live smoke test for `v2.0.1`. It checks the deployed version and submits the committed BTC example.

```sh
python scripts/smoke_test.py --url https://cripto-risk-group1.onrender.com --expect-commit 53aac7c7903e588ed9554a224be2a81c86ff13d7 --expect-model-version crypto-volatility-model:v1 --timeout 180
```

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

On macOS, Windows or Linux, create the environment from `environment.yml`:

```sh
conda env create -f environment.yml
conda activate crypto-volatility-mlops
```

In VS Code, run **Python: Select Interpreter** and choose the environment you just activated. Open a new terminal and run `python -c "import sys, numpy, pandas, fastapi; print(sys.executable, numpy.__version__, pandas.__version__)"`. The interpreter path should point to that same environment. If the editor reports a missing import, check this selection and the installed dependencies before changing the source.

CI and Docker install the exact Linux x86-64 versions from `conda-lock.yml`. To rebuild them on Linux, with conda-lock 4.1.0 available:

```sh
conda-lock install --name crypto-volatility-mlops conda-lock.yml
```

`environment.yml` pins the libraries that shape the saved model. After editing it, run `conda-lock -p linux-64 -f environment.yml` and commit both files together.

## Get the data

The 54 monthly CSVs (about 362 MB) live on DagsHub. Git keeps one DVC pointer per asset: `data/raw/BTCUSDT.dvc`, `ETHUSDT.dvc` and `SOLUSDT.dvc`. The shared remote is in `.dvc/config`.

Create an access token in your DagsHub user settings. Set your own username once, then enter the token without showing it. In a macOS zsh terminal, replace `your-dagshub-username` and run:

```sh
dvc remote modify dagshub --local auth basic
dvc remote modify dagshub --local user your-dagshub-username
read -rs "T?DagsHub token: " && dvc remote modify dagshub --local password "$T"; unset T
dvc pull
```

In another shell, pass the token to the same `password` setting without saving it in the shell history. Credentials go to `.dvc/config.local`, which Git ignores. Never commit or share that file.

From a fresh checkout, a grader can check read access with their own DagsHub account by fetching the evaluation manifest.

```sh
dvc pull data/evaluation/manifest.json.dvc
```

A successful pull places the checksummed file at `data/evaluation/manifest.json`. An HTTP 401 or 403 from DagsHub means the data access check still needs attention.

`dvc status` compares the local files with the recorded fingerprints. Do not open and save a CSV, because that changes its fingerprint; `dvc checkout` restores it. The loader also accepts archives in another folder through `ML_RAW_DIR`, but DVC does not track that folder. [Raw data layout](data/raw/README.md)

## Run

After `dvc pull`, run the whole pipeline through DVC:

```sh
dvc repro
```

DVC starts `src.main` through `scripts.reproduce_pipeline`. The launcher fixes the training thread counts and, on Linux x86-64, the numerical routines used for price logarithms. This matters because near-equal volatility scores can change rank in the last decimal places and the fitted model stores its thread count. To reproduce the committed output checksums, use the locked Linux environment and `dvc repro`. Commit the updated `dvc.lock` with the change that caused it. A failed gate stops the stage before it publishes a new model.

`python -m src.main` uses the repository configuration. A successful gate returns exit code 0 and saves `models/model.joblib`, clean candles, the pre-test selection record, predictions and metrics. A failed gate returns 1, logs the decision and writes `reports/metrics.json` with `artifact: null`. Previous outputs may still exist. Read the current report before loading a model. Logs append to `logs/pipeline.log`.

Run `python -m flake8 --isolated --max-line-length=120 --extend-ignore=E203 src tests` for the course lint check. Use the notebooks for the research comparison and modular replay. [Tests](tests/README.md) · [Notebook instructions](notebooks/README.md)

## Tracking and registry

Set `WANDB_ENTITY` and your private `WANDB_API_KEY` in the ignored `.env`. Run `python -m src.main` with `WANDB_MODE=online` to log the training revision, configuration, per-asset and mean AP, benchmark, gate and final-period diagnostics. Each available committed DVC pointer supplies an asset checksum. Missing pointers are recorded as null. The run also records a fingerprint of the SHA-256 manifest of the files actually read.

Only a passing validation run publishes a model artifact. A reviewer checks the gate, chooses a concrete version of `crypto-volatility-model` and assigns the `prod` alias in W&B. The model remains uncalibrated. With `WANDB_ENTITY` and `WANDB_API_KEY` available in the shell, run `python scripts/fetch_prod_model.py` to download that alias, verify its SHA-256 and print the resolved `MODEL_VERSION`. Use `--output` to download to a separate file for verification.

## API

`src/api.py` loads `models/model.joblib` once and scores through `src/candle_contract.py`. It serves **historical replay** with an uncalibrated ranking score. It is not a probability or a live alert. After a passing run:

```sh
uvicorn src.api:app --reload
```

Open http://127.0.0.1:8000/docs, or send the committed sample (the last 60 BTCUSDT candles of September 2026). On Windows PowerShell write `curl.exe`:

```sh
curl http://127.0.0.1:8000/predict -H "Content-Type: application/json" --data "@scripts/sample_request.json"
```

| Endpoint | Answer |
| --- | --- |
| `GET /health` | 200 with `status`, `model_loaded`, `model_version` and `git_commit`; 503 when no model is loaded |
| `POST /predict` | `symbol`, `risk_score` (0 to 1), `decision_time`, `horizon_minutes` (15), `model_version` and `git_commit` |
| `GET /` | Redirect to `/docs` |

A request holds `symbol` (BTCUSDT, ETHUSDT or SOLUSDT) and exactly 60 consecutive completed one-minute candles, oldest first. Each candle holds `open_time` (ISO 8601 with a timezone), `open`, `high`, `low`, `close`, `volume` and `trades`. Extra fields are rejected.

| Code | Meaning |
| --- | --- |
| 422 | Broken schema or candle rule, such as 59 candles, a missing minute or a negative price |
| 503 | Model not loaded: run the pipeline first |
| 500 | Unexpected error; details are in the service log only |

Every response carries an `X-Correlation-ID` header, logged with the path, status and latency. Check a running service with `python scripts/smoke_test.py --url http://127.0.0.1:8000`. It exits with 1 when a check fails. [Input contract](data/inference/README.md)

### Inference monitoring

`src/monitoring.py` keeps each successful `/predict` answer as one prediction record. A request that gets 422, 503 or 500 creates no record. When 20 records are waiting, a background thread uploads them as the `inference_logs` table of a new W&B run with job type `inference-batch`. Records still waiting at shutdown are uploaded too. A lock keeps concurrent requests from losing or repeating a record. Uploads never delay or change a prediction.

| Column | Meaning |
| --- | --- |
| `correlation_id` | The response's `X-Correlation-ID`, also in the service log line with path, status and latency |
| `logged_at` | UTC time the service answered |
| `decision_time`, `symbol`, `risk_score`, `horizon_minutes` | The prediction, as returned |
| `model_version`, `git_commit` | The concrete W&B model and the release commit, as in `/health` |

Monitoring is off unless `WANDB_MODE` is `online` or `offline`. It stays off in CI and tests, and the API serves normally without it. To switch it on in Render, open the service's **Environment** settings, add the following and redeploy:

| Variable | Value |
| --- | --- |
| `WANDB_MODE` | `online` |
| `WANDB_ENTITY` | `asiermarmol-ie-university` |
| `WANDB_API_KEY` | The team's W&B key, entered as a secret value in Render only |
| `SSL_CERT_FILE` | `/opt/conda/envs/crypto/ssl/cacert.pem`, the CA bundle used by the W&B uploader in the `v2.0.1` image |

The project comes from `wandb.project` in `config.yaml`. With `online` but no key, the service logs a warning and serves without monitoring. A successful upload logs `Inference upload complete: 20 prediction records`. A failed one logs `Inference upload FAILED` with the count and error, and those records are not retried. In online mode each batch run also records the served model artifact as its input, which links the table to the model's training run.

## Docker

The image holds the locked runtime packages, `config.yaml`, the serving modules and one model. `.dockerignore` is an allow-list. Run the pipeline first so `models/model.joblib` exists, then:

```sh
docker build --platform linux/amd64 --build-arg MODEL_VERSION=local-test --build-arg GIT_COMMIT=$(git rev-parse HEAD) -t crypto-api:local .
docker run -d --platform linux/amd64 --name crypto-api -p 8000:8000 crypto-api:local
python scripts/smoke_test.py --url http://127.0.0.1:8000 --timeout 180 --expect-model-version local-test
docker rm -f crypto-api
```

`/health` reports `MODEL_VERSION` and `GIT_COMMIT` from the build. The service runs as a non-root user and listens on `PORT` (default 8000).

## CI/CD

`.github/workflows/ci.yml` runs on every pull request to `dev` or `main`, on every push to `main`, and from the release workflow.

| Job | What it checks |
| --- | --- |
| `lint` | flake8 |
| `test-and-build` | Locked environment, `dvc pull`, `dvc repro` with the quality gate, tests, at least 90% branch coverage with no skipped tests, image build and container smoke test |

W&B is off in CI, and the model trained there is never published. Each run shows the gate result in its summary and keeps the pipeline log, metrics, coverage and lock as an artifact. The first green run was on [PR #27](https://github.com/AsierMarmol/Cripto-Risk-Group1/actions/runs/46679863627).

Gabriel owns lint, training, tests and image-build CI. Asier owns release-triggered CD. Squash reviewed `feature/*` PRs into `dev`. For release, review `dev` into `main` and create a merge commit. Require `lint` and `test-and-build` on both branches.

## Releases and rollback

Publishing a GitHub Release tagged `vX.Y.Z` from `main` starts [CD - Deploy to Render](.github/workflows/deploy.yml). The [release guard](.github/workflows/release-guard.yml) resolves the tag to its reviewed commit. CD runs CI on that commit, verifies the W&B `prod` download, smoke-tests the image and publishes it to GHCR. Set the repository secret `RENDER_DEPLOY_HOOK_URL` and variable `RENDER_SERVICE_URL` when the Render image-backed service is ready. Make the first GHCR image public, connect Render, then re-run the failed deploy job if it was waiting for those settings.

To roll back or roll forward, open **Actions → CD - Deploy to Render → Run workflow**, select `main`, and enter the previously published tag. The workflow reads the commit and model version from the image and deploys its digest. The smoke test from the selected `main` revision checks that both `/health` and the sample `/predict` response report that commit and model version, including when deploying an older tag. The run summary records the digest and model version. Record the successful run link and observed values for each release.

Follow the [final delivery checklist](docs/DELIVERY_CHECKLIST.md) for graded criteria, milestone owners, outstanding gaps and verification evidence. These checkpoints adapt the course walkthrough to the crypto pipeline. Add the run links, artifact versions, image tags and live service URL as each step is verified. [Course reference](https://github.com/2026-IE-MLOps-Course/3-mlops-CICD)

1. **Release the baseline.** Once CI passes on `main`, publish a release from the reviewed commit. Use these checks when implementing and testing CD:
   - **Tag.** Resolve the release tag to its full commit SHA and check it is an ancestor of `origin/main` before publishing. On 2 December 2026, the release guard accepted a tag on `main` (exit `0`) and rejected a feature-only tag (exit `1`) in a local test. [Release guard evidence](docs/evidence/release-guard.md)
   - **Image.** Resolve `prod` once with the release downloader, verify the artifact checksum, and keep the returned `MODEL_VERSION`. Embed that model and the tag's commit SHA in the image. Start the image locally and run the smoke test against `/health` and a valid 60-candle `/predict` request. Publish this same tested image to GHCR only if the commit, model version and prediction checks pass.
   - **Live service.** Deploy the published image tag to Render. Compare the live `/health` fields `git_commit` and `model_version` with the release SHA and the concrete version captured during the build. Smoke-test `/predict` again and record the deployment run, image tag and observed values.
2. **Compare the candidate.** Make one documented configuration change. Use the same data, chronological splits, training-only label thresholds and 1.20× benchmark rule. Record both W&B run links, per-asset and mean validation AP, and the selection reason. If the evidence supports promotion, assign `prod` to the selected version and release it through the reviewed workflow. If the baseline remains selected, document that decision. Rehearse recovery once two tested application images exist, even if they contain the same model.
3. **Rehearse release recovery.** On 2 December 2026 the team rolled back to `v2.0.0` (`1614055`) and restored `v2.0.1` (`53aac7c`). Both published images served model `v1` and passed the live health and sample prediction checks. The record includes the two image digests, Actions runs and observed commit for each deployment. [Recovery record](docs/evidence/release-recovery.md)
4. **Trace live predictions.** The API returned 20 successful responses for fresh Binance replay windows. All 20 correlation IDs appeared across two W&B runs. A sampled BTC request matched the client receipt, W&B model version and Render log, which recorded HTTP 200 in 95.2 ms. [Prediction trace and training data lineage](docs/evidence/monitoring-trace.md)

## Model card

The classroom release serves `crypto-volatility-model:v1`. Its locked Linux validation macro average precision (AP) was 0.515145 against a 0.490392 gate. On the later October–December snapshot, the released model achieved higher AP than the benchmark for all three assets. [Released model](https://wandb.ai/asiermarmol-ie-university/crypto-volatility/runs/maixx649) · [Later-period results](#octoberdecember-forward-evaluation)

Histogram Gradient Boosting uses BTC, ETH and SOL data. The training period is April 2025 through March 2026, validation is April through June 2026, and the historical final period is July through September 2026. Recorded Windows results follow.

| Asset | Validation model AP | Validation benchmark AP | Historical final model AP | Historical final benchmark AP |
| --- | --- | --- | --- | --- |
| BTCUSDT | 0.599152 | 0.512730 | 0.509162 | 0.363260 |
| ETHUSDT | 0.442872 | 0.328590 | 0.311698 | 0.223243 |
| SOLUSDT | 0.502448 | 0.384659 | 0.422982 | 0.314534 |
| Equal-weight mean | 0.514824 | 0.408660 | 0.414614 | 0.300345 |

The final period has prior analytical exposure. The team closed the calibration review with insufficient evidence to interpret the score as a probability. The score remains uncalibrated for historical replay. Reopen the study before displaying probabilities or using the score for operational alerts. Time savings, operational limits and performance in future markets still need independent evidence. [Calibration review](https://github.com/AsierMarmol/Cripto-Risk-Group1/issues/19)

### Linux release model decision · 2 December 2026

Asier and Gabriel retained the released `crypto-volatility-model:v1` (31 leaves) for historical replay. The 15-leaf candidate, `crypto-volatility-model:v2`, passed the validation gate and slightly improved ETH average precision (AP). Its lower BTC and SOL scores reduced the equal-weight mean AP by 0.001793. Both artifacts produce uncalibrated scores. [Gabriel's approval of the model decision](https://github.com/AsierMarmol/Cripto-Risk-Group1/pull/34#pullrequestreview-6148897638)

| Validation asset | 60-minute benchmark AP | Released v1 (31 leaves) | Candidate v2 (15 leaves) |
| --- | ---: | ---: | ---: |
| BTCUSDT | 0.512730 | 0.599682 | 0.596958 |
| ETHUSDT | 0.328590 | 0.442748 | 0.443061 |
| SOLUSDT | 0.384659 | 0.503005 | 0.500037 |
| **Equal-weight mean** | **0.408660** | **0.515145** | **0.513352** |

Both Linux runs used the same 54 Binance files, DVC input hashes and 393,078 validation rows from April through June 2026. Only the training parameter `max_leaf_nodes` changed. The required mean AP was 0.490392 (1.20 times the benchmark). [Released model run](https://wandb.ai/asiermarmol-ie-university/crypto-volatility/runs/maixx649) · [15-leaf candidate run](https://wandb.ai/asiermarmol-ie-university/crypto-volatility/runs/up1mccm0) · [Linux experiment workflow](https://github.com/AsierMarmol/Cripto-Risk-Group1/actions/runs/46787726826)

### October–December forward evaluation

**The frozen model beat the trailing-volatility benchmark for BTC, ETH and SOL.** Across the three assets, mean AP was **0.589404** for `v1` and **0.477410** for the benchmark, a gain of **0.111994 AP** or **23.46%** relative. The last row sums the counts and gives each asset equal weight in the prevalence and AP means. [Full-precision results](docs/forward_evaluation_results.json)

| Asset | Eligible decisions | High-volatility outcomes | Prevalence | Model AP | Benchmark AP | Relative AP gain |
|---|---:|---:|---:|---:|---:|---:|
| BTCUSDT | 88,682 | 9,334 | 10.53% | 0.666442 | 0.572228 | +16.46% |
| ETHUSDT | 88,682 | 5,406 | 6.10% | 0.541036 | 0.404044 | +33.91% |
| SOLUSDT | 88,682 | 5,528 | 6.23% | 0.560734 | 0.455959 | +22.98% |
| **All three** | **266,046** | **20,268** | **7.62%** | **0.589404** | **0.477410** | **+23.46%** |

Eligible decisions ran from **1 October 2026 00:00 UTC** through **1 December 2026 14:01 UTC**, inclusive. Both rankings used identical rows. At each decision the model saw the last 60 completed candles. The benchmark used the 59 log returns inside that same window. September supplied the initial lookback only. A positive outcome required realized volatility over the next 15 one-minute returns to exceed the asset's original training cutoff. Each asset had 88,696 scheduled minutes. Its last 14 decisions lacked a full future window, and there were zero other exclusions.

The team checked these archives for data quality before model selection. The published [pre-scoring commit](https://github.com/AsierMarmol/Cripto-Risk-Group1/commit/f1dd81b) fixes the model checksum, training cutoffs, snapshot and comparison. The results describe ranking performance on one historical period with overlapping windows. Calibration, analyst time savings and performance in future markets require separate evidence.

To reproduce the study, use the project environment and DVC credentials from **Get the data**, and set `WANDB_ENTITY=asiermarmol-ie-university` with your W&B credentials as described in **Tracking and registry**. Run these commands from the repository root to restore the data, download the exact released model, and score the snapshot.

```sh
dvc pull
python scripts/fetch_prod_model.py --alias v1
python -m scripts.evaluate_forward
```

The evaluator verifies the frozen model, evaluation manifest, 96 evaluation CSVs and three September inputs. It writes the repeatable comparison to `reports/forward_evaluation.json`. [Study lock](docs/forward_evaluation_lock.json) · [Scoring script](scripts/evaluate_forward.py)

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

- **Planned `v2.1.0` — monitoring and recovery evidence.** On `v2.0.1`, all 20 prediction requests across BTC, ETH and SOL returned HTTP 200 and appeared in W&B. One BTC request can be traced by correlation ID from the client receipt through Render to W&B. Live health and sample prediction checks passed after rolling back to `v2.0.0` and again after restoring `v2.0.1`. The selected model for this release is `crypto-volatility-model:v1`. [Prediction trace](docs/evidence/monitoring-trace.md) · [Release recovery](docs/evidence/release-recovery.md)
- **2 December 2026 — `v2.0.1` added prediction monitoring.** Render serves the selected model `crypto-volatility-model:v1` and uploads buffered prediction records to W&B. The team restored this release after testing the rollback to `v2.0.0`. [GitHub release](https://github.com/AsierMarmol/Cripto-Risk-Group1/releases/tag/v2.0.1) · [Deployment workflow run](https://github.com/AsierMarmol/Cripto-Risk-Group1/actions/runs/46937559985)
- **2 December 2026 — `v2.0.0` deployed to Render.** Image `ghcr.io/asiermarmol/cripto-risk-group1:2.0.0` serves `crypto-volatility-model:v1`. The automated release check received HTTP 200 from both `GET /health` and a sample BTC `POST /predict`. Both responses identified commit `161405532e0fa999414c36b76292b7ee1c321206` and model `v1`. [GitHub release](https://github.com/AsierMarmol/Cripto-Risk-Group1/releases/tag/v2.0.0) · [Deployment evidence](https://github.com/AsierMarmol/Cripto-Risk-Group1/actions/runs/46733331756/job/143131275070)
- `v1.0.0` records the first source release. The first-deliverable evidence and original five-person assignments remain in its history.
- PR #18 addressed business and inference feedback. PR #20 introduced the Linux dependency lock.
- The pipeline moved runtime settings to YAML, added persistent logs and began blocking model publication when a run fails its quality gate.
- The first W&B tracking run recorded the `v0` baseline at Git revision `d3594d9`. Its validation macro AP was 0.514824 against a 0.490392 gate. The run fingerprint covered 54 input files before the asset DVC pointers were available. [Original baseline experiment](https://wandb.ai/asiermarmol-ie-university/crypto-volatility/runs/gm3aepnl)
