"""Verify the DVC training command produces identical files across runner settings."""

import hashlib
import os
import platform
import subprocess
import sys
from pathlib import Path

from tests.conftest import PROJECT_ROOT, write_test_config


def test_training_outputs_match_across_runner_settings(tmp_path: Path, raw_dir: Path):
    results = []
    for threads in ("1", "4"):
        checkout = tmp_path / f"runner-{threads}"
        checkout.mkdir()
        config = write_test_config(checkout, raw_dir)
        env = {
            **os.environ,
            "OMP_NUM_THREADS": threads,
            "OMP_THREAD_LIMIT": threads,
            "OPENBLAS_NUM_THREADS": threads,
            "MKL_NUM_THREADS": threads,
            "PYTHONHASHSEED": threads,
        }
        if sys.platform == "linux" and platform.machine() == "x86_64":
            env.pop("NPY_ENABLE_CPU_FEATURES", None)
            env["NPY_DISABLE_CPU_FEATURES"] = "" if threads == "1" else "X86_V4"
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "scripts.reproduce_pipeline",
                "--config",
                str(config),
            ],
            cwd=PROJECT_ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=90,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        files = (
            "models/model.joblib",
            "reports/metrics.json",
            "reports/predictions.csv",
        )
        results.append(
            {
                name: hashlib.sha256((checkout / name).read_bytes()).hexdigest()
                for name in files
            }
        )
    assert results[0] == results[1]
