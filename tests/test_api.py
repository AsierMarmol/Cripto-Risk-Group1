"""Exercise the HTTP contract with a small bundle built from synthetic candles."""

import copy
import json
import logging
from pathlib import Path

import joblib
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from src import api, main
from src.candle_contract import predict_candles
from src.config import load_config
from tests.conftest import (
    PROJECT_ROOT,
    make_clean_candles,
    write_raw_dir,
    write_test_config,
)

SAMPLE_REQUEST = PROJECT_ROOT / "scripts" / "sample_request.json"
RESPONSE_FIELDS = {
    "symbol",
    "risk_score",
    "decision_time",
    "horizon_minutes",
    "model_version",
    "git_commit",
}


@pytest.fixture(name="service_config", scope="module")
def fixture_service_config(tmp_path_factory) -> Path:
    """Build one real bundle in a temporary folder and return its config path."""
    folder = tmp_path_factory.mktemp("api")
    raw_dir = write_raw_dir(folder / "raw", minutes=3 * 24 * 60)
    config_path = write_test_config(folder, raw_dir)
    report = main.run_pipeline(load_config(config_path))
    assert report["quality_gate"]["passed"]
    return config_path


@pytest.fixture(name="bundle", scope="module")
def fixture_bundle(service_config) -> dict:
    """The saved bundle that the service loads."""
    return joblib.load(load_config(service_config)["paths"]["model"])


@pytest.fixture(name="client")
def fixture_client(service_config, monkeypatch):
    """A started service with its model loaded and no image variables set."""
    monkeypatch.setattr(api, "CONFIG_PATH", service_config)
    monkeypatch.delenv("MODEL_VERSION", raising=False)
    monkeypatch.delenv("GIT_COMMIT", raising=False)
    with TestClient(api.app) as client:
        yield client


@pytest.fixture(name="payload")
def fixture_payload() -> dict:
    """A valid request built from 60 synthetic candles."""
    candles = make_clean_candles(60).rename(columns={"trade_count": "trades"})
    candles["open_time"] = candles["open_time"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    names = ["open_time", "open", "high", "low", "close", "volume", "trades"]
    return {"symbol": "BTCUSDT", "candles": candles[names].to_dict("records")}


def test_health_reports_the_loaded_model(client, bundle):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "model_loaded": True,
        "model_version": bundle["metadata"]["model_version"],
        "git_commit": "local",
    }


def test_image_variables_identify_the_release(client, payload, monkeypatch):
    monkeypatch.setenv("MODEL_VERSION", "crypto-volatility-model:v3")
    monkeypatch.setenv("GIT_COMMIT", "abc123")
    for response in (client.get("/health"), client.post("/predict", json=payload)):
        assert response.status_code == 200
        assert response.json()["model_version"] == "crypto-volatility-model:v3"
        assert response.json()["git_commit"] == "abc123"


@pytest.mark.parametrize("fault", ["missing", "malformed", "no_config"])
def test_service_without_a_model_answers_503(
    service_config, tmp_path, payload, monkeypatch, fault
):
    config_path = write_test_config(tmp_path, tmp_path / "raw")
    if fault == "malformed":
        model_path = load_config(config_path)["paths"]["model"]
        model_path.parent.mkdir(parents=True)
        joblib.dump(["not a bundle"], model_path)
    if fault == "no_config":
        config_path.unlink()
    monkeypatch.setattr(api, "CONFIG_PATH", config_path)
    monkeypatch.delenv("MODEL_VERSION", raising=False)
    with TestClient(api.app) as client:
        health = client.get("/health")
        assert health.status_code == 503
        assert health.json()["status"] == "model_not_loaded"
        assert health.json()["model_loaded"] is False
        assert health.json()["model_version"] == "unloaded"
        assert client.post("/predict", json=payload).status_code == 503


def test_load_bundle_names_the_problem(tmp_path):
    with pytest.raises(FileNotFoundError, match="python -m src.main"):
        api.load_bundle(tmp_path / "missing.joblib")
    joblib.dump({"model": None}, tmp_path / "partial.joblib")
    with pytest.raises(ValueError, match="metadata"):
        api.load_bundle(tmp_path / "partial.joblib")


