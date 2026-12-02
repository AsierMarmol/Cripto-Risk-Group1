"""Orchestrate the fixed crypto-volatility research pipeline.
Inputs: config.yaml and an optional ML_RAW_DIR override.
Outputs: clean candles, diagnostic scores, metrics and a reproducible candidate bundle.
Used by: python -m src.main and the modular notebook.
Why: keep chronological boundaries, training-only learning and artifact handoffs explicit.
"""

import argparse
import hashlib
import importlib.metadata
import json
import logging
import math
import os
import platform
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sklearn.pipeline import Pipeline

from src import clean_data, evaluate, features, infer, load_data
from src import target as target_module
from src import tracking, train, utils, validate
from src.config import load_config
from src.logger import configure_logging

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = PROJECT_ROOT / "config.yaml"


def _split_step(times: pd.Series, horizon: int, frequency: str) -> pd.Timedelta:
    """Validate the forecast horizon and canonical UTC opening-time series."""
    if isinstance(horizon, bool) or int(horizon) != horizon or horizon < 1:
        raise ValueError("Horizon must be a positive integer")
    step = pd.Timedelta(frequency)
    if step <= pd.Timedelta(0):
        raise ValueError("Frequency must be positive")
    if (
        not isinstance(times.dtype, pd.DatetimeTZDtype)
        or str(times.dt.tz) != "UTC"
        or times.isna().any()
    ):
        raise ValueError(
            "Split opening times must be timezone-aware UTC with no missing values"
        )
    return step


def _utc_boundary(value: str) -> pd.Timestamp:
    """Interpret a configured calendar boundary in UTC without discarding timezone information."""
    boundary = pd.Timestamp(value)
    return (
        boundary.tz_localize("UTC")
        if boundary.tzinfo is None
        else boundary.tz_convert("UTC")
    )


def split_by_time(
    table: pd.DataFrame, time_column: str, split: dict, horizon: int, frequency: str
) -> dict:
    """Inputs: candle table, UTC time column, inclusive split dates, horizon and frequency.
    Outputs: Chronological partitions excluding outcomes that cross their ending boundary.
    Why: Assign by prediction decision time and keep future labels within their own period.
    """
    times = table[time_column]
    step = _split_step(times, horizon, frequency)
    train_stop = _utc_boundary(split["train_end"])
    validation_stop = _utc_boundary(split["validation_end"])
    # Split dates name the final decision minute; the next period starts one minute later.
    train_stop, validation_stop = train_stop + step, validation_stop + step
    if not train_stop < validation_stop:
        raise ValueError(
            "Training boundary must precede validation boundary in the configured split"
        )
    decision = times + step
    outcome_available = decision + int(horizon) * step
    parts = {
        "train": table[(decision < train_stop) & (outcome_available <= train_stop)],
        "validation": table[
            (decision >= train_stop)
            & (decision < validation_stop)
            & (outcome_available <= validation_stop)
        ],
        "test": table[decision >= validation_stop],
    }
    empty = [name for name, part in parts.items() if part.empty]
    if empty:
        raise ValueError(
            f"Empty split(s) {empty}: check the configured split and the available dates"
        )
    removed = len(table) - sum(len(part) for part in parts.values())
    logger.info(
        "Chronological split: %s; %d boundary rows purged",
        {k: len(v) for k, v in parts.items()},
        removed,
    )
    # Stable sorting keeps the canonical asset order on equal timestamps.
    return {
        name: part.sort_values(time_column, kind="stable").reset_index(drop=True)
        for name, part in parts.items()
    }


def _gate_ratio(gate: dict) -> float:
    """Require the agreed validation metric, comparison direction and minimum improvement."""
    if gate.get("direction", "higher_is_better") != "higher_is_better":
        raise ValueError("This project's AP quality gate requires higher_is_better")
    if gate.get("split", "validation") != "validation":
        raise ValueError("The quality gate must use validation, never the final period")
    ratio = float(gate["min_ratio_vs_benchmark"])
    if not math.isfinite(ratio) or ratio < 1.2:
        raise ValueError(
            "Quality-gate ratio must be finite and at least the agreed 1.20"
        )
    if gate["metric"] != "average_precision":
        raise ValueError("The agreed quality metric is average_precision")
    return ratio


