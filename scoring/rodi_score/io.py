"""Input readers and the crash barrier for the scoring CLI."""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import cv2
import numpy as np
from rodi_core.contract.v1 import Envelope


def _warn(msg: str) -> None:
    print(f"warning: {msg}", file=sys.stderr)


_UNSAFE_CHARS = re.compile(r"[^A-Za-z0-9._-]")
MAX_NAME = 100


def safe_filename(element_id: str) -> str:
    """Filesystem-safe stem for an element id; identity when already safe."""
    safe = _UNSAFE_CHARS.sub("_", element_id)
    if safe in ("", ".", ".."):
        safe = "_"
    if len(safe) > MAX_NAME:
        digest = hashlib.sha1(element_id.encode("utf-8", "replace")).hexdigest()[:8]
        safe = f"{safe[:MAX_NAME]}-{digest}"
    return safe


def iter_l1_inputs(directory: Path) -> Iterator[tuple[str, str]]:
    """Yield (element_id, text) from *.txt (stem = id), *.csv (id,text) and *.jsonl."""
    directory = Path(directory)
    for path in sorted(directory.iterdir()):
        if not path.is_file():
            continue
        try:
            yield from _iter_file(path)
        except (csv.Error, UnicodeError, OSError) as e:
            _warn(f"{path.name}: unreadable ({type(e).__name__}: {e}), rest of file skipped")


def _iter_file(path: Path) -> Iterator[tuple[str, str]]:
    suffix = path.suffix.lower()
    if suffix == ".txt":
        yield path.stem, path.read_text(encoding="utf-8-sig", errors="replace").strip()
    elif suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig", errors="replace") as fh:
            for n, row in enumerate(csv.DictReader(fh), start=2):
                eid = (row.get("id") or "").strip()
                if not eid:
                    _warn(f"{path.name} line {n}: missing id, skipped")
                    continue
                yield eid, row.get("text") or ""
    elif suffix == ".jsonl":
        with path.open(encoding="utf-8-sig", errors="replace") as fh:
            for n, line in enumerate(fh, start=1):
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                    eid, text = str(obj["id"]), obj.get("text") or ""
                except (ValueError, KeyError, TypeError, AttributeError):
                    _warn(f"{path.name} line {n}: invalid record, skipped")
                    continue
                yield eid, str(text)


IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".heic", ".webp"}


def _is_image(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES


def iter_l2_inputs(directory: Path) -> Iterator[tuple[str, list[Path]]]:
    """Yield (element_id, image paths): one per image file, one per subfolder (grouped)."""
    for path in sorted(Path(directory).iterdir()):
        if _is_image(path):
            yield path.stem, [path]
        elif path.is_dir():
            images = sorted(p for p in path.iterdir() if _is_image(p))
            if images:
                yield path.name, images


_SHOT_SUFFIX = re.compile(r"^(?P<prefix>.+)_(?P<n>[1-9])$")
# Coin method: one photo per zone, named by zone (``t1_inner.jpg`` or ``t1/inner.jpg``).
_ZONE_WORDS = {"inner": "inner", "int": "inner", "interior": "inner",
               "centre": "centre", "center": "centre", "centro": "centre", "cen": "centre",
               "outer": "outer", "ext": "outer", "exterior": "outer"}
_ZONE_SUFFIX = re.compile(r"^(?:(?P<prefix>.+)_)?(?P<zone>[A-Za-z]+)$")


def coin_zone(stem: str) -> str | None:
    """Zone named by a file stem (``t1_inner``, ``inner``, ``t1_CENTRE``), else None."""
    m = _ZONE_SUFFIX.match(stem)
    return _ZONE_WORDS.get(m["zone"].lower()) if m else None


def _zone_prefix(stem: str) -> str | None:
    m = _ZONE_SUFFIX.match(stem)
    return m["prefix"] if m and m["prefix"] and coin_zone(stem) else None


def iter_l3_inputs(directory: Path) -> Iterator[tuple[str, list[Path]]]:
    """Yield (element_id, shot paths) for L3, sorted by id.

    - ``<id>/`` subfolder (preferred): every image inside is a shot of ``<id>``.
    - top-level ``<prefix>_<zone>.<ext>`` (coin method, zone = inner/centre/outer
      and aliases) is always grouped under ``<prefix>``.
    - top-level ``<prefix>_<N>.<ext>`` with N a single digit 1-9 is grouped
      under ``<prefix>`` only when at least 2 files share that prefix (ruling
      R21), shots ordered by N. Anything else (``IMG_1234.jpg``,
      ``tyre_01.jpg``, a lone ``t2_1.jpg``) is its own element, id = full stem.
    Sources that resolve to the same id are merged into one element.
    """
    directory = Path(directory)
    top = [p for p in sorted(directory.iterdir()) if _is_image(p)]
    by_prefix: dict[str, list[Path]] = {}
    for p in top:
        m = _SHOT_SUFFIX.match(p.stem)
        if m:
            by_prefix.setdefault(m["prefix"], []).append(p)
    files: dict[str, list[Path]] = {}
    for p in top:
        m = _SHOT_SUFFIX.match(p.stem)
        zp = _zone_prefix(p.stem)
        eid = m["prefix"] if m and len(by_prefix[m["prefix"]]) >= 2 else zp or p.stem
        files.setdefault(eid, []).append(p)
    folders: dict[str, list[Path]] = {}
    for path in sorted(directory.iterdir()):
        if path.is_dir():
            images = sorted(p for p in path.iterdir() if _is_image(p))
            if images:
                folders[path.name] = images
    for eid in sorted(files.keys() | folders.keys()):
        yield eid, folders.get(eid, []) + files.get(eid, [])


def load_image(path: Path) -> np.ndarray | None:
    """Decode to a BGR array; None when the file is unreadable or not an image."""
    try:
        data = np.fromfile(str(path), dtype=np.uint8)
        return cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
    except (OSError, cv2.error):
        return None


def run_safely(
    element_id: str, fn: Callable[[], Envelope], level: int = 1, engine: str = "none"
) -> Envelope:
    """Run `fn`; any exception becomes a failed envelope instead of a crash."""
    try:
        return fn().model_copy(update={"element_id": element_id})
    except Exception as e:  # noqa: BLE001 - the CLI must never crash on bad input
        return Envelope(
            level=level,
            element_id=element_id,
            status="failed",
            result=None,
            confidence=0.0,
            warnings=[f"internal_error: {type(e).__name__}"],
            engine=engine,
            processing_ms=0,
        )
