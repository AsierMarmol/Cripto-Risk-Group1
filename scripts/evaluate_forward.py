"""Replay a pinned model and its training benchmark on the frozen later-period snapshot.

Run from the repository root with `python -m scripts.evaluate_forward`.
"""

import argparse
import json
import logging
from pathlib import Path
from statistics import mean

import pandas as pd
from sklearn.metrics import average_precision_score

from src import clean_data, features, load_data, target, utils, validate

ROOT = Path(__file__).resolve().parents[1]
logger = logging.getLogger(__name__)


def verify_hash(path: Path, expected: str) -> None:
    """Reject bytes that differ from the frozen source before parsing them."""
    if utils.file_sha256(path) != expected:
        raise ValueError(f"SHA-256 mismatch: {path}")


def load_frozen_model(path: Path, lock: dict) -> dict:
    """Verify the trusted release file before deserialization and check its cutoffs."""
    verify_hash(path, lock["model_sha256"])
    bundle = utils.load_model(path)
    if bundle["metadata"]["label_cutoffs"] != lock["label_cutoffs"]:
        raise ValueError("Artifact label cutoffs differ from the study lock")
    return bundle


def load_asset(
    symbol: str, manifest: dict, bundle: dict, evaluation_dir: Path, raw_dir: Path
) -> pd.DataFrame:
    """Read verified snapshot CSVs plus the last lookback window of training history."""
    metadata = bundle["metadata"]
    cfg = metadata["settings"]
    columns, rules = cfg["columns"], cfg["rules"]
    names = cfg["data"]["raw_columns"]
    start = pd.Timestamp(manifest["start_inclusive"])
    step = pd.Timedelta(rules["frequency"])
    previous_month = (start - step).strftime("%Y-%m")
    path = raw_dir / symbol / f"{symbol}-1m-{previous_month}.csv"
    verify_hash(path, metadata["evidence"]["data_manifest"][path.name])
    history = load_data.read_candle_file(path, names).tail(
        cfg["features"]["windows"]["long"]
    )
    history[columns["symbol_col"]] = symbol
    history = clean_data.clean_dataframe(history, columns=columns, rules=rules)
    if history[columns["time_col"]].max() >= start:
        raise ValueError(f"Lookback history overlaps the study for {symbol}")

    frames = []
    folder = evaluation_dir / symbol
    inputs = manifest["assets"][symbol]["inputs"]
    files = [entry["file"] for entry in inputs]
    if sorted(files) != sorted(p.name for p in folder.glob("*.csv")):
        raise ValueError(f"Snapshot CSV inventory differs from manifest for {symbol}")
    for entry in inputs:
        path = folder / entry["file"]
        verify_hash(path, entry["sha256"])
        frame = load_data.read_candle_file(path, names)
        if len(frame) != entry["rows"]:
            raise ValueError(
                f"Snapshot row count differs from manifest for {path.name}"
            )
        frames.append(frame)
    forward = pd.concat(frames, ignore_index=True)
    forward[columns["symbol_col"]] = symbol
    forward = clean_data.clean_dataframe(forward, columns=columns, rules=rules)
    times = forward[columns["time_col"]]
    if times.min() < start or times.max() >= pd.Timestamp(manifest["cutoff_exclusive"]):
        raise ValueError(f"Snapshot has out-of-period candles for {symbol}")
    candles = pd.concat([history, forward], ignore_index=True)
    validate.validate_dataframe(
        candles, list(candles.columns), columns=columns, rules=rules
    )
    return candles


def score_asset(
    candles: pd.DataFrame, bundle: dict, start: pd.Timestamp, cutoff: pd.Timestamp
) -> pd.DataFrame:
    """Pair labels and both scores at decision times with complete past and future windows."""
    metadata = bundle["metadata"]
    cfg = metadata["settings"]
    columns = cfg["columns"]
    frequency = cfg["rules"]["frequency"]
    step = pd.Timedelta(frequency)
    horizon = cfg["target"]["horizon"]
    labelled_basis = target.add_future_volatility(candles, columns, horizon, frequency)
    table = features.add_lookback_features(
        labelled_basis,
        columns,
        cfg["features"]["windows"],
        frequency,
        cfg["features"]["parameters"],
    )
    decision = table[columns["time_col"]] + step
    eligible = table[(decision >= start) & (decision + horizon * step <= cutoff)]
    labelled = target.assign_target(eligible, columns, metadata["label_cutoffs"])
    scores = pd.DataFrame(
        {
            "decision_time": labelled[columns["time_col"]] + step,
            "label": labelled[columns["target_col"]],
            "benchmark_score": labelled[cfg["quality_gate"]["benchmark_column"]],
        }
    ).set_index("decision_time")
    model = bundle["model"]
    if list(model.classes_) != [0, 1]:
        raise ValueError("Expected binary class ordering [0, 1]")
    scores["model_score"] = (
        model.predict_proba(labelled[metadata["predictor_order"]])[:, 1]
        if len(scores)
        else []
    )
    return scores


