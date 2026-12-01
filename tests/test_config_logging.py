"""Runtime configuration, command exit status and logging contracts."""

import logging

import pytest
import yaml

from src import config, logger, main


def test_config_relative_to_file(config_path, monkeypatch, tmp_path):
    settings = yaml.safe_load(config_path.read_text())
    settings["paths"]["log_file"] = "run/pipeline.log"
    config_path.write_text(yaml.safe_dump(settings))
    monkeypatch.chdir(tmp_path.parent)
    assert (
        config.load_config(config_path)["paths"]["log_file"]
        == tmp_path / "run/pipeline.log"
    )


@pytest.mark.parametrize("body", ["", "[", "[]", "paths: []", "paths: {}"])
def test_invalid_config(tmp_path, body):
    path = tmp_path / "config.yaml"
    path.write_text(body)
    with pytest.raises((ValueError, KeyError)):
        config.load_config(path)


def test_missing_config(tmp_path, caplog):
    path = tmp_path / "missing.yaml"
    with pytest.raises(FileNotFoundError):
        config.load_config(path)
    assert main.main(["--config", str(path)]) == 1
    assert sum(record.levelno == logging.ERROR for record in caplog.records) == 1


def test_invalid_path_value(config_path):
    settings = yaml.safe_load(config_path.read_text())
    settings["paths"]["model"] = 42
    config_path.write_text(yaml.safe_dump(settings))
    with pytest.raises(ValueError, match="model"):
        config.load_config(config_path)


def test_logging_reconfiguration(tmp_path, capsys):
    path = tmp_path / "logs" / "pipeline.log"
    for _ in range(2):
        logger.configure_logging("info", path)
    logging.getLogger("src.demo").info("test marker")
    assert path.read_text().count("test marker") == 1
    assert capsys.readouterr().err.count("test marker") == 1
    logger.configure_logging("WARNING")
    logging.getLogger("src.demo").warning("console only")
    assert "console only" in capsys.readouterr().err
    assert "console only" not in path.read_text()


def test_unknown_level():
    with pytest.raises(ValueError, match="level"):
        logger.configure_logging("invalid")


def test_missing_path_key(config_path):
    settings = yaml.safe_load(config_path.read_text())
    del settings["paths"]["model"]
    config_path.write_text(yaml.safe_dump(settings))
    with pytest.raises(KeyError, match="model"):
        config.load_config(config_path)