def test_root_redirects_to_docs(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/docs"
    assert client.get("/docs").status_code == 200


@pytest.mark.parametrize("symbol", ["BTCUSDT", "ETHUSDT", "SOLUSDT"])
def test_prediction_matches_the_candle_contract(client, payload, bundle, symbol):
    payload["symbol"] = symbol
    response = client.post("/predict", json=payload)
    assert response.status_code == 200
    body = response.json()
    expected = predict_candles(
        pd.DataFrame(payload["candles"]),
        bundle,
        mode="replay",
        as_of="2026-01-02T00:00:00Z",
        symbol=symbol,
    )
    assert set(body) == RESPONSE_FIELDS
    assert 0 <= body["risk_score"] <= 1
    assert body["risk_score"] == pytest.approx(expected["risk_score"])
    assert body["symbol"] == symbol
    assert body["horizon_minutes"] == 15
    assert body["decision_time"] == "2026-01-01T01:00:00+00:00"
    assert body["model_version"] == bundle["metadata"]["model_version"]
    assert body["git_commit"] == "local"


def test_equal_times_in_another_timezone_give_the_same_score(client, payload):
    expected = client.post("/predict", json=payload).json()
    for candle in payload["candles"]:
        moment = pd.Timestamp(candle["open_time"]).tz_convert("Europe/Madrid")
        candle["open_time"] = moment.isoformat()
    assert client.post("/predict", json=payload).json() == expected


def test_committed_sample_request_is_accepted(client):
    sample = json.loads(SAMPLE_REQUEST.read_text(encoding="utf-8"))
    response = client.post("/predict", json=sample)
    assert response.status_code == 200
    assert response.json()["decision_time"] == "2026-10-01T00:00:00+00:00"


def test_schema_matches_the_configured_symbols_and_window():
    cfg = load_config(PROJECT_ROOT / "config.yaml")
    schema = api.PredictRequest.model_json_schema()["properties"]
    assert schema["symbol"]["enum"] == cfg["rules"]["allowed_symbols"]
    assert api.CANDLE_COUNT == cfg["features"]["windows"]["long"]


BROKEN_BODIES = {
    "empty body": lambda body: body.clear(),
    "59 candles": lambda body: body["candles"].pop(),
    "61 candles": lambda body: body["candles"].append(dict(body["candles"][-1])),
    "extra request field": lambda body: body.update(note="x"),
    "extra candle field": lambda body: body["candles"][0].update(note="x"),
    "missing candle field": lambda body: body["candles"][0].pop("close"),
    "unknown symbol": lambda body: body.update(symbol="DOGEUSDT"),
    "negative price": lambda body: body["candles"][5].update(low=-1.0),
    "zero price": lambda body: body["candles"][5].update(open=0),
    "negative volume": lambda body: body["candles"][5].update(volume=-1.0),
    "negative trades": lambda body: body["candles"][5].update(trades=-1),
    "fractional trades": lambda body: body["candles"][5].update(trades=1.5),
    "huge trades": lambda body: body["candles"][5].update(trades=10**30),
    "text price": lambda body: body["candles"][5].update(open="100"),
    "boolean price": lambda body: body["candles"][5].update(open=True),
    "low above high": lambda body: body["candles"][5].update(low=1e9),
    "no timezone": lambda body: body["candles"][5].update(
        open_time="2026-01-01T00:05:00"
    ),
    "numeric time": lambda body: body["candles"][5].update(open_time=1767225900),
    "unreadable time": lambda body: body["candles"][5].update(open_time="noon"),
    "time with seconds": lambda body: body["candles"][5].update(
        open_time="2026-01-01T00:05:30Z"
    ),
    "duplicated minute": lambda body: body["candles"][5].update(
        open_time="2026-01-01T00:04:00Z"
    ),
    "missing minute": lambda body: body["candles"][59].update(
        open_time="2026-01-01T01:00:00Z"
    ),
    "unordered": lambda body: body["candles"].reverse(),
    "year 9999": lambda body: body["candles"][59].update(
        open_time="9999-12-31T23:59:00Z"
    ),
}


@pytest.mark.parametrize("case", BROKEN_BODIES)
def test_broken_body_is_rejected(client, payload, case):
    body = copy.deepcopy(payload)
    BROKEN_BODIES[case](body)
    response = client.post("/predict", json=body)
    assert response.status_code == 422, response.text
    assert response.json()["detail"]


@pytest.mark.parametrize("token", ["NaN", "Infinity", "-Infinity"])
def test_non_finite_number_is_rejected(client, payload, token):
    payload["candles"][5]["open"] = "REPLACE"
    text = json.dumps(payload).replace('"REPLACE"', token)
    response = client.post(
        "/predict", content=text, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "candles", 5, "open"]


def test_window_that_is_not_complete_yet_is_rejected(client, payload):
    start = pd.Timestamp.now(tz="UTC").floor("min") + pd.Timedelta("1h")
    for minute, candle in enumerate(payload["candles"]):
        candle["open_time"] = (start + pd.Timedelta(minutes=minute)).isoformat()
    response = client.post("/predict", json=payload)
    assert response.status_code == 422
    assert "not completed" in response.json()["detail"]


def test_unexpected_error_is_logged_and_hidden(client, payload, monkeypatch, caplog):
    def explode(*_args, **_kwargs):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(api, "predict_candles", explode)
    with caplog.at_level(logging.ERROR, logger="src.api"):
        response = client.post("/predict", json=payload)
    assert response.status_code == 500
    assert "secret detail" not in response.text
    assert "secret detail" in caplog.text


def test_each_response_has_its_own_logged_correlation_id(client, caplog):
    with caplog.at_level(logging.INFO, logger="src.api"):
        ids = [client.get("/health").headers["x-correlation-id"] for _ in range(2)]
    assert ids[0] != ids[1]
    for correlation_id in ids:
        line = next(text for text in caplog.messages if correlation_id in text)
        assert "path=/health status=200 latency_s=" in line
