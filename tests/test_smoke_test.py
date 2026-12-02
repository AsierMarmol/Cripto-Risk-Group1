"""Verify that the deployment smoke command checks the release that served the prediction."""

import logging

import pytest

from scripts import smoke_test

RELEASE = {"git_commit": "release-commit", "model_version": "ci-build-check"}
FLAGS = [
    "--expect-commit",
    RELEASE["git_commit"],
    "--expect-model-version",
    RELEASE["model_version"],
]


def run_smoke(monkeypatch, prediction, flags):
    """Return a healthy release, then the supplied prediction from the sample POST."""

    def respond(url, payload=None, timeout=None):
        if url == "http://service/health":
            assert payload is None
            return 200, RELEASE
        assert url == "http://service/predict"
        assert payload is not None
        assert payload["symbol"] == "BTCUSDT"
        return 200, prediction

    monkeypatch.setattr(smoke_test, "send_request", respond)
    return smoke_test.main(["--url", "http://service", *flags])


@pytest.mark.parametrize(
    ("field", "reported", "flags"),
    [
        ("git_commit", "older-commit", FLAGS),
        ("model_version", "other-model:v0", FLAGS),
        ("git_commit", None, FLAGS),
        ("model_version", None, FLAGS),
        ("git_commit", "older-commit", ["--expect-commit", RELEASE["git_commit"]]),
        (
            "model_version",
            "other-model:v0",
            ["--expect-model-version", RELEASE["model_version"]],
        ),
    ],
)
def test_healthy_service_rejects_wrong_or_missing_prediction_identity(
    monkeypatch, caplog, field, reported, flags
):
    prediction = {"risk_score": 0.25, **RELEASE}
    if reported is None:
        del prediction[field]
    else:
        prediction[field] = reported
    with caplog.at_level(logging.ERROR):
        assert run_smoke(monkeypatch, prediction, flags) == 1
    assert "/predict" in caplog.text
    assert field in caplog.text
    assert RELEASE[field] in caplog.text


@pytest.mark.parametrize(
    ("flags", "identity"),
    [
        (FLAGS, RELEASE),
        (
            ["--expect-commit", RELEASE["git_commit"]],
            {"git_commit": RELEASE["git_commit"]},
        ),
        (
            ["--expect-model-version", RELEASE["model_version"]],
            {"model_version": RELEASE["model_version"]},
        ),
        ([], {}),
    ],
)
def test_smoke_accepts_requested_prediction_identity(monkeypatch, flags, identity):
    assert run_smoke(monkeypatch, {"risk_score": 0.25, **identity}, flags) == 0


def test_matching_prediction_identity_still_requires_valid_score(monkeypatch):
    assert run_smoke(monkeypatch, {"risk_score": True, **RELEASE}, FLAGS) == 1
