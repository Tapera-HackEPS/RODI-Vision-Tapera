# Rodi Vision

HackEPS 2026, Rodi Motor Services challenge.

A phone web app for the receptionist (4 sidewalls, 4 treads with the RODI card, damages on a car diagram, customer report) and a dashboard for the workshop manager on a PC. The same URL picks the view: phones get `/m`, PCs get `/d` (`?view=mobile|dashboard` or the header button to switch).

## Setup

```sh
uv sync
(cd frontend && npm ci)
git config core.hooksPath .githooks   # enables the media guard
uv run pytest -m "not slow"           # core, scoring CLI and API
(cd frontend && npm test)             # frontend
```

The pre-commit hook rejects staged images, videos, PDFs or archives (`jpg jpeg png heic webp gif bmp tif tiff mp4 mov avi mkv m4v 3gp zip pdf`, any case) outside `assets/` and `frontend/public/`, so RODI data never reaches git.

## Run it

**Develop** (two terminals, hot reload):

```sh
uv run uvicorn app.main:create_app --factory --reload --app-dir api   # API on :8000
cd frontend && npm run dev                                             # app on :5173, proxies /api
```

**Run the full stack locally** (Docker), exactly as on the VPS:

```sh
cp infra/.env.example infra/.env
infra/make-password.sh 'una-clave' >> infra/.env    # then delete the empty AUTH_HASH= line
docker compose -f infra/docker-compose.yml up -d --build
curl -u rodi:una-clave http://localhost/api/health
infra/tunnel.sh                                      # HTTPS URL for the phone camera
```

**Deploy to the VPS**: same compose file. On the VPS create `infra/.env` with `SITE_ADDRESS=your.domain` (DNS pointing at it, ports 80/443 open) and its own password, then from the laptop run `infra/deploy.sh user@vps`. Caddy gets the Let's Encrypt certificate itself.

**Data**: SQLite and photos live in the Docker volumes `rodi_db` and `rodi_media` (dev: `data/` and `media/`, git-ignored). Delete everything with `docker compose -f infra/docker-compose.yml down -v`.

**Tread photos** need the printed card `assets/aruco_card/card_a4.pdf` (print at 100 %); the capture protocol is in [scoring/README.md](scoring/README.md).

## Scoring CLI

The auto-graded levels 1–3 run through `rodi-score` (`uv run rodi-score l1|l2|l3 --in DIR --out DIR`). Inputs, outputs, Docker use and the L3 capture protocol are in [scoring/README.md](scoring/README.md).

## Services and data flow

Everything runs locally by default. These are the external services the project can touch:

- **Gemini API** (Google, free tier). **Off by default** (`ALLOW_EXTERNAL_AI=false`; the CLI enables it only with `--allow-external-ai`) and called only from the backend. The free tier may let Google use the data for training, so RODI data is never sent to it unless that is explicitly allowed.
- **PaddleOCR model host** `paddleocr.bj.bcebos.com`. Only with `--ocr-engine paddle`, on first use, to download the models. It needs network access and a writable `HOME`.
- **RapidOCR models**. Bundled inside the wheel, so the default OCR engine works offline.
- **Let's Encrypt** (via Caddy). Only on the VPS when `SITE_ADDRESS` is a domain, to issue the HTTPS certificate.
- **Cloudflare quick tunnel** (`cloudflared`, `*.trycloudflare.com`). Only when you run `infra/tunnel.sh` to reach the laptop from a phone over HTTPS; traffic passes through Cloudflare.
- **Build-time registries**: PyPI (Python packages), npm (frontend packages), `ghcr.io/astral-sh/uv` and Docker Hub `python`, `node` and `caddy` (base images). Nothing is fetched at run time.

## Configuration

Copy `infra/.env.example` to `infra/.env` and edit it. `infra/.env` is git-ignored.
