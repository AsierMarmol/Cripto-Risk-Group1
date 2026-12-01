"""Exercise release model resolution against an in-memory registry client."""

import hashlib
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml

from scripts import fetch_prod_model
from src import registry


@pytest.fixture
def registry_setup(tmp_path, monkeypatch):
    cfg = {
        "paths": {"model": "models/model.joblib"},
        "wandb": {"project": "test-project", "model_artifact_name": "risk-model"},
    }
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(cfg))
    monkeypatch.setenv("WANDB_ENTITY", "test-team")
    monkeypatch.delenv("WANDB_MODEL_ALIAS", raising=False)
    api = Mock()
    artifact = api.artifact.return_value
    artifact.version = "v7"
    artifact.metadata = {"sha256": hashlib.sha256(b"model bytes").hexdigest()}

    def download(root):
        entry = Path(root) / "model.joblib"
        entry.write_bytes(b"model bytes")
        return str(entry)

    artifact.get_entry.return_value.download.side_effect = download
    return cfg, path, api


@pytest.mark.parametrize("github", [True, False])
def test_release_fetches_one_concrete_version(
    registry_setup, tmp_path, monkeypatch, capsys, github
):
    cfg, path, api = registry_setup
    output = tmp_path / cfg["paths"]["model"]
    envfile = tmp_path / "actions-output"
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    if github:
        envfile.write_text("OTHER=existing\n")
        monkeypatch.setenv("GITHUB_OUTPUT", str(envfile))
    monkeypatch.chdir(tmp_path.parent)
    sdk = Mock()
    sdk.Api.return_value = api
    monkeypatch.setitem(sys.modules, "wandb", sdk)
    assert fetch_prod_model.main(["--config", str(path)]) == "risk-model:v7"
    api.artifact.assert_called_once_with(
        "test-team/test-project/risk-model:prod", type="model"
    )
    api.artifact.return_value.get_entry.assert_called_once_with("model.joblib")
    assert output.read_bytes() == b"model bytes"
    assert capsys.readouterr().out.strip() == "MODEL_VERSION=risk-model:v7"
    if github:
        assert envfile.read_text().splitlines() == [
            "OTHER=existing",
            "MODEL_VERSION=risk-model:v7",
        ]


@pytest.mark.parametrize(
    "failure", ["absent-alias", "missing-entry", "bad-version", "bad-checksum"]
)
def test_failed_download_preserves_previous_model(registry_setup, tmp_path, failure):
    cfg, _, api = registry_setup
    output = tmp_path / "previous.joblib"
    output.write_bytes(b"accepted")
    artifact = api.artifact.return_value
    if failure == "absent-alias":
        api.artifact.side_effect = LookupError("unknown alias")
    elif failure == "missing-entry":
        artifact.get_entry.side_effect = KeyError("missing model")
    elif failure == "bad-version":
        artifact.version = "prod"
    else:
        artifact.metadata["sha256"] = "0" * 64
    with pytest.raises((ValueError, KeyError, LookupError)):
        registry.download_by_alias(cfg, "prod", output, api=api)
    assert output.read_bytes() == b"accepted"


def test_registry_requires_entity(registry_setup, tmp_path, monkeypatch):
    cfg, _, api = registry_setup
    monkeypatch.delenv("WANDB_ENTITY")
    with pytest.raises(ValueError, match="WANDB_ENTITY"):
        registry.download_by_alias(cfg, "prod", tmp_path / "model.joblib", api=api)
    api.artifact.assert_not_called()
