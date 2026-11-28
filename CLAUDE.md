# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status

HackEPS 2026 (Universitat de Lleida) entry for the **Rodi Motor Services "Rodi Vision"** challenge. The challenge source of truth is `HackEPS 2026 - Repte RODI - Presentació v2.pdf` (in Catalan, gitignored). The design lives in `docs/superpowers/specs/2026-11-28-rodi-vision-design.md`. `propuesta_stack_tecnico.md` and `rodi_vision_gemini_agent_instructions.md` (Spanish) hold the team's original stack and Gemini notes. Commands:

- `uv run pytest -m "not slow"`: core, scoring CLI and API tests (`-m slow` runs the real OCR engine).
- `cd frontend && npm test` (Vitest), `npm run build` (typecheck + Vite build).
- Dev servers: `uv run uvicorn app.main:create_app --factory --reload --app-dir api` and `cd frontend && npm run dev` (`npm run cert` first for HTTPS on the LAN, which the phone's live camera needs).
- Full stack, local or VPS: `docker compose -f infra/docker-compose.yml up -d --build`. Only `infra/.env` changes between the two (`SITE_ADDRESS`, `AUTH_*`). Phone HTTPS from a laptop: `infra/tunnel.sh`. Deploy: `infra/deploy.sh user@host`.
- Scoring CLI: `uv run rodi-score l1|l2|l3 --in DIR --out DIR`.

## Product decisions

- **Mobile first.** The receptionist flow is built for a phone. On a PC the same app shows a **dashboard for the workshop manager**: KPIs for today, tyres to replace or plan, damage heat-map, report links. Routing is `/m/*` for mobile and `/d/*` for the dashboard, picked by `?view=`, then `localStorage`, then auto-detection, with a manual toggle in the header.
- **Stack.** React + Vite + TypeScript, FastAPI, PaddleOCR (RapidOCR as a drop-in), regex parsing, OpenCV + ArUco, Gemini via `google-genai`, SQLite (SQLModel), Jinja HTML reports, Docker Compose, Caddy (automatic Let's Encrypt, one config for localhost and the VPS). Staff login with Auth0 (Universal Login, RBAC: `read:dashboard` for the manager; the API verifies access tokens) when `AUTH0_*` is set, otherwise the Caddy site password.
- **Gemini is local-first.** It runs on the free tier, which may let Google reuse data, so RODI data goes through PaddleOCR and OpenCV. Gemini sits behind `ALLOW_EXTERNAL_AI=false` (off by default), is called only from the backend, has a `mock` provider, and is disclosed in the README. The model name comes from `GEMINI_MODEL`.
- **Deterministic rules decide.** Traffic light, recommendations, measurements and DOT come from code. AI output is always validated by the same parser, and AI may only rewrite friendly report prose.
- **L3 protocol: side profile + ArUco card.** A printed card is held in the tyre's cross-section plane and the photo is taken along the tread from about 35–40 cm on 2× zoom. Grooves appear as notches against the white card. Depth is measured in the straightened (metric) card plane, then a linear calibration fitted against gauge readings is applied. Low-quality shots return `retake` with a reason.
- **Camera capture** uses `<input type="file" accept="image/*" capture="environment">` for full-resolution photos. HTTPS (VPS or a cloudflared tunnel) is needed from day one.

## Repo layout

```
core/rodi_core/     shared Python package: contract/, tyre/ (L1), ocr/ (L2), tread/ (L3), rules/ (L4), damage/ (L5), ai/, report/
api/app/            FastAPI app using rodi_core
scoring/rodi_score/ graded CLI `rodi-score l1|l2|l3 --in DIR --out DIR` + eval_l3.py
frontend/           React app (DeviceRouter, mobile routes, dashboard routes)
infra/              docker-compose, Caddyfile, tunnel and deploy scripts
assets/aruco_card/  printable card
```

The API and the scoring CLI must both go through `rodi_core` so their outputs never drift apart. The scoring JSON contract (`core/rodi_core/contract/v1.py`) is frozen. A format RODI imposes goes only through `contract/adapters.py`. The CLI writes `status: failed` for a bad input and still exits 0.

## The challenge

A workshop receptionist with no training uses a phone camera to check a car at intake in **under 3 minutes**. They photograph the 4 tyres, then walk a 360° loop around the car. The app reads the tyres, measures them and detects damage. It produces a report for the customer and an intake sheet for the workshop.

The challenge has five levels worth 1,200 points in total:

| Lvl | Pts | Task | Input |
|---|---|---|---|
| 1 | 100 | Decode the sidewall code | Transcribed text, e.g. `205/55 R16 91V DOT … 3423` |
| 2 | 200 | Read the sidewall | A real sidewall photo (OCR) |
| 3 | 300 | Tread depth in 3 zones: inner, centre, outer | 1–3 tread photos, captured with a protocol we define |
| 4 | 200 | Customer report | Per-tyre depth, traffic light and recommendation (e.g. "replace rear axle") |
| 5 | 400 | 360° walkaround | Video. Localise damage on a top-down car diagram (scratch on front bumper, dent on rear-right door, scraped rim). Extra credit: compare check-in vs check-out |

### Domain rules

- **Size code** `205/55 R16 91V`: width 205 mm, aspect ratio 55% (sidewall height as a % of width), R means radial, 16-inch rim, load index 91 (615 kg per tyre), speed rating V (240 km/h). The load index and speed rating tables are needed to turn these codes into values.
- **DOT date**: the last 4 digits are WWYY, so `3423` means week 34 of 2023. Report tyre age as well.
- **Tread traffic light** (mm): below 1.6 is **Illegal**, 1.6 to under 3 is **Replace**, 3 to under 4 is **Plan**, 4 and above is **OK**. A new tyre is about 8 mm deep. Wear indicators sit at 1.6 mm.
- **Measurement aids the organisers suggest**: wear indicators (1.6 mm), the gold rim of a €1 coin (about 3.5 mm), raking light, the phone's LiDAR. A reference object in the photo is allowed (coin, ruler, template) as long as a receptionist could place it.

## Grading constraints that drive the design

- Levels 1–3 are **auto-graded by a script that we deliver**. It takes images and returns **one JSON per element**. The output format of this scoring script is the main interface contract, so keep it stable and separate from the UI.
- Level 3 scoring compares our result with a depth gauge. A mean error of 0.5 mm or less gets full marks. Up to 1 mm gets partial marks. **Ties are broken by the lowest Level 3 error**, so Level 3 accuracy matters most.
- The overall mark is 60% levels passed (private test set and demo), 20% real usefulness (fast for the receptionist, clear for the customer), 10% technical quality (robust to bad photos, clean code) and 10% presentation.
- If a level fails, the app must let the user **enter that data by hand** so later levels still work.
- Processing time does not count. CPU-only models and free-tier or generative AI APIs are allowed, but every external service must be listed in the README.
- A mobile web app is acceptable instead of a native one. The phone can act only as the camera while the computation runs on a laptop or in the cloud.

## Deliverables

- A repository with a README that says how to run it and which services it uses.
- The scoring script (images in, JSON per element out).
- A working prototype on a phone.
- A live demo of 5–10 minutes plus 3 minutes of questions, with a backup video or screenshots.

RODI's data (tyres, 360° videos with annotated damage) must not be published or reused outside HackEPS. Keep it out of any public commits.