def check_quality_gate(metrics: dict, benchmark: dict, gate: dict) -> dict:
    """Inputs: validation metrics, same-row benchmark metrics and gate settings.
    Outputs: Model AP, benchmark AP, relative threshold and a Boolean gate result.
    Why: A validation gate pass records candidate quality, never automatic release approval.
    """
    ratio = _gate_ratio(gate)
    name = gate["metric"]
    score, reference = float(metrics[name]), float(benchmark[name])
    if not all(
        math.isfinite(value) and 0 <= value <= 1 for value in (score, reference)
    ):
        raise ValueError(
            "Model and benchmark AP must be finite values between zero and one"
        )
    threshold = ratio * reference
    result = {
        "metric": name,
        "model": score,
        "benchmark": reference,
        "min_ratio_vs_benchmark": ratio,
        "threshold": threshold,
        "passed": bool(score >= threshold),
    }
    logger.log(
        logging.INFO if result["passed"] else logging.WARNING,
        "Quality gate %s: %s %.6f vs threshold %.6f (%.2f x benchmark %.6f)",
        "met" if result["passed"] else "NOT met",
        name,
        score,
        threshold,
        ratio,
        reference,
    )
    return result


def _input_columns(cfg: dict) -> list[str]:
    """Select configured predictors while explicitly blocking future outcomes and identifiers."""
    groups = cfg["features"]
    names = list(
        dict.fromkeys(
            [*groups["numeric"], *groups["categorical"], cfg["columns"]["symbol_col"]]
        )
    )
    forbidden = {
        cfg["columns"][key]
        for key in ("target_col", "future_volatility_col", "time_col")
    }
    if forbidden.intersection(names):
        raise ValueError(
            "Predictors must exclude targets, future volatility and timestamps"
        )
    return names


