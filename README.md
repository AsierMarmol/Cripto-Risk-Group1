# Crypto Volatility Early-Warning System

> Test whether a reproducible volatility score helps analysts assess risk faster while meeting the same quality standard.

[Run from a fresh clone](#quick-start) · [Get the data](#get-the-data) · [Use the API](#api) · [Reproduce the later-period evaluation](#octoberdecember-forward-evaluation)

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

Confirm participants, rates, case selection and the start date before timing. On **days 8–10**, grade the 40 assessments and review actual effort and costs. Fund a larger trial only if timing, quality, the ML gate and the owner’s economic case all pass. For safe but inconclusive results, revise and retest on fresh cases. Stop if the workflow is unreliable or the economics are untenable. A student rehearsal supplies practice only. Using the score as a probability or for operational alerts requires calibration review and independent future evidence.

## Live links

[Watch the group presentation (7 min 22 sec)](https://drive.google.com/file/d/1zmo9s4h77tsXss3TMweMPD6iJymEeX7w/view). The recording ends with a live Bitcoin prediction on Render.

The public classroom API scores historical candles. Open the interactive API docs to try the committed sample. The health endpoint identifies the running Git commit and model. [Interactive API](https://cripto-risk-group1.onrender.com/docs) · [Render health](https://cripto-risk-group1.onrender.com/health) · [Sample request](scripts/sample_request.json)

The released container includes its model. The registry records the training run, and DagsHub holds the versioned inputs. [GHCR image](https://github.com/AsierMarmol/Cripto-Risk-Group1/pkgs/container/cripto-risk-group1) · [W&B project](https://wandb.ai/asiermarmol-ie-university/crypto-volatility) · [Released model training run](https://wandb.ai/asiermarmol-ie-university/crypto-volatility/runs/maixx649) · [DVC storage](https://dagshub.com/AsierMarmol/cripto-risk-group1) · [GitHub releases](https://github.com/AsierMarmol/Cripto-Risk-Group1/releases)

The grading release is `v2.1.0` at commit `bc5479c`. It serves the selected model `crypto-volatility-model:v1`. From the repository root, run the smoke test below. It waits for the free Render service to wake up, submits the committed BTC example and prints `SMOKE TEST PASSED` when both responses match the release. [Release](https://github.com/AsierMarmol/Cripto-Risk-Group1/releases/tag/v2.1.0) · [Verification results](docs/DELIVERY_CHECKLIST.md#final-release-sign-off)

```sh
python scripts/smoke_test.py --url https://cripto-risk-group1.onrender.com --expect-commit bc5479cfa0be0c65b4a8ef71c37cc86cb5239d2a --expect-model-version crypto-volatility-model:v1 --timeout 180
```

## Quick start

Install Git and a Conda distribution such as Miniforge. On Windows, open a Miniforge or Anaconda prompt if your current terminal cannot find `conda`. The clone command checks out the grading release. Run the remaining commands from the directory containing `config.yaml`. [Git](https://git-scm.com/downloads) · [Miniforge](https://github.com/conda-forge/miniforge)

```sh
git clone --branch v2.1.0 --single-branch https://github.com/AsierMarmol/Cripto-Risk-Group1.git
cd Cripto-Risk-Group1
conda env create -f environment.yml
conda activate crypto-volatility-mlops
python -m pytest --cov=src --cov-branch --cov-report=term-missing
```

The tests use synthetic candles and temporary directories. A successful run exits with code 0 and zero skips. They require no service accounts, dataset download or `.env`. For the exact Linux training build, use the locked environment in [Setup](#setup).

| What you want to run | What you need after cloning |
| --- | --- |
| Try the live prediction | Python 3 and the [smoke command](#live-links). The sample and smoke client use the standard library. |
| Run the published image locally | Docker with Linux containers. The [Docker instructions](#docker) use the public image and its bundled model. |
| Train and reproduce the quality gate | [Local settings](#configuration-and-secrets), a DagsHub login, [the DVC data](#get-the-data) and [the training command](#run). |
| Reproduce the October–December comparison | DVC inputs plus read access to W&B model `v1`. Follow the [frozen study instructions](#octoberdecember-forward-evaluation). |
| Publish experiments or deploy your own service | Your own W&B workspace for training, or GitHub Actions, GHCR and Render for deployment. See [Tracking](#tracking-and-registry) and [CI/CD](#cicd). |

## How the pipeline works

Load Binance archives, normalize UTC opening times, clean and validate candles, and compute the trailing features and forward volatility. Split chronologically and purge labels crossing a split boundary. Fit the per-asset 90th percentiles and the estimator on eligible training rows. Compare validation macro AP with the trailing-60-candle benchmark on the same rows. Only a passing run proceeds to a final-period diagnostic and writes a model.

## Configuration and secrets

`config.yaml` defines paths, schema, windows, dates, estimator, logging and gate. Before training, copy [.env.example](.env.example) to `.env` beside `config.yaml`. In PowerShell use `Copy-Item .env.example .env`; in Bash or zsh use `cp .env.example .env`. If you already have this file, edit it in place. The training CLI reads it at startup. Variables already set in the shell take precedence.

| Local variable | When and how to set it |
| --- | --- |
| `WANDB_MODE` | `disabled` in the example trains locally. `offline` keeps W&B run files locally. Set `online` to send runs to your W&B workspace. |
| `WANDB_ENTITY` | For online training, use a W&B user or team where you can create runs. For the published classroom model, use `asiermarmol-ie-university`. The W&B project name is `crypto-volatility` in `config.yaml`. |
| `WANDB_API_KEY` | Your private W&B key for authenticated registry access or online logging. [W&B authorization](https://wandb.ai/authorize) |
| `ML_RAW_DIR` | Optional existing directory containing the three symbol folders for the training CLI. Leave unset for DVC reproduction, which tracks the inputs under `data/raw/`. |

Git ignores `.env` and `.dvc/config.local`. Each user supplies their own credentials. For an unattended runner, inject credentials from its secret store. Keep real values out of commands saved in history, logs, notebooks and commits. CI and Render read their own settings, listed under [CI/CD](#cicd) and [Inference monitoring](#inference-monitoring).

## Setup

The quick start uses `environment.yml` for macOS, Windows or Linux. In VS Code, run **Python: Select Interpreter** and choose the environment you just activated. Open a new terminal and run `python -c "import sys, numpy, pandas, fastapi; print(sys.executable, numpy.__version__, pandas.__version__)"`. The interpreter path should point to that same environment. On Windows a fresh Conda prompt with the environment activated also sets the native library paths used by SciPy.

For checksum-level reproduction, use Linux x86-64 (including compatible WSL) and the lock used by CI. From the repository root in a Conda-enabled shell, create and activate a separate environment:

```sh
conda create -n crypto-lock-tool -c conda-forge --override-channels -y conda-lock=4.1.0
conda run -n crypto-lock-tool conda-lock install --name crypto-locked conda-lock.yml
conda activate crypto-locked
```

`environment.yml` pins the libraries that shape the saved model. After editing it, run `conda-lock -p linux-64 -f environment.yml` and commit both files together.

## Get the data

The 54 monthly CSVs (about 362 MB) live on DagsHub. Git keeps one DVC pointer per asset: `data/raw/BTCUSDT.dvc`, `ETHUSDT.dvc` and `SOLUSDT.dvc`. The shared remote is in `.dvc/config`.

Sign in to DagsHub and create a personal access token. Keep the existing `dagshub` remote for this project's inputs. For an interactive terminal on Windows, macOS or Linux, replace `YOUR_DAGSHUB_USERNAME` below with your login. At the password prompt, paste your token. [DagsHub token settings](https://dagshub.com/user/settings/tokens)

```sh
dvc remote modify dagshub --local auth basic
dvc remote modify dagshub --local user YOUR_DAGSHUB_USERNAME
dvc remote modify dagshub --local ask_password true
dvc pull
dvc status --cloud
```

On success, the three symbol directories under `data/raw/` contain 18 monthly files each, and `data/evaluation/manifest.json` exists. The cloud check should report that the cache and remote are in sync. A missing cache file or checkout error means the pull is incomplete. In CI, a noninteractive runner takes `DAGSHUB_USER` and `DAGSHUB_TOKEN` from Actions and sets the local remote's `user` and `password` before pulling. The workflow shows the exact commands. [CI workflow](.github/workflows/ci.yml)

From a fresh checkout, a grader can check read access with their own DagsHub account by fetching the evaluation manifest.

```sh
dvc pull data/evaluation/manifest.json.dvc
```

A successful pull places the checksummed file at `data/evaluation/manifest.json`. An HTTP 401 or 403 from DagsHub means the data access check still needs attention.

`dvc status` compares the local files with the recorded fingerprints. Do not open and save a CSV, because that changes its fingerprint; `dvc checkout` restores it. The loader also accepts archives in another folder through `ML_RAW_DIR`, but DVC does not track that folder. [Raw data layout](data/raw/README.md)

## Run

After `dvc pull`, with the project environment active and `WANDB_MODE=disabled` in your local `.env` for untracked training, run the pipeline. On the locked Linux build, the last command should exit 0 with an empty diff.

```sh
dvc repro
git diff --exit-code -- dvc.lock
```

DVC starts `src.main` through `scripts.reproduce_pipeline`. The launcher fixes the training thread counts and, on Linux x86-64, the numerical routines used for price logarithms. This matters because near-equal volatility scores can change rank in the last decimal places and the fitted model stores its thread count. To reproduce the committed output checksums, use the locked Linux environment and `dvc repro`. Commit the updated `dvc.lock` with the change that caused it. A failed gate stops the stage before it publishes a new model.

`python -m src.main` uses the repository configuration. A successful gate returns exit code 0 and saves `models/model.joblib`, clean candles, the pre-test selection record, predictions and metrics. A failed gate returns 1, logs the decision and writes `reports/metrics.json` with `artifact: null`. Previous outputs may still exist. Read the current report before loading a model. Logs append to `logs/pipeline.log`.

Run `python -m flake8 --isolated --max-line-length=120 --extend-ignore=E203 src tests` for the course lint check. Use the notebooks for the research comparison and modular replay. [Tests](tests/README.md) · [Notebook instructions](notebooks/README.md)

## Tracking and registry

To publish a training run, set `WANDB_MODE=online`, your own writable `WANDB_ENTITY` and your private `WANDB_API_KEY` in the ignored `.env`. Run `python -m src.main` to log the training revision, configuration, per-asset and mean AP, benchmark, gate and final-period diagnostics. Each available committed DVC pointer supplies an asset checksum. Missing pointers are recorded as null. The run also records a fingerprint of the SHA-256 manifest of the files actually read.

Only a passing validation run publishes a model artifact. A reviewer chooses a concrete version of `crypto-volatility-model` and assigns the `prod` alias in W&B. To fetch the released classroom model, set `WANDB_ENTITY=asiermarmol-ie-university` and your own W&B key in `.env`. The downloader reads **process environment variables**. Load the file explicitly with the command below, or inject the same values through your runner. The downloader verifies SHA-256 and prints `MODEL_VERSION=crypto-volatility-model:v1`. Its default destination is `models/model.joblib`. Supply `--output` to keep a local training artifact there.

```sh
python -m dotenv -f .env run --no-override -- python scripts/fetch_prod_model.py --alias v1
```

## API

`src/api.py` loads `models/model.joblib` once and scores through `src/candle_contract.py`. It serves **historical replay** with an uncalibrated ranking score. After a passing local training run or downloading the verified model to its default destination, start the API:

```sh
uvicorn src.api:app --reload
```

Leave that terminal running. In a second terminal at the repository root, open http://127.0.0.1:8000/docs or send the committed sample (the last 60 BTCUSDT candles of September 2026). On Windows PowerShell use `curl.exe` in the command below.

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

Monitoring is off unless the API process receives `WANDB_MODE=online` or `offline`. For local monitoring, start Uvicorn with `uvicorn src.api:app --env-file .env` after choosing the desired mode. CI disables W&B. For Render, add these values to the service's **Environment** settings and apply them to the intended release image.

| Variable | Value |
| --- | --- |
| `WANDB_MODE` | `online` |
| `WANDB_ENTITY` | `asiermarmol-ie-university` |
| `WANDB_API_KEY` | The team's W&B key, entered as a secret value in Render only |
| `SSL_CERT_FILE` | `/opt/conda/envs/crypto/ssl/cacert.pem`, the Conda environment's CA bundle for the W&B uploader |

The project comes from `wandb.project` in `config.yaml`. With `online` but no key, the service logs a warning and serves without monitoring. A successful upload logs `Inference upload complete: 20 prediction records`. A failed one logs `Inference upload FAILED` with the count and error, and those records are not retried. In online mode each batch run also records the served model artifact as its input, which links the table to the model's training run.

## Docker

To run the exact public classroom image on your machine, start Docker with Linux containers. In a repository-root terminal run:

```sh
docker run -d --platform linux/amd64 --name crypto-replay -p 127.0.0.1:8000:8000 ghcr.io/asiermarmol/cripto-risk-group1:2.1.0
python scripts/smoke_test.py --url http://127.0.0.1:8000 --expect-commit bc5479cfa0be0c65b4a8ef71c37cc86cb5239d2a --expect-model-version crypto-volatility-model:v1 --timeout 180
docker stop crypto-replay
docker rm crypto-replay
```

The public image contains the locked runtime, configuration, serving modules and selected model. To **build your own** image, first train or fetch a model at `models/model.joblib`. Run these commands from the repository root in Bash or PowerShell, with port 8000 available:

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

To run the workflows in your own fork, enable GitHub Actions and set the following under **Settings → Secrets and variables → Actions**. A clone or fork does not inherit the team's credentials. A pull request from an external fork does not receive repository secrets.

| Workflow | Repository secrets | Repository variables and access |
| --- | --- | --- |
| CI data pull | `DAGSHUB_TOKEN` from your own DagsHub account | `DAGSHUB_USER` is the matching username with read access to the configured DVC remote. |
| Release image | `WANDB_API_KEY` | `WANDB_ENTITY` owns the selected artifact. GitHub supplies `GITHUB_TOKEN` automatically. The image job needs `packages: write` and the repository needs Actions write access to an existing GHCR package. |
| Deploy to Render | `RENDER_DEPLOY_HOOK_URL` from the image-backed service’s Deploy Hook | `RENDER_SERVICE_URL` is the service’s public HTTPS base URL. Set the health check path to `/health`. |

Squash reviewed `feature/*` PRs into `dev`. For release, review `dev` into `main` and create a merge commit. Require `lint` and `test-and-build` on both branches.

## Releases and rollback

Publishing a GitHub Release tagged `vX.Y.Z` from `main` starts [CD - Deploy to Render](.github/workflows/deploy.yml). The [release guard](.github/workflows/release-guard.yml) resolves the tag to its reviewed commit. CD runs CI on that commit, verifies the W&B `prod` download, smoke-tests the image and publishes it to GHCR. On first setup, make the published image public, create a Render **Web Service → Existing Image** using that GHCR tag, and configure the deploy hook and HTTPS service URL listed above. Leave Docker Command blank to use the image's startup command. If the run had stopped at **Check Render settings**, re-run the failed deploy job after saving them. The publish job rejects attempts to overwrite an existing version.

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

To reproduce the study, use the environment and DVC login from [Get the data](#get-the-data). Set the classroom `WANDB_ENTITY` and your own key as described in [Tracking and registry](#tracking-and-registry). Download the frozen release bundle to a separate file so the study can run alongside local training.

```sh
dvc pull
python -m dotenv -f .env run --no-override -- python scripts/fetch_prod_model.py --alias v1 --output models/forward-v1.joblib
python -m scripts.evaluate_forward --model models/forward-v1.joblib
```

The evaluator verifies the frozen model, evaluation manifest, 96 evaluation CSVs and three September inputs. It writes the repeatable comparison to `reports/forward_evaluation.json`. [Study lock](docs/forward_evaluation_lock.json) · [Scoring script](scripts/evaluate_forward.py)

## Repository structure

| Location | Contents |
| --- | --- |
| `src/`, `tests/` | Configuration, logging, pipeline, inference and automated checks |
| `data/raw/`, `data/evaluation/` | Historical training inventory and separate October–December evaluation snapshot |
| `data/processed/`, `data/inference/` | Generated clean candles and replay request contract |
| `models/`, `reports/`, `logs/` | Local fitted bundle, evaluation and diagnostics |
| `notebooks/`, `docs/figures/` | Research reference, modular walkthrough and figures |
| `scripts/`, `.github/workflows/` | Study, smoke and release tools, plus the CI/CD workflows |
| `docs/evidence/`, `docs/DELIVERY_CHECKLIST.md` | Release records and remaining submission checks |
| `config.yaml`, `environment.yml`, `conda-lock.yml` | Runtime settings, environment and Linux lock |

## Team

Asier implemented configuration, logging, the quality gate, tracking, CD and release recovery. Gabriel implemented the environment, DVC, serving, Docker, CI and monitoring integration. Asier now runs the final verification and release tasks. Protected branches require a teammate's approval. [Team brief and original contributors](TEAM_BRIEF.md)

## Changelog

- **2 December 2026 — `v2.1.0` documents prediction monitoring and release recovery.** On `v2.0.1`, all 20 BTC, ETH and SOL prediction requests returned HTTP 200 and appeared in W&B. One BTC correlation ID connects the client response, Render log and W&B row. The smoke test passed after rollback to `v2.0.0` and after restoring `v2.0.1`. This release adds fresh-clone instructions and continues to serve `crypto-volatility-model:v1`. [Release](https://github.com/AsierMarmol/Cripto-Risk-Group1/releases/tag/v2.1.0) · [Prediction trace](docs/evidence/monitoring-trace.md) · [Recovery checks](docs/evidence/release-recovery.md)
- **2 December 2026 — `v2.0.1` added prediction monitoring.** Render serves the selected model `crypto-volatility-model:v1` and uploads buffered prediction records to W&B. The team restored this release after testing the rollback to `v2.0.0`. [GitHub release](https://github.com/AsierMarmol/Cripto-Risk-Group1/releases/tag/v2.0.1) · [Deployment workflow run](https://github.com/AsierMarmol/Cripto-Risk-Group1/actions/runs/46937559985)
- **2 December 2026 — `v2.0.0` deployed to Render.** Image `ghcr.io/asiermarmol/cripto-risk-group1:2.0.0` serves `crypto-volatility-model:v1`. The automated release check received HTTP 200 from both `GET /health` and a sample BTC `POST /predict`. Both responses identified commit `161405532e0fa999414c36b76292b7ee1c321206` and model `v1`. [GitHub release](https://github.com/AsierMarmol/Cripto-Risk-Group1/releases/tag/v2.0.0) · [Deployment evidence](https://github.com/AsierMarmol/Cripto-Risk-Group1/actions/runs/46733331756/job/143131275070)
- `v1.0.0` records the first source release. The first-deliverable evidence and original five-person assignments remain in its history.
- PR #18 addressed business and inference feedback. PR #20 introduced the Linux dependency lock.
- The pipeline moved runtime settings to YAML, added persistent logs and began blocking model publication when a run fails its quality gate.
- The first W&B tracking run recorded the `v0` baseline at Git revision `d3594d9`. Its validation macro AP was 0.514824 against a 0.490392 gate. The run fingerprint covered 54 input files before the asset DVC pointers were available. [Original baseline experiment](https://wandb.ai/asiermarmol-ie-university/crypto-volatility/runs/gm3aepnl)
