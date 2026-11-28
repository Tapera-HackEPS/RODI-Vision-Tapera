"""Tyre size parsing with OCR-noise normalisation."""
from __future__ import annotations

import re

from rodi_core.contract.v1 import SizeInfo
from rodi_core.tyre.tables import LOAD_INDEX_KG, SPEED_KMH, load_kg, speed_kmh

_CONFUSABLE = {"O": "0", "I": "1", "L": "1", "S": "5", "B": "8", "Z": "2"}

_CONSTRUCTION_AHEAD = re.compile(r"\s*(?:ZR|R|D|B)\s*\d")
# The "/" is often read as "1" on embossed text: 205155R16.
_SIZE_RE = re.compile(
    r"(\d{3})\s*(?:/|1)\s*(\d{2})\s*(ZR|R|D|B)\s*(\d{2})\s*(?:LT|C)?\s*\(?\s*(\d{2,3})(?:/\d{2,3})?\s*([A-Z])\)?"
)

# Size without load index / speed rating (printed elsewhere on the sidewall). Not followed by a
# number, so an invalid service description ("205/55 R16 20V") is still rejected, not cut short.
_PARTIAL_RE = re.compile(r"(\d{3})\s*(?:/|1)\s*(\d{2})\s*(ZR|R|D|B)\s*(\d{2})(?!\s*\(?\s*\d)")


def _digitish(ch: str) -> bool:
    return ch.isdigit() or ch == "/"


def normalize_ocr_text(s: str) -> str:
    """Upper-case and fix letter/digit confusions inside digit runs only.

    A confusable letter is mapped when it touches a digit or '/', except:
    a letter at the end of a token that follows a digit (the speed rating),
    and the Z of a ZR construction code.
    """
    up = s.upper()
    out: list[str] = []
    n = len(up)
    for i, ch in enumerate(up):
        if ch not in _CONFUSABLE:
            out.append(ch)
            continue
        left = up[i - 1] if i > 0 else ""
        right = up[i + 1] if i + 1 < n else ""
        touches = _digitish(left) or _digitish(right)
        if not touches:
            out.append(ch)
        elif ch == "Z" and right == "R":
            out.append(ch)
        elif (
            left.isdigit()
            and (right == "" or (not right.isalnum() and right != "/"))
            and not _CONSTRUCTION_AHEAD.match(up, i + 1)
        ):
            out.append(ch)  # trailing speed-rating letter
        else:
            out.append(_CONFUSABLE[ch])
    return "".join(out)


def _plausible_dims(size: SizeInfo) -> bool:
    w, a, r = size.width_mm, size.aspect_ratio_pct, size.rim_diameter_in
    if w is None or a is None or r is None:
        return False
    return 125 <= w <= 355 and w % 5 == 0 and 25 <= a <= 85 and a % 5 == 0 and 12 <= r <= 24


def is_plausible(size: SizeInfo) -> bool:
    return (
        _plausible_dims(size)
        and size.load_index in LOAD_INDEX_KG
        and size.speed_rating in SPEED_KMH
    )


def _first_plausible(text: str) -> SizeInfo | None:
    for m in _SIZE_RE.finditer(text):
        w, a, cons, rim, li, sr = m.groups()
        size = SizeInfo(
            width_mm=int(w),
            aspect_ratio_pct=int(a),
            construction=cons,
            rim_diameter_in=int(rim),
            load_index=int(li),
            load_kg=load_kg(int(li)),
            speed_rating=sr,
            speed_kmh=speed_kmh(sr),
            normalized=f"{w}/{a} {cons}{rim} {li}{sr}",
        )
        if is_plausible(size):
            return size
    return None


def _first_partial(text: str) -> SizeInfo | None:
    for m in _PARTIAL_RE.finditer(text):
        w, a, cons, rim = m.groups()
        size = SizeInfo(width_mm=int(w), aspect_ratio_pct=int(a), construction=cons,
                        rim_diameter_in=int(rim), normalized=f"{w}/{a} {cons}{rim}")
        if _plausible_dims(size):
            return size
    return None


def parse_size(s: str) -> SizeInfo | None:
    """Full size (raw text, then OCR-normalised); failing that, a size without load index and speed."""
    up, norm = s.upper(), normalize_ocr_text(s)
    return _first_plausible(up) or _first_plausible(norm) or _first_partial(up) or _first_partial(norm)
