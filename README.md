# Rodi Vision

HackEPS 2026, Rodi Motor Services challenge.

## Setup

```sh
uv sync
git config core.hooksPath .githooks   # enables the media guard
uv run pytest core/tests
```

The pre-commit hook rejects staged images or videos (`jpg jpeg png heic mp4 mov`) outside `assets/` and `frontend/public/`, so RODI data never reaches git.

## Configuration

Copy `infra/.env.example` to `infra/.env` and edit it. `infra/.env` is git-ignored.
