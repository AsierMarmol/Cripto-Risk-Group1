"""Read the batch and inference configuration without importing training dependencies."""

from pathlib import Path

import yaml

REQUIRED_SECTIONS = (
    "paths",
    "problem",
    "columns",
    "data",
    "rules",
    "features",
    "target",
    "split",
    "training",
    "quality_gate",
    "logging",
    "feature_definitions",
    "scope",
)
REQUIRED_PATHS = (
    "raw_dir",
    "clean_data",
    "model",
    "predictions",
    "metrics",
    "log_file",
)


def load_config(path: str | Path = "config.yaml") -> dict:
    """Inputs: the path to the project's YAML configuration.
    Outputs: the validated settings with file paths resolved against the YAML directory.
    Why: training and serving use the same files regardless of their working directory.
    """
    source = Path(path).resolve()
    try:
        cfg = yaml.safe_load(source.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML in {source}: {exc}") from exc
    if not isinstance(cfg, dict):
        raise ValueError(f"{source} must contain a mapping of sections")
    for section in REQUIRED_SECTIONS:
        if section not in cfg:
            raise KeyError(f"Missing configuration section: {section}")
        if not isinstance(cfg[section], dict):
            raise ValueError(f"Configuration section {section} must be a mapping")
    for key in REQUIRED_PATHS:
        if key not in cfg["paths"]:
            raise KeyError(f"Missing configuration path: {key}")
    for key, value in cfg["paths"].items():
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"paths.{key} must be a nonempty string")
        cfg["paths"][key] = (source.parent / value).resolve()
    return cfg
