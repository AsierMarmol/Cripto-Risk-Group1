"""Verify the frozen forward study against independent, synthetic candle windows."""

import hashlib
import json

import joblib
import numpy as np
import pandas as pd
import pytest

from scripts import evaluate_forward as forward
from tests.conftest import make_clean_candles, make_raw_candles

START = pd.Timestamp("2026-10-01", tz="UTC")
MINUTE = pd.Timedelta(minutes=1)


class ReturnScorer:
    """Provide deterministic scores from the last observed log return."""

    classes_ = np.array([0, 1])

    def predict_proba(self, rows):
        score = 0.5 + rows["return_1"].to_numpy()
        return np.column_stack((1 - score, score))


@pytest.fixture
def bundle(cfg):
    return {
        "model": ReturnScorer(),
        "metadata": {
            "settings": cfg,
            "label_cutoffs": {"BTCUSDT": 0.0, "ETHUSDT": 0.018},
            "predictor_order": cfg["features"]["numeric"] + ["symbol"],
        },
    }


def forward_candles(symbol="BTCUSDT", minutes=200):
    candles = make_clean_candles(minutes + 60, symbol=symbol)
    candles["open_time"] = pd.date_range(
        START - 60 * MINUTE, periods=len(candles), freq=MINUTE
    )
    # Quiet stretches make ties at BTC's zero cutoff exact. Bursts straddle the snapshot edge.
    steps = np.resize([0.0] * 19 + [0.009, -0.003, 0.018, 0.002, -0.001], len(candles))
    candles["close"] = 100 * np.exp(np.cumsum(steps))
    candles["open"] = candles["close"]
    candles["high"] = candles["close"] * 1.002
    candles["low"] = candles["close"] * 0.998
    return candles


@pytest.mark.parametrize("symbol", ["BTCUSDT", "ETHUSDT"])
def test_score_each_decision_from_exactly_60_past_and_15_future_candles(bundle, symbol):
    candles = forward_candles(symbol)
    cutoff = candles["open_time"].iloc[-1] + MINUTE
    scores = forward.score_asset(candles, bundle, START, cutoff)
    decisions = pd.date_range(START, cutoff - 15 * MINUTE, freq=MINUTE)
    assert scores.index.to_list() == decisions.to_list()

    log_price = np.log(candles["close"].to_numpy())
    expected_labels, expected_benchmark, expected_model = [], [], []
    for next_open in range(60, len(candles) - 14):
        history = log_price[next_open - 60 : next_open]
        future_returns = np.diff(log_price[next_open - 1 : next_open + 15])
        cutoff_for_asset = bundle["metadata"]["label_cutoffs"][symbol]
        expected_labels.append(int(np.linalg.norm(future_returns) > cutoff_for_asset))
        expected_benchmark.append(np.linalg.norm(np.diff(history)))
        expected_model.append(0.5 + history[-1] - history[-2])

    assert set(expected_labels) == {0, 1}
    assert scores["label"].tolist() == expected_labels
    np.testing.assert_allclose(
        scores["benchmark_score"], expected_benchmark, atol=1e-10
    )
    np.testing.assert_allclose(scores["model_score"], expected_model)


def test_gap_excludes_every_past_or_future_window_that_crosses_it(bundle):
    candles = forward_candles()
    cutoff = candles["open_time"].iloc[-1] + MINUTE
    gap = START + 90 * MINUTE
    scores = forward.score_asset(
        candles[candles["open_time"] != gap], bundle, START, cutoff
    )
    expected = pd.date_range(START, cutoff - 15 * MINUTE, freq=MINUTE)
    # Input and outcome candles have opens [decision - 60 min, decision + 14 min].
    expected = expected[(expected < gap - 14 * MINUTE) | (expected > gap + 60 * MINUTE)]
    assert scores.index.to_list() == expected.to_list()


def test_average_precision_is_computed_on_common_rows_and_macro_weights_assets_equally():
    first = pd.DataFrame(
        {
            "label": [1, 0, 1, 0],
            "model_score": [0.9, 0.8, 0.7, 0.6],
            "benchmark_score": [0.7, 0.8, 0.6, 0.9],
        }
    )
    second = pd.DataFrame(
        {
            "label": [0, 1, 0, 0, 0],
            "model_score": [0.9, 0.8, 0.7, 0.6, 0.5],
            "benchmark_score": [1, 2, 0, 0, 0],
        }
    )
    btc = forward.summarize_asset(first)
    eth = forward.summarize_asset(second)
    assert (btc["eligible"], btc["positives"], btc["prevalence"]) == (4, 2, 0.5)
    assert btc["model_ap"] == pytest.approx((1 + 2 / 3) / 2)
    assert btc["benchmark_ap"] == pytest.approx((1 / 3 + 2 / 4) / 2)
    macro = forward.summarize_assets({"BTCUSDT": btc, "ETHUSDT": eth})
    assert macro is not None
    assert (macro["eligible"], macro["positives"]) == (9, 3)
    assert macro["prevalence"] == pytest.approx((0.5 + 0.2) / 2)
    assert macro["model_ap"] == pytest.approx(2 / 3)
    assert macro["benchmark_ap"] == pytest.approx(17 / 24)
    assert macro["ap_difference"] == pytest.approx(-1 / 24)
    assert macro["relative_improvement"] == pytest.approx(-1 / 17)