def relative_improvement(model_ap: float, benchmark_ap: float) -> float | None:
    """Fractional AP improvement relative to the same-row benchmark."""
    return (model_ap - benchmark_ap) / benchmark_ap if benchmark_ap else None


def summarize_asset(scores: pd.DataFrame) -> dict:
    """Calculate matched AP when at least one eligible positive is observed."""
    labels = scores["label"]
    result = {
        "eligible": len(scores),
        "positives": int(labels.sum()),
        "prevalence": float(labels.mean()) if len(scores) else None,
        "model_ap": None,
        "benchmark_ap": None,
        "ap_difference": None,
        "relative_improvement": None,
    }
    if result["positives"]:
        model_ap = float(average_precision_score(labels, scores["model_score"]))
        bench_ap = float(average_precision_score(labels, scores["benchmark_score"]))
        result.update(
            model_ap=model_ap,
            benchmark_ap=bench_ap,
            ap_difference=model_ap - bench_ap,
            relative_improvement=relative_improvement(model_ap, bench_ap),
        )
    return result


def summarize_assets(assets: dict[str, dict]) -> dict | None:
    """Average assets equally, withholding the conclusion if any AP is unavailable."""
    if not assets or any(row["model_ap"] is None for row in assets.values()):
        return None
    model_ap = mean(row["model_ap"] for row in assets.values())
    bench_ap = mean(row["benchmark_ap"] for row in assets.values())
    return {
        "eligible": sum(row["eligible"] for row in assets.values()),
        "positives": sum(row["positives"] for row in assets.values()),
        "prevalence": mean(row["prevalence"] for row in assets.values()),
        "model_ap": model_ap,
        "benchmark_ap": bench_ap,
        "ap_difference": model_ap - bench_ap,
        "relative_improvement": relative_improvement(model_ap, bench_ap),
    }


def run_study(
    lock_path: Path, model: Path, evaluation_dir: Path, raw_dir: Path
) -> dict:
    """Verify the freeze and snapshot, replay each symbol, and account for exclusions."""
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    bundle = load_frozen_model(model, lock)
    path = evaluation_dir / "manifest.json"
    verify_hash(path, lock["manifest_sha256"])
    manifest = json.loads(path.read_text(encoding="utf-8"))
    start = pd.Timestamp(lock["start_inclusive"])
    cutoff = pd.Timestamp(lock["cutoff_exclusive"])
    if (start, cutoff) != (
        pd.Timestamp(manifest["start_inclusive"]),
        pd.Timestamp(manifest["cutoff_exclusive"]),
    ):
        raise ValueError("Manifest dates differ from the study lock")
    cfg = bundle["metadata"]["settings"]
    symbols = cfg["rules"]["allowed_symbols"]
    if set(symbols) != set(manifest["assets"]) or set(symbols) != set(
        lock["label_cutoffs"]
    ):
        raise ValueError("Snapshot and artifact must cover every frozen symbol")
    scheduled = int((cutoff - start) // pd.Timedelta(cfg["rules"]["frequency"]))
    # Decision at the cutoff is outside this period; the last usable decision ends its outcome at the cutoff.
    truncated = min(scheduled, cfg["target"]["horizon"] - 1)
    assets = {}
    for symbol in symbols:
        candles = load_asset(symbol, manifest, bundle, evaluation_dir, raw_dir)
        scores = score_asset(candles, bundle, start, cutoff)
        row = summarize_asset(scores)
        row.update(
            scheduled_decisions=scheduled,
            excluded_at_cutoff=truncated,
            excluded_incomplete_windows=scheduled - truncated - len(scores),
            first_eligible_decision=(
                scores.index.min().isoformat() if len(scores) else None
            ),
            last_eligible_decision=(
                scores.index.max().isoformat() if len(scores) else None
            ),
        )
        assets[symbol] = row
    return {
        "study_lock_sha256": utils.file_sha256(lock_path),
        "artifact": lock["artifact"],
        "training_commit": lock["training_commit"],
        "model_sha256": lock["model_sha256"],
        "manifest_sha256": lock["manifest_sha256"],
        "start_inclusive": start.isoformat(),
        "cutoff_exclusive": cutoff.isoformat(),
        "assets": assets,
        "macro": summarize_assets(assets),
    }


def main(argv: list[str] | None = None) -> None:
    """Write the reproducible report for the preselected release model."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--lock", type=Path, default=ROOT / "docs/forward_evaluation_lock.json"
    )
    parser.add_argument("--model", type=Path, default=ROOT / "models/model.joblib")
    parser.add_argument("--evaluation-dir", type=Path, default=ROOT / "data/evaluation")
    parser.add_argument("--raw-dir", type=Path, default=ROOT / "data/raw")
    parser.add_argument(
        "--output", type=Path, default=ROOT / "reports/forward_evaluation.json"
    )
    args = parser.parse_args(argv)
    report = run_study(args.lock, args.model, args.evaluation_dir, args.raw_dir)
    utils.write_json(report, args.output)
    logger.info("Wrote frozen forward evaluation to %s", args.output)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
