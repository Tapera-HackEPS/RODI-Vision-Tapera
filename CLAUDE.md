# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status

HackEPS 2026 (Universitat de Lleida) entry for the **Rodi Motor Services "Rodi Vision"** challenge. There is no code yet. The only source of truth is `HackEPS 2026 - Repte RODI - Presentació v2.pdf` (in Catalan). No stack has been chosen and there are no build, lint or test commands. Add them here once they exist.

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
