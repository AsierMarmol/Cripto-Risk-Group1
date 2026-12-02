"""Exercise buffered inference monitoring offline: a fake uploader, then W&B in offline mode."""

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from src import api, monitoring
from tests.test_api import (  # noqa: F401  (shared fixtures)
    fixture_bundle,
    fixture_payload,
    fixture_service_config,
)


class FakeUploader:
    """Keep each uploaded batch in memory; optionally fail."""

    def __init__(self, error: Exception | None = None) -> None:
        self.batches: list[list[dict]] = []
        self.error = error
        self.lock = threading.Lock()

    def __call__(self, batch: list[dict]) -> None:
        if self.error is not None:
            raise self.error
        with self.lock:
            self.batches.append(batch)


def record(number: int) -> dict:
    """One synthetic prediction record."""
    return {
        "correlation_id": f"id-{number}",
        "logged_at": "2026-12-02T12:00:00+00:00",
        "decision_time": "2026-10-01T00:00:00+00:00",
        "symbol": "BTCUSDT",
        "risk_score": 0.25,
        "horizon_minutes": 15,
        "model_version": "crypto-volatility-model:v1",
        "git_commit": "abc123",
    }


@pytest.fixture(name="fake")
def fixture_fake() -> FakeUploader:
    return FakeUploader()


@pytest.fixture(name="monitored")
def fixture_monitored(service_config, fake, monkeypatch):
    """A started service whose monitor uploads to the fake."""
    monkeypatch.setattr(api, "CONFIG_PATH", service_config)
    monkeypatch.setenv("MODEL_VERSION", "crypto-volatility-model:v1")
    monkeypatch.setenv("GIT_COMMIT", "abc123")
    monitor = monitoring.PredictionMonitor(fake)
    monkeypatch.setattr(monitoring, "from_environment", lambda _project: monitor)
    with TestClient(api.app) as client:
        yield client, monitor


def test_partial_buffer_waits_for_a_full_batch(fake):
    monitor = monitoring.PredictionMonitor(fake)
    assert all(monitor.record(record(i)) is None for i in range(19))
    assert monitor.pending() == 19
    assert fake.batches == []


def test_twentieth_record_uploads_the_batch_in_the_background(fake):
    monitor = monitoring.PredictionMonitor(fake)
    futures = [monitor.record(record(i)) for i in range(20)]
    assert futures[-1].result(timeout=10) is True
    assert monitor.pending() == 0
    assert monitor.uploaded == 20 and monitor.failed == 0
    assert fake.batches == [[record(i) for i in range(20)]]


def test_extra_fields_are_dropped_and_missing_fields_rejected(fake):
    monitor = monitoring.PredictionMonitor(fake, batch_size=1)
    monitor.record({**record(0), "candles": "not logged"}).result(timeout=10)
    assert list(fake.batches[0][0]) == list(monitoring.COLUMNS)
    incomplete = record(1)
    del incomplete["git_commit"]
    with pytest.raises(ValueError, match="git_commit"):
        monitor.record(incomplete)


def test_batch_size_must_be_positive(fake):
    with pytest.raises(ValueError, match="at least 1"):
        monitoring.PredictionMonitor(fake, batch_size=0)


def test_concurrent_arrivals_are_each_uploaded_exactly_once(fake):
    monitor = monitoring.PredictionMonitor(fake)
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = list(pool.map(monitor.record, [record(i) for i in range(200)]))
    for future in futures:
        if future is not None:
            future.result(timeout=10)
    ids = [row["correlation_id"] for batch in fake.batches for row in batch]
    assert sorted(ids) == sorted(f"id-{i}" for i in range(200))
    assert [len(batch) for batch in fake.batches] == [20] * 10
    assert monitor.uploaded == 200 and monitor.pending() == 0


