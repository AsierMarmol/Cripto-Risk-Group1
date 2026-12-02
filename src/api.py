"""Serve the saved crypto volatility model over HTTP.
Inputs: 60 completed one-minute candles of one asset, plus config.yaml and the saved model file.
Outputs: an uncalibrated risk score for the next 15 minutes, and a health report.
Used by: uvicorn, the Docker image, the smoke test and the grader.
Why: HTTP and schema checks only; every candle rule and score comes from candle_contract.

Run locally: uvicorn src.api:app --reload, then open http://127.0.0.1:8000/docs"""

import logging
import os
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import AwareDatetime, BaseModel, BeforeValidator, ConfigDict, Field

from src import monitoring
from src.candle_contract import predict_candles
from src.config import load_config
from src.logger import configure_logging

logger = logging.getLogger(__name__)

CONFIG_PATH = Path(__file__).resolve().parents[1] / "config.yaml"
CANDLE_COUNT = 60
MAX_TRADES = 2**53  # largest range of integers that stays exact as a float


def _parse_iso(value: object) -> datetime:
    """Accept only ISO 8601 text, so a bare number is never read as a timestamp."""
    if not isinstance(value, str):
        raise ValueError("open_time must be ISO 8601 text")
    return datetime.fromisoformat(value)


Price = Annotated[float, Field(strict=True, gt=0, allow_inf_nan=False)]


class Candle(BaseModel):
    """One completed one-minute candle."""

    model_config = ConfigDict(extra="forbid")

    open_time: Annotated[AwareDatetime, BeforeValidator(_parse_iso)]
    open: Price
    high: Price
    low: Price
    close: Price
    volume: Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]
    trades: Annotated[int, Field(strict=True, ge=0, le=MAX_TRADES)]


class PredictRequest(BaseModel):
    """Exactly 60 consecutive candles of one supported asset, oldest first."""

    model_config = ConfigDict(extra="forbid")

    symbol: Literal["BTCUSDT", "ETHUSDT", "SOLUSDT"]
    candles: Annotated[
        list[Candle], Field(min_length=CANDLE_COUNT, max_length=CANDLE_COUNT)
    ]


class PredictResponse(BaseModel):
    """An uncalibrated ranking score (not a probability) and what produced it."""

    model_config = ConfigDict(protected_namespaces=())

    symbol: str
    risk_score: Annotated[float, Field(ge=0, le=1)]
    decision_time: str
    horizon_minutes: int
    model_version: str
    git_commit: str


class HealthResponse(BaseModel):
    """Whether a model is loaded, which one, and from which Git commit."""

    model_config = ConfigDict(protected_namespaces=())

    status: str
    model_loaded: bool
    model_version: str
    git_commit: str


def git_commit() -> str:
    """Inputs: the GIT_COMMIT environment variable set when building the image.
    Outputs: the release commit, or "local" when unset.
    Why: callers can match health checks and predictions to the deployed code."""
    return os.getenv("GIT_COMMIT") or "local"


def model_version(bundle: dict | None) -> str:
    """Inputs: the optional loaded bundle and the image's MODEL_VERSION setting.
    Outputs: the image version, falling back to bundle metadata or "unloaded".
    Why: both endpoints report the same model identifier during a release check."""
    baked = os.getenv("MODEL_VERSION")
    if baked:
        return baked
    return "unloaded" if bundle is None else bundle["metadata"]["model_version"]


