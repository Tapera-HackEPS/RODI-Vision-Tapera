# Rodi Vision

HackEPS 2026, Rodi Motor Services challenge.

A phone web app for the receptionist (4 sidewalls, 4 treads with the RODI card, damages on a car diagram, customer report) and a dashboard for the workshop manager on a PC. The same URL picks the view: phones get `/m`, PCs get `/d` (`?view=mobile|dashboard` or the header button to switch).

## How to use it

Open the app on a phone (same Wi-Fi as the laptop running it, or the `infra/tunnel.sh` HTTPS link) and on a PC. The phone opens the **receptionist flow**, the PC opens the **manager dashboard**; the header button switches, and `?view=mobile|dashboard` forces one. The full receptionist guide, in Spanish, is inside the app (the **?** button, `/m/guia`).

1. **Start**: type the plate, tap *Empezar recepción*. Everything is saved on the server, so a closed page resumes from *Seguir con una recepción abierta*.
2. **Tyres** (tap each of the 4 tyres on the car):
   - *Flanco*: photo of the size and DOT. If it can't be read, type them in the form.
   - *Dibujo*, two ways (switch at the top, remembered):
     - *Moneda 1 €* (default, no printing): a €1 coin pushed upright into the groove, one face-on photo per zone (interior, centro, exterior).
     - *Tarjeta*: 1–3 photos of the printed RODI card held edge-on against the tread (≈40 cm, 2× zoom, the 4 black squares visible).
     A bad photo shows the reason and *Repetir foto*; *Introducir a mano* takes gauge readings.
   - Result: depth in 3 zones and the traffic light (Ilegal < 1.6 mm, Sustituir < 3, Planificar < 4 or a zone not measured, Correcto ≥ 4).
3. **Damages** (level 5):
   - *Grabar vuelta 360°* (or *Subir vídeo*): one slow walk around the car. The server keeps the sharpest frame of each half second, up to 90 (OpenCV, local) and shows them as a strip.
   - Tap a frame, tap the damage on it, pick the zone: the damage is saved with that frame, a zoom crop and the video time ("Dónde se ve" on the workshop sheet).
   - With an AI provider allowed (`PROVIDER=gemini` + `ALLOW_EXTERNAL_AI=true`), the frames are also sent to it and its findings arrive as *pendiente de verificar* with photo and time: *Confirmar* or *Borrar*. Off by default, so without it the video still gives frames for manual tagging.
   - Without a video: tap the zone on the car diagram (front at the top) or pick it from the list; choose type and severity; optional note and photo.
4. **Report**: preview, *Compartir* (the customer opens the link without a password), *Hoja de taller* for the mechanic, then *Terminar recepción*.
5. **Dashboard** (PC): today's intakes, tyres to replace or plan, where damages appear on the car, links to every report. Refreshes every 10 s.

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

The phone's live camera (coin guide) needs HTTPS. On the same Wi-Fi, run `cd frontend && npm run cert` once (a self-signed cert for the laptop's LAN IP, kept in `frontend/.cert/`, gitignored), then restart `npm run dev` and open `https://<laptop-ip>:5173` on the phone, accepting the warning once. "Subir foto" works without HTTPS.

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

**Tread photos** need a €1 coin, or the printed card `assets/aruco_card/card_a4.pdf` (print at 100 %); both capture protocols are in [scoring/README.md](scoring/README.md).

## Scoring CLI

The auto-graded levels 1–3 run through `rodi-score` (`uv run rodi-score l1|l2|l3 --in DIR --out DIR`). Inputs, outputs, Docker use and the L3 capture protocol are in [scoring/README.md](scoring/README.md).

## Services and data flow

Everything runs locally by default. These are the external services the project can touch:

- **Gemini API** (Google, free tier). Reads sidewalls as a fallback and proposes damages from the 360° video frames. **Off by default** (`ALLOW_EXTERNAL_AI=false`; the CLI enables it only with `--allow-external-ai`) and called only from the backend. The free tier may let Google use the data for training, so RODI data is never sent to it unless that is explicitly allowed.
- **PaddleOCR model host** `paddleocr.bj.bcebos.com`. Only with `--ocr-engine paddle`, on first use, to download the models. It needs network access and a writable `HOME`.
- **RapidOCR models**. Bundled inside the wheel, so the default OCR engine works offline.
- **Let's Encrypt** (via Caddy). Only on the VPS when `SITE_ADDRESS` is a domain, to issue the HTTPS certificate.
- **Cloudflare quick tunnel** (`cloudflared`, `*.trycloudflare.com`). Only when you run `infra/tunnel.sh` to reach the laptop from a phone over HTTPS; traffic passes through Cloudflare.
- **Auth0** (Okta, free plan). Staff login when the `AUTH0_*` / `VITE_AUTH0_*` settings are set (see below); off otherwise. Auth0 holds the staff accounts (name, email, Google sign-in, MFA). The browser talks to Auth0 for the login and the API downloads Auth0's public signing keys (JWKS). No RODI data, photos or videos go to Auth0.
- **Build-time registries**: PyPI (Python packages), npm (frontend packages), `ghcr.io/astral-sh/uv` and Docker Hub `python`, `node` and `caddy` (base images). Nothing is fetched at run time.

## Configuration

Copy `infra/.env.example` to `infra/.env` and edit it. `infra/.env` is git-ignored.

### Staff login with Auth0 (optional)

Without these settings there is no login (dev, tests), and the deployed stack keeps the Caddy site password. With them, every receptionist signs in with their own account. The API checks each request's Auth0 access token (RS256, `api/app/auth.py`), the dashboard needs the `read:dashboard` permission (Auth0 RBAC), and each intake records who did it ("Recepción: …" on the workshop sheet and the dashboard). The customer's report link and its photos stay public by unguessable id.

One-time setup in the Auth0 dashboard (free plan):
1. **Applications → Create → Single Page Application.** Allowed Callback URLs, Logout URLs and Web Origins: `http://localhost:5173, https://<laptop-ip>:5173, https://<vps-domain>`. Note the Domain and Client ID.
2. **APIs → Create**, identifier e.g. `https://api.rodi.vision` (the audience). In its settings, turn on *Enable RBAC* and *Add Permissions in the Access Token*. Add the permission `read:dashboard`.
3. **User Management → Roles:** create *Jefe de taller* with `read:dashboard` and *Recepción* with none, then assign them to people.
4. **Login methods (all optional; no code changes):** email + password is on by default (create staff in *User Management → Users*). You can add **Authentication → Passwordless** (email code), **Authentication → Social** (Google, Microsoft…; Auth0's dev keys work for testing, production needs your own OAuth client) and **Security → Multi-factor Auth** (one toggle).
5. **Actions → Triggers → post-login:** add an Action so the API knows the person's name:
   ```js
   exports.onExecutePostLogin = async (event, api) => {
     api.accessToken.setCustomClaim("https://rodi.vision/name", event.user.name || event.user.email);
   };
   ```
6. Settings: `AUTH0_DOMAIN=<tenant>.eu.auth0.com`, `AUTH0_AUDIENCE=https://api.rodi.vision`, `EDGE_AUTH=none` (drops the Caddy password, since the API now checks identity) and `VITE_AUTH0_DOMAIN`, `VITE_AUTH0_CLIENT_ID`, `VITE_AUTH0_AUDIENCE` with the same values. Docker reads them all from `infra/.env`. In dev, the `AUTH0_*` values go in `infra/.env` and the `VITE_AUTH0_*` values in `frontend/.env.local`, both git-ignored. None of them is a secret: SPA logins use PKCE, without a client secret.
