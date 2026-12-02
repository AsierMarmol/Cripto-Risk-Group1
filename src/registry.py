"""Fetch one immutable model artifact version through a W&B alias."""

import hashlib
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

SOURCE_NAME = "wandb"


def download_by_alias(
    cfg: dict, alias: str | None, output: Path, api: Any = None
) -> str:
    """Inputs: registry settings, optional alias, destination path and optional W&B client.
    Outputs: the concrete artifact identifier after its SHA-256-verified bundle is installed.
    Why: resolving the alias once and replacing the file atomically keeps the release consistent.
    """
    entity = os.getenv("WANDB_ENTITY")
    if not entity:
        raise ValueError("Set WANDB_ENTITY to the team that owns the model")
    options = cfg["wandb"]
    name = options["model_artifact_name"]
    alias = alias or os.getenv("WANDB_MODEL_ALIAS", "prod")
    ref = f"{entity}/{options['project']}/{name}:{alias}"
    if api is None:
        import wandb

        api = wandb.Api()
    artifact = api.artifact(ref, type="model")
    if not re.fullmatch(r"v[0-9]+", artifact.version or ""):
        raise ValueError(f"No concrete W&B version was returned for {ref}")
    filename = Path(cfg["paths"]["model"]).name
    entry = artifact.get_entry(filename)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as staging:
        source = Path(entry.download(root=staging))
        with source.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        if checksum != artifact.metadata.get("sha256"):
            raise ValueError(f"Model SHA-256 verification failed for {ref}")
        os.replace(source, output)
    return f"{name}:{artifact.version}"
