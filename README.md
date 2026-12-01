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

## 2. Setup and local execution

**First deliverable:** PR #15 merged the source release from `dev` into `main` at `b3f4a2c`.
Tag `v1.0.0` points to the subsequent merge of PR #17 at `13179be`. The model's status is `candidate_pending_review`.

### Repository structure

```text
.
|-- .github/                 Pull request template
|-- src/                     Batch pipeline (main.py), model training and inference
|-- tests/                   Unit and integration tests with synthetic fixtures
|-- notebooks/               Standalone ML reference and modular pipeline walkthrough
|-- data/
|   |-- raw/                 Original one-minute Binance candles, grouped by asset
|   |-- processed/           Cleaned data generated by the pipeline
|   `-- inference/           Input requirements and examples for scoring candles
|-- docs/figures/            Model diagnostic figures
|-- models/                  Saved model bundles, including failed candidates
|-- reports/                 Generated metrics and diagnostic predictions
|-- logs/                    Reserved for persistent logging in a later phase
|-- environment.yml          Conda environment
|-- requirements-verified.txt  Pinned Python packages used by the environment
|-- pytest.ini               Test discovery and runner settings
`-- TEAM_BRIEF.md            Module owners, reviewers and agreed interfaces
```

### Run locally

Runtime settings belong in `SETTINGS` at the top of `src/main.py`. `config.yaml` remains
the original repository placeholder for the later course stage. No active CI, API, polling or deployment is included.

Open the repository root in VS Code. In **Terminal > New Terminal**:

```powershell
conda env create -f environment.yml
conda activate crypto-volatility-mlops
python -m pytest -vv
python -m flake8 --isolated --max-line-length=120 --extend-ignore=E203 src tests
python -m pytest --cov=src --cov-branch --cov-report=term-missing
python -m pylint src
python -m radon cc -s -a src
python -m black --check src tests
python -m isort --check-only src tests
python -m detect_secrets scan
python -m src.main
```

If a fresh Miniconda installation reports `CondaToSNonInteractiveError` for default channels, run
`conda config --show-sources` and inspect the active channel configuration. The tested installation uses:

```yaml
channels:
  - conda-forge
default_channels: []
```

Update only the channel entries in the relevant configuration, preserving unrelated settings, then retry creation.
The project environment also declares `nodefaults`. No acceptance of unused default-channel terms is required.
Windows environment creation was verified with Python 3.12.16. Selin recorded a macOS notebook run; other platform installation checks were not repeated in this final review.

Select the same environment with **>Python: Select Interpreter**. If the environment already exists, update it
whenever **`environment.yml` or its referenced `requirements-verified.txt` changes**:
`conda env update -f environment.yml --prune`. Then reactivate the environment and use the same interpreter for tests,
notebooks and the pipeline.

`environment.yml` already defines the current Python/dependency environment and is required now. It is distinct from
runtime configuration: the kickoff guide keeps values in `main.SETTINGS` for Sessions 4–9 and moves them to
`config.yaml` in Session 10. This refresh does not start that migration or change either YAML file.

Put the 54 original monthly CSVs in `data/raw/BTCUSDT/`, `ETHUSDT/` and `SOLUSDT/` (April 2025–September 2026).
Alternatively, set `$env:ML_RAW_DIR` to your existing raw-data folder before running; do not copy large datasets unnecessarily.
Data must be supplied separately and are not committed to Git. In a new terminal reactivate the environment.

The pipeline loads and validates candles, builds past-only features/future labels, splits chronologically, fits training-only
cutoffs/preprocessing/model, evaluates validation against the 60-candle RV benchmark and records the historical final period.
The latter has prior analytical exposure and is not an untouched holdout. No optimization is performed by the pipeline.

Outputs: `data/processed/clean.csv`, candidate bundles under `models/candidates/` or `models/failed_candidates/`,
and validation/final metrics, diagnostic predictions and the pre-test selection lock under `reports/`.
The fixed 20% validation gate does not automatically approve a model; an accepted artifact is never overwritten.
The teacher-compatible `probability` output is an uncalibrated risk score; binary predictions are diagnostics, not an agreed alert policy.
Raw-candle historical replay is available through `src.infer.score_candles` with an explicit timezone-aware `as_of`.
Load joblib files only from trusted sources.

Run `notebooks/crypto_volatility_ml.ipynb` first and then `notebooks/volatility_model.ipynb` from clean kernels,
with their working directory at the repository root and `ML_RAW_DIR` set before launching Jupyter when needed.
Use the team Python 3.12 environment for both. The standalone reference retains an old Python 3.14/requirements.txt
setup note; the instructions here and in `notebooks/README.md` supersede that historical note.
The standalone notebook is the frozen
research reference; the second notebook runs the modular command and checks reload/parity. New experiments belong in
a separate notebook. Record the actual environment and execution results during integration.

### Local integration verification — 10 November 2026

Verified on Windows with Python 3.12.16 in the team Conda environment:

- Current suite and exact statement/branch coverage are recorded in the grading verification below.
- Full source/test Flake8 and dependency checks passed; coverage is measured separately for statements and branches.
- All 54 CSVs loaded: 2,367,360 candles; no large dataset copy was made.
- Eligible rows: training 1,576,578; validation 393,078; historical final period 397,398.
- Validation macro AP: model 0.514824, benchmark 0.408660, required threshold 0.490392; gate passed.
- Historical final-period macro AP: model 0.414614, benchmark 0.300345. This period has prior analytical exposure.
- Fresh-process reload reproduced a stored prediction with training disabled; historical microsecond and REST
  millisecond opening times produced identical scores. The saved artifact checksum matched the metrics report.


