"""Fetch a model for a release image and emit its concrete W&B version."""

import argparse
import os
import sys
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None, api: Any = None) -> str:
    """Install the selected artifact and report MODEL_VERSION to the caller."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=REPO_ROOT / "config.yaml")
    parser.add_argument("--alias", default="prod")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from src.registry import download_by_alias

    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    output = args.output or args.config.resolve().parent / cfg["paths"]["model"]
    version = download_by_alias(cfg, args.alias, output, api=api)
    result = f"MODEL_VERSION={version}"
    if github_output := os.getenv("GITHUB_OUTPUT"):
        with Path(github_output).open("a", encoding="utf-8") as handle:
            handle.write(result + "\n")
    print(result)
    return version


if __name__ == "__main__":
    main()
