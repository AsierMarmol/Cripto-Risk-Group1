"""Buffer successful predictions and upload them to W&B in batches.
Inputs: one record per successful /predict response, carrying that response's correlation ID.
Outputs: one W&B run per batch (job type inference-batch) holding the inference_logs table.
Used by: src/api.py, only when WANDB_MODE is online or offline.
Why: a prediction can be traced from its response header to the model and release that made it.

A failed upload is logged as FAILED with its record count and never changes an HTTP response."""

import logging
import os
import re
import tempfile
import threading
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor

logger = logging.getLogger(__name__)

BATCH_SIZE = 20
JOB_TYPE = "inference-batch"
TABLE_NAME = "inference_logs"
COLUMNS = (
    "correlation_id",
    "logged_at",
    "decision_time",
    "symbol",
    "risk_score",
    "horizon_minutes",
    "model_version",
    "git_commit",
)
REGISTRY_VERSION = re.compile(r"[\w.-]+:v\d+")

Uploader = Callable[[list[dict]], None]


class PredictionMonitor:
    """Collect prediction records and hand each full batch to one background uploader."""

    def __init__(self, uploader: Uploader, batch_size: int = BATCH_SIZE) -> None:
        if batch_size < 1:
            raise ValueError("The monitoring batch size must be at least 1")
        self._uploader = uploader
        self._batch_size = batch_size
        self._buffer: list[dict] = []
        self._lock = threading.Lock()
        # One worker: batches upload one after another, never in parallel
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="inference-upload")
        self.uploaded = 0
        self.failed = 0

    def record(self, record: dict) -> Future | None:
        """Add one record; when the buffer is full, upload it in the background.
        Outputs: the upload's Future when this record completed a batch, otherwise None."""
        missing = set(COLUMNS) - record.keys()
        if missing:
            raise ValueError(f"Prediction record is missing {sorted(missing)}")
        with self._lock:
            self._buffer.append({column: record[column] for column in COLUMNS})
            if len(self._buffer) < self._batch_size:
                return None
            batch, self._buffer = self._buffer, []
        return self._executor.submit(self._upload, batch)

    def pending(self) -> int:
        """Records waiting for the next batch."""
        with self._lock:
            return len(self._buffer)

    def _upload(self, batch: list[dict]) -> bool:
        """Upload one batch and count the result; an error is logged, never raised."""
        try:
            self._uploader(batch)
        except Exception as error:  # any uploader error must leave the service running
            with self._lock:
                self.failed += len(batch)
            logger.error(
                "Inference upload FAILED: %d prediction records were not uploaded (%s: %s)",
                len(batch),
                type(error).__name__,
                error,
            )
            return False
        with self._lock:
            self.uploaded += len(batch)
        logger.info("Inference upload complete: %d prediction records in %s", len(batch), TABLE_NAME)
        return True

    def close(self) -> None:
        """At shutdown: upload the records still buffered, then wait for every upload."""
        with self._lock:
            batch, self._buffer = self._buffer, []
        if batch:
            self._executor.submit(self._upload, batch)
        self._executor.shutdown(wait=True)


def wandb_uploader(project: str, entity: str | None, mode: str) -> Uploader:
    """Inputs: W&B project, entity and mode.
    Outputs: a function that writes one batch as the inference_logs table of a new run."""

    def upload(batch: list[dict]) -> None:
        import wandb

        first = batch[0]
        table = wandb.Table(
            columns=list(COLUMNS), data=[[row[column] for column in COLUMNS] for row in batch]
        )
        with wandb.init(
            entity=entity,
            project=project,
            job_type=JOB_TYPE,
            mode=mode,
            dir=tempfile.gettempdir(),
            reinit="create_new",
            tags=["inference", "historical-replay"],
            config={
                "records": len(batch),
                "model_version": first["model_version"],
                "git_commit": first["git_commit"],
            },
            settings=wandb.Settings(silent=True, console="off", x_disable_stats=True),
        ) as run:
            link_model(run, entity, project, first["model_version"])
            run.log({TABLE_NAME: table})

    return upload


def link_model(run, entity: str | None, project: str, version: str) -> None:
    """Record the serving model as an input of the batch run, when it is a registry version.
    A failed link is logged; the table is still uploaded."""
    if not REGISTRY_VERSION.fullmatch(version) or run.offline:
        return
    name = f"{entity}/{project}/{version}" if entity else f"{project}/{version}"
    try:
        run.use_artifact(name)
    except Exception as error:  # the table matters more than the lineage link
        logger.warning("Could not link %s to the inference run (%s)", version, type(error).__name__)


def from_environment(project: str) -> PredictionMonitor | None:
    """Inputs: the W&B project from config.yaml.
    Outputs: a monitor when WANDB_MODE is online (with an API key) or offline, otherwise None."""
    mode = os.getenv("WANDB_MODE", "").strip().lower()
    if mode not in ("online", "offline"):
        logger.info("Inference monitoring is off (WANDB_MODE=%s)", mode or "unset")
        return None
    if mode == "online" and not os.getenv("WANDB_API_KEY"):
        logger.warning("Inference monitoring is off: WANDB_MODE=online needs WANDB_API_KEY")
        return None
    entity = os.getenv("WANDB_ENTITY") or None
    logger.info(
        "Inference monitoring is on: mode=%s entity=%s project=%s batch=%d",
        mode,
        entity or "default",
        project,
        BATCH_SIZE,
    )
    return PredictionMonitor(wandb_uploader(project, entity, mode))