def test_all_positive_asset_has_unit_ap_for_both_rankings():
    scores = pd.DataFrame(
        {"label": [1, 1], "model_score": [0.2, 0.9], "benchmark_score": [0.7, 0.1]}
    )
    asset = forward.summarize_asset(scores)
    assert (asset["prevalence"], asset["model_ap"], asset["benchmark_ap"]) == (1, 1, 1)
    assert asset["ap_difference"] == asset["relative_improvement"] == 0


@pytest.mark.parametrize("labels", [[], [0, 0]])
def test_unevaluable_asset_withholds_macro_ap(labels):
    empty_or_negative = pd.DataFrame(
        {"label": labels, "model_score": labels, "benchmark_score": labels}
    )
    summary = forward.summarize_asset(empty_or_negative)
    assert summary["eligible"] == len(labels)
    assert summary["positives"] == 0
    assert summary["model_ap"] is None
    assert summary["benchmark_ap"] is None
    assert forward.summarize_assets({"BTCUSDT": summary}) is None


def test_model_file_must_match_frozen_checksum_and_thresholds(tmp_path, bundle):
    model_path = tmp_path / "model.joblib"
    joblib.dump(bundle, model_path)
    checksum = hashlib.sha256(model_path.read_bytes()).hexdigest()
    thresholds = bundle["metadata"]["label_cutoffs"]
    with pytest.raises(ValueError):
        forward.load_frozen_model(
            model_path, {"model_sha256": "0" * 64, "label_cutoffs": thresholds}
        )
    with pytest.raises(ValueError):
        forward.load_frozen_model(
            model_path,
            {"model_sha256": checksum, "label_cutoffs": {**thresholds, "BTCUSDT": 1.0}},
        )


def test_study_cli_replays_verified_csvs_and_rejects_changed_bytes(tmp_path, bundle):
    symbol = "BTCUSDT"
    history = tmp_path / "raw" / symbol / "BTCUSDT-1m-2026-09.csv"
    snapshot = tmp_path / "evaluation" / symbol / "BTCUSDT-1m-2026-10.csv"
    history.parent.mkdir(parents=True)
    snapshot.parent.mkdir(parents=True)
    raw = make_raw_candles(160, seed=7, start=START - 60 * MINUTE)
    raw.iloc[:60].to_csv(history, header=False, index=False)
    raw.iloc[60:].to_csv(snapshot, header=False, index=False)

    def sha256(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    cutoff = (START + 100 * MINUTE).isoformat()
    dates = {"start_inclusive": START.isoformat(), "cutoff_exclusive": cutoff}
    entry = {"file": snapshot.name, "rows": 100, "sha256": sha256(snapshot)}
    manifest_path = snapshot.parent.parent / "manifest.json"
    manifest_path.write_text(
        json.dumps({**dates, "assets": {symbol: {"inputs": [entry]}}})
    )
    thresholds = {symbol: 0.008}
    metadata = bundle["metadata"]
    metadata["label_cutoffs"] = thresholds
    metadata["settings"]["rules"]["allowed_symbols"] = [symbol]
    metadata["evidence"] = {"data_manifest": {history.name: sha256(history)}}
    model_path = tmp_path / "model.joblib"
    joblib.dump(bundle, model_path)
    lock = {
        **dates,
        "artifact": "synthetic:v1",
        "training_commit": "a" * 40,
        "model_sha256": sha256(model_path),
        "label_cutoffs": thresholds,
        "manifest_sha256": sha256(manifest_path),
    }
    lock_path = tmp_path / "lock.json"
    lock_path.write_text(json.dumps(lock))
    output = tmp_path / "report.json"
    arguments = [
        "--lock",
        str(lock_path),
        "--model",
        str(model_path),
        "--evaluation-dir",
        str(manifest_path.parent),
        "--raw-dir",
        str(history.parent.parent),
        "--output",
        str(output),
    ]
    forward.main(arguments)
    report = json.loads(output.read_text())
    asset = report["assets"][symbol]
    assert report["model_sha256"] == lock["model_sha256"]
    assert report["study_lock_sha256"] == sha256(lock_path)
    assert (
        asset["eligible"],
        asset["excluded_at_cutoff"],
        asset["excluded_incomplete_windows"],
    ) == (86, 14, 0)
    assert asset["first_eligible_decision"] == START.isoformat()
    assert asset["last_eligible_decision"] == (START + 85 * MINUTE).isoformat()
    with snapshot.open("ab") as handle:
        handle.write(b"\n")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        forward.main(arguments)