def test_upload_failure_is_counted_and_logged_never_reported_as_success(caplog):
    monitor = monitoring.PredictionMonitor(FakeUploader(ConnectionError("network down")))
    with caplog.at_level(logging.INFO, logger="src.monitoring"):
        futures = [monitor.record(record(i)) for i in range(20)]
        assert futures[-1].result(timeout=10) is False
    assert monitor.failed == 20 and monitor.uploaded == 0
    assert "Inference upload FAILED: 20 prediction records" in caplog.text
    assert "network down" in caplog.text
    assert "upload complete" not in caplog.text


def test_close_uploads_the_remaining_records(fake):
    monitor = monitoring.PredictionMonitor(fake)
    for i in range(3):
        monitor.record(record(i))
    monitor.close()
    assert fake.batches == [[record(i) for i in range(3)]]
    empty = monitoring.PredictionMonitor(fake)
    empty.close()
    assert len(fake.batches) == 1


def test_api_ids_match_across_response_log_and_table(monitored, payload, fake, caplog):
    client, monitor = monitored
    responses = []
    with caplog.at_level(logging.INFO, logger="src.api"):
        for _ in range(20):
            responses.append(client.post("/predict", json=payload))
    assert all(response.status_code == 200 for response in responses)
    deadline = time.monotonic() + 10
    while not fake.batches and time.monotonic() < deadline:
        time.sleep(0.05)
    (batch,) = fake.batches
    sent = [response.headers["X-Correlation-ID"] for response in responses]
    assert [row["correlation_id"] for row in batch] == sent
    for response, row in zip(responses, batch):
        body = response.json()
        assert {key: row[key] for key in body} == body
        assert row["model_version"] == "crypto-volatility-model:v1"
        assert row["git_commit"] == "abc123"
        line = next(text for text in caplog.messages if row["correlation_id"] in text)
        assert "path=/predict status=200" in line and "latency_s=" in line
    assert monitor.uploaded == 20


def test_failed_requests_create_no_prediction_records(monitored, payload):
    client, monitor = monitored
    extra = {**payload, "unexpected": 1}
    short = {**payload, "candles": payload["candles"][:59]}
    unknown = {**payload, "symbol": "DOGEUSDT"}
    for body in (extra, short, unknown):
        assert client.post("/predict", json=body).status_code == 422
    client.get("/health")
    assert monitor.pending() == 0
    client.post("/predict", json=payload)
    assert monitor.pending() == 1


def test_unloaded_model_creates_no_record(monitored, payload):
    client, monitor = monitored
    client.app.state.bundle = None
    assert client.post("/predict", json=payload).status_code == 503
    assert monitor.pending() == 0


def test_buffer_error_never_fails_a_valid_prediction(monitored, payload, monkeypatch, caplog):
    client, monitor = monitored

    def broken(_record):
        raise RuntimeError("buffer closed")

    monkeypatch.setattr(monitor, "record", broken)
    with caplog.at_level(logging.ERROR, logger="src.api"):
        response = client.post("/predict", json=payload)
    assert response.status_code == 200
    assert "Could not buffer the prediction record" in caplog.text


def test_upload_failure_never_fails_a_valid_prediction(service_config, payload, monkeypatch):
    monkeypatch.setattr(api, "CONFIG_PATH", service_config)
    monitor = monitoring.PredictionMonitor(FakeUploader(OSError("quota")), batch_size=1)
    monkeypatch.setattr(monitoring, "from_environment", lambda _project: monitor)
    with TestClient(api.app) as client:
        assert client.post("/predict", json=payload).status_code == 200
    assert monitor.failed == 1


def test_monitor_startup_error_leaves_the_service_serving(service_config, payload, monkeypatch, caplog):
    monkeypatch.setattr(api, "CONFIG_PATH", service_config)

    def broken(_project):
        raise RuntimeError("bad monitoring settings")

    monkeypatch.setattr(monitoring, "from_environment", broken)
    with caplog.at_level(logging.ERROR, logger="src.api"), TestClient(api.app) as client:
        assert client.get("/health").status_code == 200
        assert client.post("/predict", json=payload).status_code == 200
        assert client.app.state.monitor is None
    assert "Inference monitoring could not start" in caplog.text


