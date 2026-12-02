"""Report completed training evaluations to an explicitly enabled W&B run."""

import hashlib
import json
import logging
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger(__name__)


def run_lineage(
    assets: list[str], repo_root: Path = Path(__file__).resolve().parents[1]
) -> dict:
    """Inputs: asset symbols and the Git checkout used for training.
    Outputs: its commit and each asset's DVC MD5, with None for unavailable values.
    Why: reading pointers from that commit ties the run to its versioned inputs."""

    def git(*args: str) -> str:
        """Return the requested Git metadata, or empty text if unavailable."""
        result = subprocess.run(
            ["git", "-C", str(repo_root), *args],
            capture_output=True,
            text=True,
            timeout=15,
        )
        return result.stdout.strip() if result.returncode == 0 else ""

    commit = git("rev-parse", "HEAD")
    hashes = dict.fromkeys(assets)
    for symbol in assets:
        pointer = git("show", f"{commit}:data/raw/{symbol}.dvc") if commit else ""
        if pointer:
            outs = (yaml.safe_load(pointer) or {}).get("outs", [])
            digest = next(
                (out.get("md5") for out in outs if out.get("path") == symbol), None
            )
            if not re.fullmatch(r"[a-fA-F0-9]{32}(?:\.dir)?", digest or ""):
                raise ValueError(f"Invalid DVC pointer for {symbol}")
            hashes[symbol] = digest
    return {"git_commit": commit or None, "raw_data_md5": hashes}


def start_run(cfg: dict) -> Any:
    """Inputs: pipeline settings and the W&B environment for this process.
    Outputs: a training run with configuration and lineage, or None when disabled.
    Why: tracked runs can be reproduced while CI can train without registry access."""
    options = cfg.get("wandb", {})
    if not isinstance(options, dict) or not isinstance(
        options.get("enabled", False), bool
    ):
        raise ValueError("wandb must be a mapping with a boolean enabled flag")
    if not options.get("enabled", False) or os.getenv("WANDB_MODE") == "disabled":
        return None

    import wandb

    run = wandb.init(
        entity=os.getenv("WANDB_ENTITY"),
        project=options["project"],
        name=options.get("name"),
        job_type=options.get("job_type", "training-pipeline"),
        tags=options.get("tags"),
        config={
            **{
                key: cfg[key]
                for key in (
                    "problem",
                    "columns",
                    "data",
                    "rules",
                    "features",
                    "feature_definitions",
                    "target",
                    "split",
                    "training",
                    "quality_gate",
                    "scope",
                )
                if key in cfg
            },
            **run_lineage(cfg["rules"]["allowed_symbols"]),
        },
    )
    if run.url:
        logger.info("W&B run: %s", run.url)
    return run


def log_outcome(run: Any, report: dict, cfg: dict) -> None:
    """Inputs: an optional W&B run, the measured evaluation report and artifact settings.
    Outputs: records metrics on the run and logs a model artifact only for a passing gate.
    Why: rejected runs retain evaluation evidence without adding a release candidate."""
    if run is None:
        return
    gate = report["quality_gate"]
    metrics = {
        f"{section}/{key}": value
        for section in ("validation", "benchmark_validation", "test", "benchmark_test")
        for key, value in report.get(section, {}).items()
    }
    metrics.update(
        {
            "quality_gate/passed": gate["passed"],
            "quality_gate/threshold": gate["threshold"],
        }
    )
    manifest = report.get("evidence", {}).get("data_manifest")
    if manifest is not None:
        digest = hashlib.sha256(
            json.dumps(manifest, sort_keys=True).encode()
        ).hexdigest()
        run.summary["data_manifest_sha256"] = digest
        run.summary["raw_file_count"] = len(manifest)
    run.log(metrics)
    if gate["passed"]:
        import wandb

        model_path = Path(report["artifact"])
        if not model_path.is_file():
            raise FileNotFoundError(f"Gated model file is missing: {model_path}")
        artifact = wandb.Artifact(
            name=cfg["wandb"]["model_artifact_name"],
            type="model",
            metadata={
                "sha256": report["artifact_sha256"],
                "calibration_status": "uncalibrated",
            },
        )
        artifact.add_file(str(model_path))
        run.log_artifact(artifact)
