# rodi-score

Graded CLI for Rodi Vision levels 1–3. Inputs go in, and one JSON envelope per element comes out as `<element_id>.json`.

## Install

From the repo root (Python 3.11, [uv](https://docs.astral.sh/uv/)):

```
uv sync
```

## Run

```
uv run rodi-score l1 --in DIR --out DIR [--today YYYY-MM-DD]
uv run rodi-score l2 --in DIR --out DIR [--ocr-engine rapid|paddle] [--today YYYY-MM-DD] [--allow-external-ai]
uv run rodi-score l3 --in DIR --out DIR [--orientation inner_left|inner_right|unknown] [--calib calibration.json]
```

- A bad input never crashes the CLI. That element gets `"status": "failed"` (failed fields are `null`, never omitted) and the exit code stays 0.
- Exit code 1 means the environment is broken: a missing input directory, an unwritable output directory, no OCR engine for `l2`, or a missing or invalid `--calib` file for `l3`.
- stderr gets a one-line summary: `N elements: ok=…, partial=…, failed=…`.
- Ids that are unsafe as filenames are sanitised for the filename only. For example, folder `front left #1` is written to `front_left__1.json`. The JSON still has `"element_id": "front left #1"` and adds the warning `element_id sanitised for filename: …`. This works the same for l1, l2 and l3.
- Every envelope has the same shape: `{schema_version: "1.0", level, element_id, status: ok|partial|failed, result, confidence, warnings, engine, processing_ms}`.

## Docker

Build from the repo root. The image runs as a non-root user, needs no network (RapidOCR models are baked in, Paddle is not installed) and has `rodi-score` as its entrypoint.

```
docker build -f scoring/Dockerfile -t rodi-score .
mkdir -p in out
docker run --rm --network none --user "$(id -u):$(id -g)" \
  -v $PWD/in:/in:ro -v $PWD/out:/out rodi-score l3 --in /in --out /out
```

`--user "$(id -u):$(id -g)"` (preferred) runs the container as you, so the mounted `out` stays writable and the JSON files are owned by you. The alternative is to keep the image's default user and open the directory with `chmod 777 out`. An unwritable `--out` is a broken environment: the CLI checks it before reading any input and exits 1 with `error: output directory not writable: …`.

`scoring/docker-smoke.sh` builds the image and runs `l1` on `scoring/tests/fixtures/cli/` with `--network none`. The image has not been built on the dev Mac (no Docker there), so run the script on the VPS or Docker Desktop first. `ALLOW_EXTERNAL_AI` stays `false`; pass `-e GEMINI_API_KEY=...` and `--allow-external-ai` to `l2` only if you accept that.

## Level 1: sidewall text

Input: each `*.txt` is one element (the file stem is the id), each `*.csv` has columns `id,text`, and each `*.jsonl` has one `{"id": …, "text": …}` per line. `--today` fixes the date that tyre age is computed from.

```
uv run rodi-score l1 --in samples/l1 --out out/l1 --today 2026-11-28
```

`out/l1/t1.json` for `205/55 R16 91V DOT XXXX 3423`:

```json
{
  "schema_version": "1.0", "level": 1, "element_id": "t1", "status": "ok",
  "result": {
    "raw_input": "205/55 R16 91V DOT XXXX 3423",
    "size": {"width_mm": 205, "aspect_ratio_pct": 55, "construction": "R", "rim_diameter_in": 16,
             "load_index": 91, "load_kg": 615, "speed_rating": "V", "speed_kmh": 240,
             "normalized": "205/55 R16 91V"},
    "dot": {"raw": "205/55 R16 91V DOT XXXX 3423", "plant_code": "XX", "date_code": "3423",
            "week": 34, "year": 2023, "manufactured_on": "2023-08-21", "age_years": 3.3},
    "flags": {"xl": false, "run_flat": false, "m_s": false, "3pmsf": false}
  },
  "confidence": 1.0, "warnings": [], "engine": "regex", "processing_ms": 0
}
```

## Level 2: sidewall photo (OCR)

Input: each top-level image (`.jpg .jpeg .png .webp .heic`) is one element, and each subfolder is one element made of all the images inside it (for example a size close-up plus a DOT close-up). OCR runs locally with RapidOCR (the default) or PaddleOCR (`--ocr-engine paddle`). A corrupt image gives `failed`.

```
uv run rodi-score l2 --in samples/l2 --out out/l2
```

The result has the Level 1 fields plus `brand`, `model`, `ocr` and `field_confidence`. This example is illustrative and shortened: the real `raw_text` repeats the text once per image variant read.

```json
{
  "schema_version": "1.0", "level": 2, "element_id": "tyre2", "status": "ok",
  "result": {
    "raw_input": "205/55 R16 91V DOT 3423",
    "size": {"width_mm": 205, "aspect_ratio_pct": 55, "construction": "R", "rim_diameter_in": 16,
             "load_index": 91, "load_kg": 615, "speed_rating": "V", "speed_kmh": 240,
             "normalized": "205/55 R16 91V"},
    "dot": {"raw": "205/55 R16 91V DOT 3423", "plant_code": null, "date_code": "3423", "week": 34, "year": 2023,
            "manufactured_on": "2023-08-21", "age_years": 3.3},
    "flags": {"xl": false, "run_flat": false, "m_s": false, "3pmsf": false},
    "brand": null, "model": null,
    "ocr": {"raw_text": "205/55 R16 91V DOT 3423",
            "tokens": [{"text": "205/55 R16 91V", "conf": 0.9}, {"text": "DOT 3423", "conf": 0.9}]},
    "field_confidence": {"size": 0.9, "dot": 0.9}
  },
  "confidence": 0.9, "warnings": [], "engine": "rapidocr", "processing_ms": 850
}
```

### `--allow-external-ai`

External AI is **off by default**, so no data leaves the machine. Passing `--allow-external-ai` lets `l2` fall back to Google Gemini (free tier, which Google may reuse data from) **only** when local OCR finds no plausible size or DOT. It needs `GEMINI_API_KEY` in the environment, and `GEMINI_MODEL` is optional. The key is never logged. Gemini's text then goes through the same regex parser, so `engine` becomes `"gemini"`. Levels 1 and 3 never call an external service.

## Level 3: tread depth (side profile + ArUco card)

Capture protocol: hold the printed card (`assets/aruco_card/`) in the tyre's cross-section plane and photograph along the tread from about 35–40 cm on 2× zoom. **Take 3 shots per tyre.** 1 or 2 shots work, but 2-shot fusion cannot reject an outlier: with two readings the median is their mean, so a bad reading is never dropped and pulls the result halfway. With 3 shots, a reading more than 0.5 mm from the median is dropped.

Input layout. Each layout below is one element, which is one tyre. **Prefer folders.**

- `<id>/` (recommended): a subfolder whose images are all shots of tyre `<id>`, for example `front_left/a.jpg` and `front_left/b.jpg`.
- `<prefix>_<N>.<ext>` at the top level, with N a single digit from 1 to 9, is grouped under `<prefix>` **only when at least 2 files share that prefix**. So `t1_1.jpg`, `t1_2.jpg` and `t1_3.jpg` become element `t1`, ordered by N.
- Any other top-level image is its own single-shot element, and its id is the full file stem. So `IMG_1234.jpg` and `IMG_1235.jpg` are two elements, `tyre_01.jpg` is `tyre_01`, and a lone `t2_1.jpg` is `t2_1`.

```
uv run rodi-score l3 --in samples/l3 --out out/l3 --orientation inner_left
```

- `--orientation`: `inner_left` means the left third of the card (the "VEHICLE SIDE ←" end) is the inner zone, and `inner_right` means the opposite. The default is `unknown`, which reports the left third as inner and adds the warning `orientation unknown: inner/outer may be swapped`.
- Each shot is checked on its own. A shot that fails gets `used: false` and a `reject_reason`, and the other shots still count. The reasons are:
  - `unreadable`
  - `card_not_found`, `markers_too_small`, `card_tilted`, `reprojection_error`, `blurry` (several are joined with `,`)
  - `tread_clipped` (the tread runs past the card's edge)
  - `no_grooves_found` (no notch of 0.8 mm or more, so the tyre is worn out or there is no tread in view: never reported as OK)
  - `implausible_profile` (not 2–6 grooves)
- Across shots: the per-zone median, ignoring readings more than 0.5 mm from it. Depths are calibrated and then rounded to 0.1 mm for `depth_mm` and `min_mm`. The `traffic_light` comes from the **unrounded** calibrated minimum (so 2.96 mm is REPLACE even though it shows as 3.0): below 1.6 ILLEGAL, below 3 REPLACE, below 4 PLAN, otherwise OK.
- `borrowed_zones`: a third of the tread with no detected groove takes the depth of the nearest groove, with the warning `no groove in the <zone> third; nearest groove used`. Grooves shallower than 0.8 mm are not detected, so an empty third may be worn out. If a zone is borrowed in every kept shot it is listed in `borrowed_zones`; its value stays in `depth_mm` (it is still graded) but it is left out of `min_mm` and the light, its confidence is halved, the light is **capped at PLAN** (never OK), and the warning `<zone> third: no groove detected — check by hand, possible wear below 0.8 mm` is added.
- Status is `ok` when all 3 zones are measured and `partial` when 1–2 are. It is `failed` when none are, and then all depths are `null` and `engine` is `"fallback"`, meaning retake or enter by hand. This includes a tyre where no shot shows the card (`card_not_found`): it is `failed`, never `partial`. An internal error while measuring gives the same `failed` fallback with the warning `internal_error: <ErrorClass>`.
- `raw_depth_mm` holds the fused depths before calibration (2 decimals) and is what `eval_l3 --fit` fits on.

```json
{
  "schema_version": "1.0", "level": 3, "element_id": "tyreB", "status": "ok",
  "result": {
    "depth_mm": {"inner": 2.4, "centre": 4.6, "outer": 7.1},
    "min_mm": 2.4, "traffic_light": "REPLACE",
    "per_zone_confidence": {"inner": 0.854, "centre": 0.854, "outer": 0.853},
    "per_zone_spread_mm": {"inner": 0.003, "centre": 0.003, "outer": 0.003},
    "images": [
      {"file": "tyreB_1.jpg", "used": true, "mm_per_px": 0.25311, "marker_reproj_px": 0.26,
       "grooves_mm": [2.4, 4.6, 7.1], "reject_reason": null},
      {"file": "tyreB_2.jpg", "used": true, "mm_per_px": 0.26607, "marker_reproj_px": 0.256,
       "grooves_mm": [2.4, 4.6, 7.1], "reject_reason": null},
      {"file": "tyreB_3.jpg", "used": false, "mm_per_px": null, "marker_reproj_px": null,
       "grooves_mm": [], "reject_reason": "unreadable"}
    ],
    "calibration": {"id": "identity", "a": 1.0, "b": 0.0},
    "orientation": "inner_left",
    "raw_depth_mm": {"inner": 2.42, "centre": 4.6, "outer": 7.12},
    "borrowed_zones": []
  },
  "confidence": 0.854, "warnings": ["tyreB_3.jpg: retake (unreadable)"],
  "engine": "aruco-profile", "processing_ms": 129
}
```

Confidence per zone is `clip(0.4·quality + 0.3·(1 − spread/0.5) + 0.3·min(n,3)/3, 0, 1)`. Here `n` is the number of shots kept, and quality comes from the marker reprojection error in mm. The envelope confidence is the mean over the 3 zones, with unmeasured zones counting as 0.

### Second method: a €1 coin (no printing needed)

Push a €1 coin upright into a groove until it touches the bottom, against the groove wall nearest the camera, and photograph its face square-on from the side of the tyre, about a hand's width away, **with the phone at tread height** (from above, the camera sees into the groove past the wall and the depth reads low). **One photo per zone**, named by zone:

```text
in/t1_inner.jpg  in/t1_centre.jpg  in/t1_outer.jpg     # or in/t1/inner.jpg …
```

Accepted zone names: `inner`/`int`/`interior`, `centre`/`center`/`centro`/`cen`, `outer`/`ext`/`exterior` (any case). `--method auto` (default) uses the coin when every photo of a tyre is named by zone, otherwise the card. `--method coin` forces it; then unnamed `_1`, `_2`, `_3` mean inner, centre, outer.

How it measures (tuned on real photos: pale ring, centre often darker than the ring, light-grey rib tops, backgrounds of the same hue):
1. The coin is found by shape (Hough circles), confirmed by colour only relatively (the ring is yellower than the centre), then its outer rim is refined sub-pixel on radial rays. The 23.25 mm diameter gives the scale.
2. The hidden part is where the coin's colour disappears just inside the rim; the tread line passes through the points where it stops, then is refined along the ring's colour edge. Depth = radius − distance from the centre to that line. Phone rotation and a tilted tyre do not matter.

Engine `coin-1eur`. Synthetic accuracy (realistic colours, blur, noise, any rotation): worst error 0.1 mm. On the first real photos the coin and the tread line are found correctly; accuracy against a gauge is not measured yet.

Reject reasons: `coin_not_found`, `coin_too_small` (radius under 100 px: get closer), `coin_tilted` (not face-on), `blurry`, `coin_not_in_groove` (no tread line across the coin), `implausible_depth` (outside 0.3–12 mm), `unreadable`.

Limits: the coin must reach the groove floor (not resting on a wear bar), and the rib in front must be the tread surface. On a mounted tyre the inner groove is seen past the other ribs, which can read deeper if the crown is curved; with a loose tyre, shoot each groove from its own side. The coin has its own calibration: `--coin-calib FILE` or `COIN_CALIB_PATH`.

### Calibration

Depths are corrected as `a·raw + b` (clamped at 0). The calibration is looked up in this order:

1. `--calib PATH`
2. the `CALIB_PATH` setting (environment or `infra/.env`)
3. the identity (`a = 1, b = 0`)

The file is `{"id": "…", "a": 1.0, "b": 0.0}`, with `a` in [0.8, 1.25] and `|b| ≤ 1.0` mm. A missing or invalid file stops the run with exit code 1. Calibration files fitted on RODI data match `calibration*.json`, which is gitignored, so keep them out of commits.

### `eval_l3`: accuracy against a depth gauge

```
uv run python -m rodi_score.eval_l3 --pred out/l3 --gauge gauge.csv
uv run python -m rodi_score.eval_l3 --pred out/l3 --gauge gauge.csv --fit --out calibration.json
```

`gauge.csv` has the columns `element_id,zone,gauge_mm`, where zone is `inner`, `centre` or `outer`. The tool prints MAE, bias (mean of pred − gauge), max |error|, % within 0.5 mm, % within 1.0 mm and n, overall and per zone. A gauge row whose prediction is `null` or absent counts under `missing` (coverage) and is left out of the MAE. Zones in `borrowed_zones` count in the MAE (that is what gets graded) but are left out of `--fit`, because their value is a neighbouring groove.

`--fit` refits on `raw_depth_mm`. By default it fits only the offset `b` (with `a = 1`). It fits `a` and `b` together only when all of these hold:
- there are at least 8 points
- the raw depths span at least 3 mm
- the fitted `a` is within [0.8, 1.25]
- its leave-one-out MAE beats the offset-only fit

This is a safety rule. A slope fitted over a narrow range is noise, and it could turn a worn tyre into "OK". The `id` names the model used (`fit-offset-nN` or `fit-affine-nN`). The tool writes `{id, a, b}` and prints the leave-one-out MAE before (identity) and after (the returned model). If the fitted offset has `|b| > 1.0` mm the tool refuses to write a calibration and exits 1 with `calibration offset out of bounds — check gauge data` (it never clamps). `--calib` rejects a file whose `a` is outside [0.8, 1.25] or whose `|b|` is above 1.0. Then run `l3` again with `--calib calibration.json`.

```
L3 accuracy (pred - gauge, mm)
overall  MAE=0.000 bias=+0.000 max=0.000 <=0.5mm=100.0% <=1.0mm=100.0% n=6 missing=0
inner    MAE=0.000 bias=+0.000 max=0.000 <=0.5mm=100.0% <=1.0mm=100.0% n=2 missing=0
...
calibration fit-offset-n6: a=1.0000 b=-0.0133 (n=6) -> calibration.json
LOO MAE before (identity on raw)=0.013 after=0.008
```

### `eval_l5`: video damage detection against annotated sheets

```
uv run python -m rodi_score.eval_l5 --videos DIR --truth truth.json --allow-external-ai
```

`truth.json` maps each video file to its annotated damages, each with the zone ids that count as a hit: `{"car.mp4": [{"zones": ["rear_bumper", "tailgate"], "note": "…"}]}`. The tool runs the same pipeline as the app (sharpest frame per half second, the whole walkaround in one provider call) and prints, per video, found/annotated, extra detections and every detection with time, zone, type and confidence, then the total recall and precision. Without `--allow-external-ai` (and `PROVIDER=gemini`, `GEMINI_API_KEY`) nothing leaves the machine and it exits with code 2. A truth file built from RODI's sheets is RODI data: keep it out of git.
