# Rodi Vision

HackEPS 2026, Rodi Motor Services challenge.

## Setup

```sh
uv sync
git config core.hooksPath .githooks   # enables the media guard
uv run pytest core/tests
```

The pre-commit hook rejects staged images, videos or archives (`jpg jpeg png heic webp gif bmp tif tiff mp4 mov avi mkv m4v 3gp zip`, any case) outside `assets/` and `frontend/public/`, so RODI data never reaches git.

## Scoring CLI

The auto-graded levels 1–3 run through `rodi-score` (`uv run rodi-score l1|l2|l3 --in DIR --out DIR`). Inputs, outputs, Docker use and the L3 capture protocol are in [scoring/README.md](scoring/README.md).

## Services and data flow

Everything runs locally by default. These are the external services the project can touch:

- **Gemini API** (Google, free tier). **Off by default** (`ALLOW_EXTERNAL_AI=false`; the CLI enables it only with `--allow-external-ai`) and called only from the backend. The free tier may let Google use the data for training, so RODI data is never sent to it unless that is explicitly allowed.
- **PaddleOCR model host** `paddleocr.bj.bcebos.com`. Only with `--ocr-engine paddle`, on first use, to download the models. It needs network access and a writable `HOME`.
- **RapidOCR models**. Bundled inside the wheel, so the default OCR engine works offline.
- **Build-time registries**: PyPI (Python packages), `ghcr.io/astral-sh/uv` and Docker Hub `python` (base images for `scoring/Dockerfile`). Nothing is fetched at run time.

## Configuration

Copy `infra/.env.example` to `infra/.env` and edit it. `infra/.env` is git-ignored.
