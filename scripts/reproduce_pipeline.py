"""Start the DVC training process with the numeric runtime used by the Linux lock."""

import os
import platform
import subprocess
import sys


def main(arguments: list[str]) -> int:
    """Inputs: the usual src.main command-line arguments.
    Outputs: the training process exit code.
    Why: NumPy, OpenMP and glibc select their execution paths at process startup.
    """
    env = os.environ.copy()
    # The fitted histogram bin mapper serializes its OpenMP thread count.
    env.update(OMP_NUM_THREADS="2", OMP_THREAD_LIMIT="2", OPENBLAS_NUM_THREADS="1")
    if sys.platform == "linux" and platform.machine() == "x86_64":
        # Keep price logarithms on the same NumPy and libm kernels on different runners.
        env.pop("NPY_DISABLE_CPU_FEATURES", None)
        env["NPY_ENABLE_CPU_FEATURES"] = "X86_V2"
        tunables = [
            item
            for item in env.get("GLIBC_TUNABLES", "").split(":")
            if item and not item.startswith("glibc.cpu.hwcaps=")
        ]
        tunables.append("glibc.cpu.hwcaps=-AVX,-AVX2,-AVX512F,-FMA,-FMA4")
        env["GLIBC_TUNABLES"] = ":".join(tunables)
    return subprocess.run(
        [sys.executable, "-m", "src.main", *arguments], env=env, check=False
    ).returncode


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