def _prepare_table(cfg: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load, clean, validate candles; add the label basis and look-back features."""
    columns, rules = (cfg["columns"], cfg["rules"])
    scope = cfg.get("scope")
    if scope:
        files = load_data.list_raw_files(
            cfg["paths"]["raw_dir"], cfg["data"]["file_pattern"]
        )
        months = pd.period_range(
            scope["start"],
            pd.Timestamp(scope["end_exclusive"]) - pd.Timedelta(days=1),
            freq="M",
        )
        expected = {f"{s}-1m-{m}.csv" for s in rules["allowed_symbols"] for m in months}
        if {p.name for p in files} != expected or len(files) != len(expected):
            raise ValueError(
                "Raw inventory differs from the approved asset/month scope"
            )
    raw = load_data.load_raw_data(
        cfg["paths"]["raw_dir"], cfg["data"], columns["symbol_col"]
    )
    candles = clean_data.clean_dataframe(
        raw, columns=columns, rules=rules, drop_invalid=True
    )
    validate.validate_dataframe(
        candles, list(candles.columns), columns=columns, rules=rules
    )
    if scope:
        times = candles[columns["time_col"]]
        if not (
            times.ge(pd.Timestamp(scope["start"], tz="UTC"))
            & times.lt(pd.Timestamp(scope["end_exclusive"], tz="UTC"))
        ).all():
            raise ValueError("Candle outside approved date scope")
    labelled = target_module.add_future_volatility(
        candles, columns, cfg["target"]["horizon"], rules["frequency"]
    )
    return candles, features.add_lookback_features(
        labelled,
        columns,
        cfg["features"]["windows"],
        rules["frequency"],
        feature_settings=cfg["features"]["parameters"],
    )


def _labelled_splits(table: pd.DataFrame, cfg: dict) -> tuple[dict, dict]:
    """Split by time, learn the cutoffs on train only, then label every split."""
    columns, target = (cfg["columns"], cfg["target"])
    x_train, x_val, x_test, _, _, _ = split_data(
        table,
        table[columns["future_volatility_col"]],
        test_size=0.0,
        val_size=0.0,
        random_state=cfg["training"]["random_state"],
        stratify=False,
        split_settings=cfg["split"],
        time_column=columns["time_col"],
        horizon=target["horizon"],
        frequency=cfg["rules"]["frequency"],
    )
    splits = {"train": x_train, "validation": x_val, "test": x_test}
    cutoffs = target_module.fit_volatility_cutoffs(
        splits["train"], columns, target["quantile"]
    )
    labelled = {
        name: target_module.assign_target(part, columns, cutoffs)
        for name, part in splits.items()
    }
    for name, part in labelled.items():
        validate.validate_dataframe(
            part,
            list(part.columns),
            target_column=columns["target_col"],
            columns=columns,
            rules=cfg["rules"],
        )
        logger.info(
            "%s split: %d rows, positive rate %.3f",
            name,
            len(part),
            part[columns["target_col"]].mean(),
        )
    return (labelled, cutoffs)


def _train_and_evaluate(splits: dict, cfg: dict) -> tuple:
    """Fit on train, score validation against the benchmark, apply the gate, audit on test once."""
    inputs, target, group = (
        _input_columns(cfg),
        cfg["columns"]["target_col"],
        cfg["columns"]["symbol_col"],
    )
    gate_settings = cfg["quality_gate"]
    recipe = features.get_feature_preprocessor(
        cfg["features"]["numeric"],
        cfg["features"]["categorical"],
        scale=cfg["training"]["model_type"] == "logistic_regression",
    )
    model = train.train_model(
        splits["train"][inputs],
        splits["train"][target],
        recipe,
        cfg["problem"]["problem_type"],
        model_params={
            "model_type": cfg["training"]["model_type"],
            **cfg["training"]["params"],
        },
        random_state=cfg["training"]["random_state"],
    )
    results = {}
    if gate_settings["split"] != "validation":
        raise ValueError("The quality gate must use validation, never the final period")
    for name in ("validation", "test"):
        if name == "test":
            results["quality_gate"] = check_quality_gate(
                results[gate_settings["split"]],
                results[f"benchmark_{gate_settings['split']}"],
                gate_settings,
            )
            if not results["quality_gate"]["passed"]:
                break
            utils.write_json(
                {
                    "training": cfg["training"],
                    "predictors": inputs,
                    "quality_gate": results["quality_gate"],
                    "test_status": "prior exposure",
                },
                cfg["paths"]["metrics"].parent / "selection_lock.json",
            )
        part = splits[name]
        if set(part[group]) != set(cfg["rules"]["allowed_symbols"]):
            raise ValueError("Release evaluation requires all three configured assets")
        results[name] = evaluate.evaluate_model(
            model,
            part[inputs],
            part[target],
            cfg["problem"]["problem_type"],
            group_column=group,
            expected_groups=cfg["rules"]["allowed_symbols"],
        )
        results[f"benchmark_{name}"] = evaluate.evaluate_scores(
            part[target], part[gate_settings["benchmark_column"]], part[group]
        )
    return (model, results)


def _write_outputs(
    model: Pipeline, test: pd.DataFrame, results: dict, cfg: dict
) -> None:
    """Save the model, the test-period predictions and the run report."""
    paths, columns = (cfg["paths"], cfg["columns"])
    model_path = paths["model"]
    portable_settings = results["evidence"]["settings"]
    metadata = {
        "approval_status": "gate_passed",
        "validation_gate_pass": results["quality_gate"]["passed"],
        "model_version": "research-candidate",
        "predictor_order": _input_columns(cfg),
        "feature_definitions": cfg["feature_definitions"],
        "label_cutoffs": results["volatility_cutoffs"],
        "settings": portable_settings,
        "calibration_status": "uncalibrated",
        "test_status": "prior analytical exposure; not independent confirmation",
    }
    metadata["evidence"] = results["evidence"]
    identity = {
        "training": cfg["training"],
        "features": cfg["features"],
        "cutoffs": results["volatility_cutoffs"],
        "source": results["evidence"]["source_hashes"],
        "data": results["evidence"]["data_manifest"],
    }
    metadata["model_version"] = hashlib.sha256(
        json.dumps(identity, sort_keys=True, default=str).encode()
    ).hexdigest()[:16]
    utils.save_model({"model": model, "metadata": metadata}, model_path)
    results["artifact_sha256"] = utils.file_sha256(model_path)
    results["artifact"] = str(model_path)
    results["approval_status"] = metadata["approval_status"]
    predictions = infer.run_inference(
        model, test[_input_columns(cfg)], include_proba=True
    )
    identifiers = test[[columns["symbol_col"], columns["time_col"]]]
    utils.save_csv(pd.concat([identifiers, predictions], axis=1), paths["predictions"])
    # The saved filename resolves within the configured model directory on any host.
    utils.write_json({**results, "artifact": model_path.name}, paths["metrics"])


def _run_evidence(cfg: dict) -> dict:
    """Record what reproduces the run: input checksums, model settings, split and gate."""
    raw_files = load_data.list_raw_files(
        cfg["paths"]["raw_dir"], cfg["data"]["file_pattern"]
    )
    return {
        "python": platform.python_version(),
        "package_versions": {
            name: importlib.metadata.version(name)
            for name in ["pandas", "numpy", "scikit-learn", "joblib"]
        },
        "source_hashes": {
            p.name: utils.file_sha256(p)
            for p in sorted(Path(__file__).resolve().parent.glob("*.py"))
        },
        "settings": {key: value for key, value in cfg.items() if key != "paths"},
        "data_manifest": {path.name: utils.file_sha256(path) for path in raw_files},
        "training": cfg["training"],
        "split": cfg["split"],
        "quality_gate": cfg["quality_gate"],
    }


def run_pipeline(cfg: dict) -> dict:
    """Inputs: cfg.
    Outputs: Evaluation report and candidate artifacts; never automatic approval.
    Why: Run every step with already-loaded settings and return the run report."""
    candles, table = _prepare_table(cfg)
    splits, cutoffs = _labelled_splits(table, cfg)
    model, results = _train_and_evaluate(splits, cfg)
    results["volatility_cutoffs"] = cutoffs
    results["rows"] = {name: len(part) for name, part in splits.items()}
    results["evidence"] = _run_evidence(cfg)
    if results["quality_gate"]["passed"]:
        utils.save_csv(candles, cfg["paths"]["clean_data"])
        _write_outputs(model, splits["test"], results, cfg)
    else:
        results.update(artifact=None, approval_status="failed_quality_gate")
        utils.write_json(results, cfg["paths"]["metrics"])
    return results


def resolved_settings(
    raw_dir: Path | str | None = None,
    output_root: Path | None = None,
    config_path: Path = DEFAULT_CONFIG,
) -> dict:
    """Inputs: optional raw-data and output paths, and the YAML configuration path.
    Outputs: settings with resolved filesystem paths.
    Why: the CLI and notebooks can run the same pipeline from different directories.
    """
    cfg = load_config(config_path)
    if output_root is not None:
        base = Path(config_path).resolve().parent
        for key, path in cfg["paths"].items():
            if path.is_relative_to(base):
                cfg["paths"][key] = Path(output_root).resolve() / path.relative_to(base)
    if raw_dir is not None:
        cfg["paths"]["raw_dir"] = Path(raw_dir).resolve()
    return cfg


def main(argv: list[str] | None = None) -> int:
    """Inputs: optional CLI arguments including the YAML configuration path.
    Outputs: exit code 0 for a passing run and 1 for a failure.
    Why: the same entry point supplies pipeline evidence locally and in CI.
    """
    parser = argparse.ArgumentParser(
        description="Train and evaluate the crypto volatility model"
    )
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args(argv)
    load_dotenv(PROJECT_ROOT / ".env", override=False, encoding="utf-8-sig")
    run = None
    exit_code = 1
    try:
        cfg = resolved_settings(
            raw_dir=os.environ.get("ML_RAW_DIR"), config_path=args.config
        )
        configure_logging(cfg["logging"]["level"], cfg["paths"]["log_file"])
        run = tracking.start_run(cfg)
        report = run_pipeline(cfg)
        tracking.log_outcome(run, report, cfg)
        exit_code = 0 if report["quality_gate"]["passed"] else 1
    except (OSError, KeyError, TypeError, ValueError) as exc:
        logger.error("Pipeline failed: %s", exc)
        return 1
    finally:
        if run is not None:
            run.finish(exit_code=exit_code)
    if exit_code:
        logger.warning("Quality gate NOT met: no model saved")
        return 1
    logger.info("Candidate artifact: %s", report["artifact"])
    return 0


def split_data(
    X: pd.DataFrame,
    y: pd.Series,
    test_size: float,
    val_size: float,
    random_state: int,
    stratify: bool,
    split_settings: dict | None = None,
    time_column: str | None = None,
    horizon: int = 15,
    frequency: str = "1min",
) -> tuple:
    """Inputs: aligned X/y, compatibility split arguments and explicit UTC calendar boundaries.
    Outputs: X_train, X_val, X_test, y_train, y_val, y_test; paired rows retain alignment.
    Why: Forecasting uses dates rather than random shares; random_state never shuffles rows.
    """
    if stratify or split_settings is None or time_column is None:
        raise ValueError(
            "Forecasting requires explicit chronological boundaries, never stratification"
        )
    if not X.index.equals(y.index) or not X.index.is_unique:
        raise ValueError("Split indices must align and identify unique rows")
    table = X.copy()
    key = "__split_target__"
    if key in table:
        raise ValueError("Reserved split column")
    table[key] = y
    parts = split_by_time(table, time_column, split_settings, horizon, frequency)
    order = ["train", "validation", "test"]
    return tuple(parts[name].drop(columns=key) for name in order) + tuple(
        parts[name][key] for name in order
    )


if __name__ == "__main__":
    raise SystemExit(main())
