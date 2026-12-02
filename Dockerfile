# Serving image: the API, config.yaml and ONE saved model. No pipeline code, data or tools.
#
#   docker build --platform linux/amd64 --build-arg MODEL_VERSION=local-test \
#                --build-arg GIT_COMMIT=$(git rev-parse HEAD) -t crypto-api:local .
#   docker run --platform linux/amd64 -p 8000:8000 crypto-api:local
#
# models/model.joblib must exist first: python -m src.main (locally and in CI), or the model
# that a person promoted (release workflow). Rollback = redeploy an older image tag.

# ===== Stage 1: install the exact environment, then keep only what the API needs =====
FROM condaforge/miniforge3:25.9.1-0 AS builder

# The lockfile alone, so this slow layer is reused until conda-lock.yml changes
COPY conda-lock.yml /tmp/conda-lock.yml
RUN conda create -p /opt/lock-tool -c conda-forge --override-channels -y conda-lock=4.1.0 && \
    /opt/lock-tool/bin/conda-lock install -p /opt/conda/envs/crypto /tmp/conda-lock.yml

# Keep these packages and everything they depend on, at the locked versions.
# wandb uploads inference batches when monitoring is switched on (src/monitoring.py).
# Notebook, test and DVC tools stay out of the serving image.
ARG RUNTIME_ROOTS="python pandas numpy scikit-learn joblib pyyaml fastapi uvicorn pydantic wandb"
RUN /opt/conda/envs/crypto/bin/python - <<'EOF' > /tmp/unneeded.txt
import glob
import json
import os

depends = {}
for path in glob.glob("/opt/conda/envs/crypto/conda-meta/*.json"):
    with open(path, encoding="utf-8") as handle:
        record = json.load(handle)
    depends[record["name"]] = [item.split()[0] for item in record.get("depends", [])]
keep, todo = set(), os.environ["RUNTIME_ROOTS"].split()
missing = sorted(set(todo) - set(depends))
if missing:
    raise SystemExit(f"Not in conda-lock.yml: {missing}")
while todo:
    name = todo.pop()
    if name in depends and name not in keep:
        keep.add(name)
        todo.extend(depends[name])
print("\n".join(sorted(set(depends) - keep)))
EOF
RUN conda remove -p /opt/conda/envs/crypto --force -y $(cat /tmp/unneeded.txt) && \
    cd /opt/conda/envs/crypto && \
    find . -name "__pycache__" -type d -prune -exec rm -rf {} + && \
    find . -name "*.a" -type f -delete && \
    find lib/python3.12/site-packages -type d \( -name tests -o -name test \) -prune -exec rm -rf {} + && \
    rm -rf include share/doc share/man

# ===== Stage 2: slim runtime =====
FROM debian:12.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app \
    PATH=/opt/conda/envs/crypto/bin:$PATH

# Conda environments store their own path, so both stages use the same one
COPY --from=builder /opt/conda/envs/crypto /opt/conda/envs/crypto

# .dockerignore lets only the serving modules of src/ into the build
COPY config.yaml ./
COPY src/ ./src/
COPY models/model.joblib ./models/

RUN useradd --create-home --uid 1000 app

# /health reports both values: which model answers, and which code serves it
ARG MODEL_VERSION=""
ARG GIT_COMMIT=local
ENV MODEL_VERSION=${MODEL_VERSION} \
    GIT_COMMIT=${GIT_COMMIT}
LABEL org.opencontainers.image.title="crypto-volatility-api" \
      org.opencontainers.image.source="https://github.com/AsierMarmol/Cripto-Risk-Group1" \
      org.opencontainers.image.revision=${GIT_COMMIT} \
      io.github.asiermarmol.model-version=${MODEL_VERSION}

USER app

# Fail the build, not the deployment, if the trimmed environment cannot serve this model
# or cannot load the W&B client that inference monitoring uses
RUN python -c "import wandb, src.api as api; api.load_bundle(api.load_config(api.CONFIG_PATH)['paths']['model'])"

EXPOSE 8000

# /health answers 200 only when the model is loaded
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8000') + '/health', timeout=5)"

# sh -c expands $PORT, which Render sets; exec lets uvicorn receive the stop signal
CMD ["sh", "-c", "exec uvicorn src.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