Per-asset AP from the verified Windows run (training April 2025–March 2026; validation April–June 2026;
historical final July–September 2026). Model and benchmark use exactly the same eligible rows:

| Asset | Validation model AP | Validation benchmark AP | Historical final model AP | Historical final benchmark AP |
| --- | --- | --- | --- | --- |
| BTCUSDT | 0.599152 | 0.512730 | 0.509162 | 0.363260 |
| ETHUSDT | 0.442872 | 0.328590 | 0.311698 | 0.223243 |
| SOLUSDT | 0.502448 | 0.384659 | 0.422982 | 0.314534 |
| Equal-weight mean | 0.514824 | 0.408660 | 0.414614 | 0.300345 |

The gate uses the validation mean, not a pooled-row AP or the final-period score. The 90th-percentile cutoffs are
learned only on eligible training rows; they do not force later periods to have a 10% event rate.
The final-period figures are historical diagnostics with prior exposure, not independent confirmation.

The model remains `candidate_pending_review`. The risk scores are uncalibrated, the business benefit is unmeasured,
and neither live readiness nor independent future performance is established. Both notebooks passed from clean
kernels on the full dataset. Standalone/modular metrics, cutoffs and row counts agreed within `1e-12` on Windows;
nine fresh-process raw windows matched stored predictions and all seven malformed notebook demonstrations were rejected.
The final automated checks also cover public CSV/model/preprocessor interfaces, frozen preprocessing at inference,
invalid raw windows/values/symbols/timestamps, candidate approval guards and target/future-column exclusion.
Full run details are generated in `reports/metrics.json`; data and model outputs stay outside Git.

Selin's recorded macOS scores differ slightly from the verified Windows scores while both pass the gate.
The exact cause was not isolated; do not require cross-platform bit-for-bit model scores. See `notebooks/README.md`.
The course LICENSE placeholder is unchanged; no open-source license or new reuse permissions are claimed.
Business benefit, client participation, calibration, service limits and licensing decisions remain open.
They do not represent implemented later-stage functionality.

### Grading-tool verification — 10 November 2026

- 150 tests passed, zero failures/errors/skips. The suite includes real synthetic end-to-end `main()` execution.
- Statement coverage: **99.87%** (750/751); branch outcomes: **99.29%** (280/282), measured separately.
  This exceeds the supplied slides' 90% branch gate and 95% full-coverage criterion. No exclusions were added.
- Exact isolated Flake8 command: no violations. Black and isort checks passed with consistent 88-column layout.
- Pylint 4.1.3: **9.75/10**, above the slides' 9.5 full-mark criterion. Remaining warnings concern preserved public
  contract names/argument counts, compatibility arguments, local-variable counts and a docstring length; none are suppressed.
- Radon 6.0.1: average **A (4.35)**; no function exceeds complexity 10.
- detect-secrets 1.5.0 reports one high-entropy string in the frozen notebook's embedded PNG. Inspection confirms
  image data, not a credential. The notebook and finding are preserved; an empty scanner result is not claimed.
- Both frozen notebooks reran from clean kernels after the refactors; source cells, metadata and committed outputs
  remain unchanged. The full pipeline reproduced the validation/final AP above, and all three assets passed a fresh
  artifact reload with fitting disabled, source/artifact checksum validation and microsecond/millisecond score parity.

The remaining uncovered paths are the default raw-directory selection and the CLI guard in `main.py`;
the real CLI was separately exercised on the full dataset. Local tool versions and a public rubric do not establish
the outcome of the teacher's unavailable private grader. Manual mentoring, reused branches, prior final-period exposure
and unresolved business/service decisions remain disclosed. YAML migration and logging extensions are later-deliverable
work, as confirmed for the current scope. No deferred infrastructure or model optimisation was added.

## 3. Team integration

Asier owns all corrections arising from the first-deliverable feedback. Gabriel is preparing the proposed split of next-phase work between Asier and Gabriel. They will record the agreed module owners and reviewers in `TEAM_BRIEF.md` before implementation.

### First-deliverable assignments

The table records the five original assignments. The team brief also records who contributed the validation commits and who opened the integration PR.

| Member | Responsibilities | Working branch |
| --- | --- | --- |
| Asier | Shared setup, environment, main pipeline, integration checks and release coordination | `asier/feature` |
| Gabriel | Shared file helpers, data loading and cleaning | `gabrielstec/feature` |
| Christian | Data validation | `christian/feature` |
| Maria Alejandra | Targets, features and candle contract | `ale/feature` |
| Selin | Training, evaluation, inference and notebooks | `selin/features` |

Integration order: business README → shared setup → utils → loading/cleaning → validation →
targets/features → model modules → main pipeline → notebooks → release.
Gabriel reviewed the initial README and setup. The original reviewer assignments are listed in `TEAM_BRIEF.md`.

The first-deliverable team reused member branches across milestones.

### Submitting changes

Each owner opens a focused PR into `dev` and requests a teammate's review. Verify prerequisite merges before submitting dependent work.

Human reviewers approve and merge; do not bypass checks or commit directly to `dev` or `main`.
After all required modules and notebooks are integrated, verify the complete tests, lint, pipeline,
validation quality gate and saved-model inference. Resolve pending dependency tests before release.
The final release is a separately reviewed `dev` → `main` PR.

Calibration, business assessment-time benefit, live freshness limits and independent future confirmation remain unresolved.
