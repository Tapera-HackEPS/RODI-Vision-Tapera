# Graded CLI image: docker build -f scoring/Dockerfile -t rodi-score .   (from the repo root)
# Offline by design: RapidOCR models ship inside the wheel; Paddle is not installed.

FROM ghcr.io/astral-sh/uv:python3.11-bookworm-slim AS builder
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0 \
    UV_PYTHON_PREFERENCE=only-system \
    UV_CACHE_DIR=/tmp/uv-cache
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY core/ core/
COPY scoring/ scoring/
# Locked, non-editable, no dev group, no paddle extra: only rodi-score and its deps.
RUN uv sync --frozen --no-dev --no-editable --package rodi-score

FROM python:3.11-slim-bookworm AS runtime
RUN apt-get update \
    && apt-get install -y --no-install-recommends libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 app \
    && mkdir /in /out \
    && chown app /in /out
COPY --from=builder --chown=app:app /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    ALLOW_EXTERNAL_AI=false
USER app
WORKDIR /home/app
# Pre-warm RapidOCR once so any lazily created artefacts are baked into the image.
RUN python -c "from rodi_core.ocr.base import get_ocr_engine; get_ocr_engine('rapid')"
ENTRYPOINT ["rodi-score"]
