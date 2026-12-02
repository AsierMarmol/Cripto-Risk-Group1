"""Smoke test for a running Crypto Volatility API (local, Docker or Render).
Inputs: the service URL and scripts/sample_request.json (60 real BTCUSDT candles).
Outputs: log lines; exit code 0 when every check passes and 1 on any failed check.
Used by: developers, CI/CD and the grader.
Why: prove that the deployed service answers /health and /predict as the contract says.

Local:  python scripts/smoke_test.py --url http://127.0.0.1:8000
Live:   add --expect-commit and --expect-model-version to prove which release is online

Only the standard library is used, so it runs without installing packages."""

import argparse
import http.client
import json
import logging
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

logger = logging.getLogger(__name__)

SAMPLE_REQUEST = Path(__file__).resolve().parent / "sample_request.json"
REQUEST_TIMEOUT_SECONDS = 60.0


class SmokeTestError(Exception):
    """A check of the running service failed."""


def send_request(
    url: str, payload: dict | None = None, timeout: float = REQUEST_TIMEOUT_SECONDS
) -> tuple[int, object]:
    """Inputs: url, optional JSON payload (sent as POST), timeout in seconds.
    Outputs: HTTP status and parsed JSON or text; status 0 when the service is unreachable.
    Why: HTTP and connection errors become values that the checks can report."""
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as error:
        with error:
            status, raw = error.code, error.read()
    except (OSError, http.client.HTTPException) as error:
        return 0, str(error)
    text = raw.decode("utf-8", errors="replace")
    try:
        return status, json.loads(text)
    except json.JSONDecodeError:
        return status, text


def release_mismatch(
    body: dict, expect_commit: str, expect_model_version: str
) -> str | None:
    """Describe the first requested release field that is missing or different."""
    for field, expected in (
        ("git_commit", expect_commit),
        ("model_version", expect_model_version),
    ):
        actual = body.get(field)
        if expected and actual != expected:
            return f"{field} expected {expected!r}, got {actual!r}"
    return None


def wait_until_healthy(
    base_url: str,
    expect_commit: str,
    expect_model_version: str,
    timeout: float,
    interval: float,
) -> dict:
    """Inputs: base_url, optional expected values, timeout and interval in seconds.
    Outputs: the /health body once it is 200 with the expected values, or SmokeTestError.
    Why: a sleeping service needs time to wake up and an old release may still answer.
    """
    deadline = time.monotonic() + timeout
    while True:
        remaining = max(1.0, deadline - time.monotonic())
        status, body = send_request(
            f"{base_url}/health", timeout=min(REQUEST_TIMEOUT_SECONDS, remaining)
        )
        logger.info("/health returned %d: %s", status, body)
        if status == 200 and isinstance(body, dict):
            if release_mismatch(body, expect_commit, expect_model_version) is None:
                return body
        if time.monotonic() + interval > deadline:
            raise SmokeTestError(
                f"/health was not ready with the expected values after {timeout:g}s. "
                f"Last answer: {status} {body}"
            )
        time.sleep(interval)


def check_prediction(
    base_url: str, expect_commit: str = "", expect_model_version: str = ""
) -> float:
    """Inputs: base URL and optional release identity.
    Outputs: the risk score for the sample request, or SmokeTestError.
    Why: a real payload must be scored by the expected release and return a score between 0 and 1.
    """
    payload = json.loads(SAMPLE_REQUEST.read_text(encoding="utf-8"))
    status, body = send_request(f"{base_url}/predict", payload)
    if status != 200 or not isinstance(body, dict):
        raise SmokeTestError(f"/predict returned {status}: {body}")
    mismatch = release_mismatch(body, expect_commit, expect_model_version)
    if mismatch:
        raise SmokeTestError(f"/predict release mismatch: {mismatch}")
    score = body.get("risk_score")
    if (
        isinstance(score, bool)
        or not isinstance(score, (int, float))
        or not 0 <= score <= 1
    ):
        raise SmokeTestError(f"risk_score must be a number from 0 to 1, got {score!r}")
    logger.info("/predict returned 200: %s", body)
    return float(score)


def parse_arguments(arguments: list[str] | None = None) -> argparse.Namespace:
    """Inputs: optional argument list (default: the command line).
    Outputs: parsed arguments.
    Why: keep the command line contract in one place."""
    parser = argparse.ArgumentParser(description="Smoke test the Crypto Volatility API")
    parser.add_argument(
        "--url", required=True, help="Base URL, e.g. http://127.0.0.1:8000"
    )
    parser.add_argument(
        "--expect-commit",
        default="",
        help="git_commit that /health and /predict must report",
    )
    parser.add_argument(
        "--expect-model-version",
        default="",
        help="model_version that /health and /predict must report, e.g. crypto-volatility-model:v3",
    )
    parser.add_argument(
        "--timeout", type=float, default=120, help="Seconds to wait for /health"
    )
    parser.add_argument(
        "--interval", type=float, default=5, help="Seconds between /health checks"
    )
    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    """Inputs: optional argument list (default: the command line).
    Outputs: exit code, 0 for success and 1 for a failed check.
    Why: CI/CD and the grader read the exit code."""
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    args = parse_arguments(arguments)
    base_url = args.url.rstrip("/")
    try:
        wait_until_healthy(
            base_url,
            args.expect_commit,
            args.expect_model_version,
            args.timeout,
            args.interval,
        )
        check_prediction(base_url, args.expect_commit, args.expect_model_version)
    except (SmokeTestError, OSError, ValueError) as error:
        logger.error("SMOKE TEST FAILED: %s", error)
        return 1
    logger.info("SMOKE TEST PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