@pytest.mark.parametrize("mode", [None, "", "disabled", "dryrun"])
def test_monitoring_is_off_unless_requested(mode, monkeypatch, caplog):
    if mode is None:
        monkeypatch.delenv("WANDB_MODE", raising=False)
    else:
        monkeypatch.setenv("WANDB_MODE", mode)
    with caplog.at_level(logging.INFO, logger="src.monitoring"):
        assert monitoring.from_environment("crypto-volatility") is None
    assert "Inference monitoring is off" in caplog.text


def test_disabled_service_predicts_without_a_monitor(service_config, payload, monkeypatch):
    monkeypatch.setattr(api, "CONFIG_PATH", service_config)
    with TestClient(api.app) as client:
        assert client.app.state.monitor is None
        assert client.post("/predict", json=payload).status_code == 200


def test_online_mode_needs_an_api_key(monkeypatch, caplog):
    monkeypatch.setenv("WANDB_MODE", "online")
    monkeypatch.delenv("WANDB_API_KEY", raising=False)
    with caplog.at_level(logging.WARNING, logger="src.monitoring"):
        assert monitoring.from_environment("crypto-volatility") is None
    assert "needs WANDB_API_KEY" in caplog.text


def test_online_mode_with_a_key_starts_a_monitor(monkeypatch):
    monkeypatch.setenv("WANDB_MODE", "Online")
    monkeypatch.setenv("WANDB_API_KEY", "placeholder-not-a-real-key")
    monkeypatch.setenv("WANDB_ENTITY", "team")
    monitor = monitoring.from_environment("crypto-volatility")
    assert isinstance(monitor, monitoring.PredictionMonitor)
    monitor.close()


class FakeRun:
    """The two run attributes link_model reads."""

    def __init__(self, offline: bool = False, error: Exception | None = None) -> None:
        self.offline = offline
        self.error = error
        self.used: list[str] = []

    def use_artifact(self, name: str) -> None:
        if self.error is not None:
            raise self.error
        self.used.append(name)


def test_online_run_links_the_registry_model():
    run = FakeRun()
    monitoring.link_model(run, "team", "crypto-volatility", "crypto-volatility-model:v1")
    monitoring.link_model(run, None, "crypto-volatility", "crypto-volatility-model:v1")
    assert run.used == [
        "team/crypto-volatility/crypto-volatility-model:v1",
        "crypto-volatility/crypto-volatility-model:v1",
    ]


@pytest.mark.parametrize("version, offline", [("local-test", False), ("crypto-volatility-model:v1", True)])
def test_no_link_offline_or_for_a_local_version(version, offline):
    run = FakeRun(offline=offline)
    monitoring.link_model(run, "team", "crypto-volatility", version)
    assert run.used == []


def test_failed_link_is_logged_and_the_table_still_uploads(caplog):
    run = FakeRun(error=ValueError("not found"))
    with caplog.at_level(logging.WARNING, logger="src.monitoring"):
        monitoring.link_model(run, "team", "crypto-volatility", "crypto-volatility-model:v9")
    assert "Could not link crypto-volatility-model:v9" in caplog.text


def test_real_wandb_client_writes_the_table_offline(tmp_path, monkeypatch):
    monkeypatch.setenv("WANDB_MODE", "offline")
    monkeypatch.setenv("WANDB_SILENT", "true")
    monkeypatch.setattr(monitoring.tempfile, "gettempdir", lambda: str(tmp_path))
    upload = monitoring.wandb_uploader("crypto-volatility", None, "offline")
    upload([record(i) for i in range(20)])
    runs = list((tmp_path / "wandb").glob("offline-run-*"))
    assert len(runs) == 1
    tables = list(runs[0].rglob(f"{monitoring.TABLE_NAME}*.table.json"))
    assert len(tables) == 1
    assert "id-19" in tables[0].read_text(encoding="utf-8")
