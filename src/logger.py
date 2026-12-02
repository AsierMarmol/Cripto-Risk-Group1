"""Configure console and optional UTF-8 file output for application loggers."""

import logging
from pathlib import Path


def configure_logging(level: str = "INFO", log_file: Path | str | None = None) -> None:
    """Inputs: log level and optional file path.
    Outputs: configured console and optional UTF-8 file handlers on the root logger.
    Why: keep host handlers and avoid duplicate messages when reconfiguring.
    """
    numeric = logging.getLevelNamesMapping().get(str(level).upper())
    if numeric is None:
        raise ValueError(f"Unknown log level: {level}")
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if log_file is not None:
        path = Path(log_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(path, encoding="utf-8"))
    root = logging.getLogger()
    for previous in list(root.handlers):
        if previous.name == "crypto-volatility-pipeline":
            root.removeHandler(previous)
            previous.close()
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    for handler in handlers:
        handler.name = "crypto-volatility-pipeline"
        handler.setFormatter(formatter)
        root.addHandler(handler)
    root.setLevel(numeric)
