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


_SHOT_SUFFIX = re.compile(r"^(?P<prefix>.+)_(?P<n>\d+)$")


def _shot_key(path: Path) -> tuple[int, str]:
    m = _SHOT_SUFFIX.match(path.stem)
    return (int(m["n"]) if m else -1, path.name)


def iter_l3_inputs(directory: Path) -> Iterator[tuple[str, list[Path]]]:
    """Yield (element_id, shot paths) for L3, sorted by id.

    - ``<id>/`` subfolder: every image inside is a shot of element ``<id>``.
    - top-level ``<id>_<N>.<ext>``: grouped by the prefix before the LAST
      ``_<digits>`` suffix, shots ordered by N numerically.
    - top-level image without ``_<N>``: a single-shot element (its stem).
    Sources that resolve to the same id are merged into one element.
    """
    files: dict[str, list[Path]] = {}
    folders: dict[str, list[Path]] = {}
    for path in sorted(Path(directory).iterdir()):
        if _is_image(path):
            m = _SHOT_SUFFIX.match(path.stem)
            files.setdefault(m["prefix"] if m else path.stem, []).append(path)
        elif path.is_dir():
            images = sorted(p for p in path.iterdir() if _is_image(p))
            if images:
                folders[path.name] = images
    for eid in sorted(files.keys() | folders.keys()):
        yield eid, folders.get(eid, []) + sorted(files.get(eid, []), key=_shot_key)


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