def load_bundle(path: Path) -> dict:
    """Inputs: path of the saved model file.
    Outputs: the bundle, or an error for a missing or malformed file.
    Why: a wrong file must stop the service from reporting itself healthy."""
    if not path.is_file():
        raise FileNotFoundError(f"Model file missing: {path}. Run: python -m src.main")
    bundle = joblib.load(path)
    if not isinstance(bundle, dict) or not {"model", "metadata"} <= bundle.keys():
        raise ValueError(f"Model file must hold a model and its metadata: {path}")
    return bundle


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Inputs: the application whose state holds the shared prediction bundle.
    Outputs: yields control after startup with the loaded bundle or None on failure.
    Why: requests reuse one model and the health endpoint can report a failed load.
    Inference monitoring starts only when WANDB_MODE asks for it and never blocks serving."""
    application.state.bundle = None
    application.state.monitor = None
    try:
        cfg = load_config(CONFIG_PATH)
        configure_logging(cfg["logging"]["level"])
        application.state.bundle = load_bundle(cfg["paths"]["model"])
        logger.info("Model loaded: %s", model_version(application.state.bundle))
    except Exception:
        logger.exception("Startup failed, no model is loaded")
    else:
        try:
            application.state.monitor = monitoring.from_environment(cfg["wandb"]["project"])
        except Exception:
            logger.exception("Inference monitoring could not start; serving continues without it")
    yield
    if application.state.monitor is not None:
        application.state.monitor.close()


app = FastAPI(title="Crypto Volatility Early-Warning API", lifespan=lifespan)


@app.middleware("http")
async def log_request(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Inputs: the HTTP request and the next request handler.
    Outputs: its response with an X-Correlation-ID header and a matching request log.
    Why: the ID links a client response to its path, status and latency in Render logs.
    """
    correlation_id = str(uuid.uuid4())
    request.state.correlation_id = correlation_id
    started = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Correlation-ID"] = correlation_id
    logger.info(
        "correlation_id=%s method=%s path=%s status=%d latency_s=%.4f",
        correlation_id,
        request.method,
        request.url.path,
        response.status_code,
        time.perf_counter() - started,
    )
    return response


@app.exception_handler(RequestValidationError)
async def report_invalid_body(
    _request: Request, error: RequestValidationError
) -> JSONResponse:
    """Inputs: the request and its Pydantic validation errors.
    Outputs: HTTP 422 with each invalid field's location, message and error type.
    Why: omitting the submitted value keeps the response valid JSON even for NaN."""
    detail = [
        {"loc": list(item["loc"]), "msg": item["msg"], "type": item["type"]}
        for item in error.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": detail})


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    """Inputs: a visit to the service root.
    Outputs: a redirect to /docs.
    Why: the interactive schema gives visitors a way to try the API."""
    return RedirectResponse("/docs")


@app.get(
    "/health", response_model=HealthResponse, responses={503: {"model": HealthResponse}}
)
def health(request: Request) -> HealthResponse | JSONResponse:
    """Inputs: the request's application state, including the loaded bundle.
    Outputs: readiness, model version and Git commit; HTTP 503 when no bundle is loaded.
    Why: deployment checks can verify which release is ready to serve predictions."""
    bundle = request.app.state.bundle
    body = HealthResponse(
        status="ok" if bundle is not None else "model_not_loaded",
        model_loaded=bundle is not None,
        model_version=model_version(bundle),
        git_commit=git_commit(),
    )
    if bundle is None:
        return JSONResponse(status_code=503, content=body.model_dump())
    return body


@app.post(
    "/predict",
    responses={
        500: {"description": "Unexpected error"},
        503: {"description": "Model not loaded"},
    },
)
def predict(payload: PredictRequest, request: Request) -> PredictResponse:
    """Inputs: one symbol's candle window and the bundle in the request's application.
    Outputs: replay risk score, decision time, horizon, symbol and release identifiers.
    Why: a historical assessment can be traced to the model and code that produced it.
    """
    bundle = request.app.state.bundle
    if bundle is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    try:
        result = predict_candles(
            pd.DataFrame([candle.model_dump() for candle in payload.candles]),
            bundle,
            mode="replay",
            as_of=pd.Timestamp.now(tz="UTC"),
            symbol=payload.symbol,
        )
        response = PredictResponse(
            symbol=result["symbol"],
            risk_score=result["risk_score"],
            decision_time=result["decision_time"],
            horizon_minutes=result["horizon_minutes"],
            model_version=model_version(bundle),
            git_commit=git_commit(),
        )
    except ValueError as error:
        logger.warning("Rejected candles: %s", error)
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        logger.exception("Prediction failed")
        raise HTTPException(status_code=500, detail="Internal server error") from error
    record_prediction(request, response)
    return response


def record_prediction(request: Request, response: PredictResponse) -> None:
    """Inputs: the request, carrying its correlation ID and the optional monitor, and its response.
    Outputs: one buffered prediction record when monitoring is on; nothing otherwise.
    Why: the W&B row shares the response's ID; a monitoring error never changes the answer."""
    monitor = request.app.state.monitor
    if monitor is None:
        return
    try:
        monitor.record(
            {
                **response.model_dump(),
                "correlation_id": request.state.correlation_id,
                "logged_at": datetime.now(tz=timezone.utc).isoformat(),
            }
        )
    except Exception:
        logger.exception("Could not buffer the prediction record")
