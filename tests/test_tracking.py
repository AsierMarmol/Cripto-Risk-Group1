"""Exercise training telemetry through the CLI using synthetic candles and a fake SDK."""

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml

from src import main, tracking


@pytest.fixture
def sdk(monkeypatch):
    client = Mock(spec=["init", "Artifact"])
    client.init.return_value = Mock(
        spec=["log", "log_artifact", "finish", "summary", "url"]
    )
    client.init.return_value.summary = {}
    client.init.return_value.url = None
    client.Artifact.return_value = Mock(spec=["add_file"])
    monkeypatch.setitem(sys.modules, "wandb", client)
    monkeypatch.delenv("WANDB_API_KEY", raising=False)
    monkeypatch.delenv("ML_RAW_DIR", raising=False)
    monkeypatch.setenv("WANDB_MODE", "offline")
    return client


def configure_test_run(path, *, enabled=True, reject=False):
    settings = yaml.safe_load(path.read_text(encoding="utf-8"))
    settings["wandb"] = {
        "enabled": enabled,
        "project": "crypto-volatility",
        "model_artifact_name": "crypto-volatility-model",
        "job_type": "training-pipeline",
        "name": "synthetic-baseline",
        "tags": ["test"],
    }
    if reject:
        settings["quality_gate"]["min_ratio_vs_benchmark"] = 1000
    path.write_text(yaml.safe_dump(settings), encoding="utf-8")
    return settings


@pytest.mark.parametrize("reject", [False, True], ids=["passed-gate", "failed-gate"])
def test_track_gate_outcome(config_path, sdk, reject):
    cfg = configure_test_run(config_path, reject=reject)
    model = Path(cfg["paths"]["model"])
    if reject:
        model.parent.mkdir(parents=True)
        model.write_bytes(b"earlier run")
    assert main.main(["--config", str(config_path)]) == int(reject)
    report = json.loads(Path(cfg["paths"]["metrics"]).read_text())
    sdk.init.assert_called_once()
    assert sdk.init.call_args.kwargs["project"] == cfg["wandb"]["project"]
    run = sdk.init.return_value
    logged = {k: v for call in run.log.call_args_list for k, v in call.args[0].items()}
    assert logged["quality_gate/passed"] == (not reject)
    assert logged["quality_gate/threshold"] == report["quality_gate"]["threshold"]
    for section in ("validation", "benchmark_validation"):
        for key in [
            "average_precision",
            *(f"average_precision_{s}" for s in cfg["rules"]["allowed_symbols"]),
        ]:
            assert logged[f"{section}/{key}"] == report[section][key]
    run.finish.assert_called_once_with(exit_code=int(reject))
    assert run.summary["raw_file_count"] == len(report["evidence"]["data_manifest"])
    assert len(run.summary["data_manifest_sha256"]) == 64
    if reject:
        sdk.Artifact.assert_not_called()
        run.log_artifact.assert_not_called()
        assert model.read_bytes() == b"earlier run"
        assert not any(key.startswith("test/") for key in logged)
    else:
        assert logged["test/average_precision"] == report["test"]["average_precision"]
        assert model.is_file()
        sdk.Artifact.assert_called_once_with(
            name=cfg["wandb"]["model_artifact_name"],
            type="model",
            metadata={
                "sha256": report["artifact_sha256"],
                "calibration_status": "uncalibrated",
            },
        )
        artifact = sdk.Artifact.return_value
        artifact.add_file.assert_called_once_with(str(model))
        run.log_artifact.assert_called_once_with(artifact)


@pytest.mark.parametrize("enabled,mode", [(False, "offline"), (True, "disabled")])
def test_disabled_tracking_keeps_the_pipeline_off_wandb(
    config_path, sdk, monkeypatch, enabled, mode
):
    configure_test_run(config_path, enabled=enabled)
    monkeypatch.setenv("WANDB_MODE", mode)
    assert main.main(["--config", str(config_path)]) == 0
    assert sdk.mock_calls == []


def test_training_error_finishes_run_without_artifact(config_path, sdk):
    cfg = configure_test_run(config_path)
    next(Path(cfg["paths"]["raw_dir"]).glob("*.csv")).unlink()
    assert main.main(["--config", str(config_path)]) == 1
    sdk.init.return_value.finish.assert_called_once_with(exit_code=1)
    sdk.init.return_value.log_artifact.assert_not_called()


def test_missing_model_cannot_be_logged(tmp_path, sdk):
    report = {
        "quality_gate": {"passed": True, "threshold": 0.6},
        "artifact": str(tmp_path / "missing.joblib"),
    }
    run = sdk.init.return_value
    with pytest.raises(FileNotFoundError, match="Gated model"):
        tracking.log_outcome(run, report, {"wandb": {"model_artifact_name": "example"}})
    run.log.assert_called_once()
    run.log_artifact.assert_not_called()


@pytest.mark.parametrize("options", [None, {"enabled": "false"}])
def test_invalid_tracking_config_never_starts_sdk(options, sdk):
    with pytest.raises(ValueError, match="wandb"):
        tracking.start_run({"wandb": options})
    assert sdk.mock_calls == []


def test_lineage_reads_the_pointers_at_the_training_commit(tmp_path):
    def git(*args):
        return subprocess.check_output(
            ["git", "-C", str(tmp_path), *args], text=True
        ).strip()

    git("init", "-q")
    assets = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
    raw = tmp_path / "data/raw"
    raw.mkdir(parents=True)
    pointer = raw / "BTCUSDT.dvc"
    expected = "a" * 32 + ".dir"
    pointer.write_text(yaml.safe_dump({"outs": [{"path": "BTCUSDT", "md5": expected}]}))
    git("add", "data/raw/BTCUSDT.dvc")
    git(
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-qm",
        "Synthetic pointer",
    )
    head = git("rev-parse", "HEAD")
    pointer.write_text("changed after commit")
    lineage = tracking.run_lineage(assets, tmp_path)
    assert lineage["git_commit"] == head
    assert lineage["raw_data_md5"] == {
        "BTCUSDT": expected,
        "ETHUSDT": None,
        "SOLUSDT": None,
    }
