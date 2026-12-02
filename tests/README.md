# Automated verification

Activate the project Python 3.12 environment and run these commands from the repository root.
The suite uses synthetic inputs and local doubles. It can run before a DVC download and without
DagsHub, W&B or Render credentials. [Environment setup](../README.md#setup)

```sh
python -m pytest --cov=src --cov-branch --cov-report=term-missing --cov-report=json:reports/grading_coverage.json --junitxml=reports/grading_tests.xml
python -m flake8 --isolated --max-line-length=120 --extend-ignore=E203 src tests
```

Expect pytest to exit with zero and report zero skips. Inspect branch coverage in the JSON report.
The CI job calculates the percentage from its covered and total branches. It runs the configured
repository-wide lint as `python -m flake8`. [CI workflow](../.github/workflows/ci.yml)

```sh
python -c "import json; from pathlib import Path; t=json.loads(Path('reports/grading_coverage.json').read_text())['totals']; print(t['covered_branches'], '/', t['num_branches'], '=', round(100*t['covered_branches']/t['num_branches'], 2), '%')"
```

Module owners add their tests first, record an actual expected failure, and then implement their module.
Use synthetic data and pytest's disposable temporary folders, never production datasets or outputs.
conftest.py derives a temporary YAML from config.yaml and uses synthetic candles and isolated output paths.

Pytest creates a per-run directory under the system temp folder. This keeps W&B table paths short on Windows, even for deeply nested clones.
The suite now covers the merged modules and main integration; an empty collection is never a passing suite.
Run relevant unit tests, available integrations and lint at each milestone; record actual counts and pending dependencies.
Do not claim skipped tests passed. Final integration requires zero pending dependency skips.
The supplied grading slides set a 90% branch-coverage gate and 95% for full coverage marks.
Statement coverage and the combined TOTAL are not substitutes for branch coverage. Configuration and logging tests cover invalid YAML, missing sections, invalid paths and repeated logger setup.

## Main-pipeline checks

`tests/test_main.py` covers chronological decision-time splits, boundary-label purging, aligned X/y,
training-only thresholds, gate equality and invalid evidence, portable settings and inventory checks.
The synthetic end-to-end entrypoint test supplies a temporary YAML, verifies selection is recorded before final evaluation,
preserves an accepted-artifact sentinel, and checks candidate metadata, per-asset macro AP and prediction identifiers.
A fresh Python process verifies raw-candle reload without training and parity between microsecond/millisecond inputs.
Temporary tests may deliberately require a stronger gate to exercise failure; the default 1.20 gate is never lowered.

Run `python -m pytest -vv tests/test_main.py`, then full tests and `python -m flake8 src tests`.
Branch-coverage check: `python -m pytest --cov=src --cov-branch --cov-report=term-missing`.
Fresh-process raw-input paths are not fully reflected in the parent process's coverage report.
The relocation regression compares metrics.json byte for byte across two output roots on both a passed gate and a rejected run.

## Final cross-module checks

`tests/test_release_contracts.py` exercises the public CSV/model persistence, unfitted recipe, training and inference
interfaces together. It checks index preservation, unchanged preprocessing during inference, unknown categories,
target/future-column exclusion, raw timestamp parity, malformed windows/values/symbols/timestamps and approval/freshness guards.
The missing-symbol regression was observed failing before the validation fix; no test history is fabricated.
Only in-memory test flags exercise an approved artifact; no test promotes or saves an approved model.

`tests/test_quality_paths.py` adds public error-path checks, malformed timestamps and symbols, all feature-group
combinations, chronological boundary errors, invalid model outputs and valid/invalid approval/freshness boundaries.
It uses synthetic data; it never saves an approved model or relaxes the scientific quality gate.

### Additional course tools

The project environment includes pytest, pytest-cov and Flake8. To run the other checks in the
class slides locally, use a copy of that environment so that Pylint can import the project
dependencies and the locked training environment stays reproducible. From the repository root:

```sh
conda create --name crypto-grading --clone crypto-volatility-mlops
conda activate crypto-grading
python -m pip install pylint radon detect-secrets black isort
python -m pylint src
radon cc -s -a src
detect-secrets scan
python -m black --check .
python -m isort --check-only .
```

The class targets Pylint 9.5/10 and average Radon grade A. Black and isort report formatting
and import order. Inspect the secret scan's `results` entries individually. Both tracked
notebooks now have empty outputs. A previous scan reported an embedded notebook image before
the outputs were cleared. [Delivery checklist](../docs/DELIVERY_CHECKLIST.md)

First-deliverable snapshot: 150 passed, zero failures/errors/skips; statement coverage 99.87%, branch coverage 99.29%.
Two main.py branch outcomes remain outside the in-process coverage run; the actual full-data CLI was checked separately.

## Offline training tracking

Run `python -m pytest tests/test_tracking.py` from the repository root. The tests run the CLI with temporary synthetic data and replace the W&B SDK with a test double. They check validation metrics, the saved model on a passing gate, preservation of a previous model on rejection, disabled tracking, and run finalization on errors. They require no credentials or DagsHub remote.

`tests/test_registry.py` exercises alias resolution, SHA-256 verification, atomic installation and the release job output using a local test double.
