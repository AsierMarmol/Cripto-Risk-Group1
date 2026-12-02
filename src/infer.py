"""Infer functions for the volatility research pipeline.
Inputs: explicit function parameters and resolved settings.
Outputs: validated return values or saved artifacts.
Used by: orchestrator and adjacent module tests.
Why: separate responsibilities and preserve forecasting chronology."""

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from src import candle_contract

logger = logging.getLogger(__name__)
PREDICTION_COLUMN = "prediction"
PROBABILITY_COLUMN = "probability"


def _run_feature_inference(model: object, x_new: pd.DataFrame) -> pd.DataFrame:
    """Inputs: a fitted model and rows with the training feature columns.
    Outputs: predicted class and uncalibrated score, indexed like the input.
    Why: Keep each prediction aligned with the row it describes."""
    if not isinstance(x_new, pd.DataFrame):
        raise TypeError(f"x_new must be a DataFrame, got {type(x_new).__name__}")
    if x_new.empty:
        raise ValueError("No rows to predict")
    predict = getattr(model, "predict", None)
    predict_proba = getattr(model, "predict_proba", None)
    if not callable(predict) or not callable(predict_proba):
        raise TypeError(
            f"Model of type {type(model).__name__} needs predict and predict_proba"
        )
    labels = predict(x_new)
    if not isinstance(labels, pd.Series):
        labels = np.asarray(labels)
    predictions = pd.DataFrame(
        {
            PREDICTION_COLUMN: labels.astype(int),
            PROBABILITY_COLUMN: np.asarray(predict_proba(x_new))[:, 1],
        },
        index=x_new.index,
    )
    logger.info(
        "Scored %d rows; %d flagged as high volatility",
        len(predictions),
        predictions[PREDICTION_COLUMN].sum(),
    )
    return predictions


def score_candles(
    candles: pd.DataFrame,
    bundle_path: Path | str,
    as_of: pd.Timestamp | str,
    unit: str = "auto",
) -> dict:
    """Inputs: candles, bundle_path, as_of, unit.
    Outputs: Versioned risk_score for an exact completed historical window.
    Why: Keep one tested pipeline responsibility."""
    return candle_contract.predict_candles(
        candles, bundle_path, mode="replay", as_of=as_of, unit=unit
    )


def run_inference(
    model: candle_contract.BinaryScorer,
    X_infer: pd.DataFrame,
    include_proba: bool = False,
) -> pd.DataFrame:
    """Inputs: model, X_infer, include_proba.
    Outputs: Same-index prediction and optional probability (uncalibrated risk score).
    Why: inference never trains; classes are diagnostics, not approved alerts."""
    if not callable(getattr(model, "predict_proba", None)):
        raise TypeError("Model must support predict_proba")
    if list(model.classes_) != [0, 1]:
        raise ValueError("Unexpected class mapping")
    out = _run_feature_inference(model, X_infer)
    return out if include_proba else out[[PREDICTION_COLUMN]]
