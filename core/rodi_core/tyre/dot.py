"""DOT code decoding (week/year) and tyre age. `today` is always injected."""
from __future__ import annotations

import re
from datetime import date

from rodi_core.contract.v1 import DotInfo

_DOT_RE = re.compile(r"\bDOT\b")
_SIZE_LOOSE_RE = re.compile(
    r"\d{3}\s*/\s*\d{2}\s*[A-Z]{1,2}\s*\d{2}\s*(?:LT|C)?\s*\(?\s*\d{2,3}(?:/\d{2,3})?\s*[A-Z]?\)?"
)
_GROUP4 = re.compile(r"(?<!\d)\d{4}(?!\d)")
_LEGEND_RE = re.compile(r"\b(?:MAX|MAXIMUM|TREADWEAR|TRACTION|TEMPERATURE)\b")
_UNIT_AFTER = re.compile(r"\s*(?:KG|LBS?|BAR|PSI|KPA)\b")
_GROUP3 = re.compile(r"(?<!\d)\d{3}(?!\d)")


def decode_dot(text: str, today: date) -> tuple[DotInfo | None, list[str]]:
    up = text.upper()
    m = _DOT_RE.search(up)
    has_dot = m is not None
    tail = up[m.end():] if m else up
    tail = _SIZE_LOOSE_RE.sub(" ", tail)

    plant = None
    if has_dot:
        first = tail.split()[0] if tail.split() else ""
        plant = first[:2] or None

    # Trailing legends (MAX LOAD / MAX PRESS ...) can hold 4-digit numbers that
    # are not dates. Prefer the text before them, then fall back to everything.
    cut = _LEGEND_RE.search(tail)
    scopes = [tail[: cut.start()], tail] if cut else [tail]
    groups: list[str] = []
    for scope in scopes:
        groups = _groups(scope)
        valid = [g for g in groups if _check(g, today)[1] is None]
        if valid:
            return _build(valid[-1], text, plant, today), []
        if groups:
            break
    if not groups:
        groups = _groups(tail)

    if not groups:
        if has_dot and _GROUP3.findall(tail):
            code = _GROUP3.findall(tail)[-1]
            return (
                DotInfo(raw=text.strip(), plant_code=plant, date_code=code),
                [f"DOT code {code} has 3 digits: pre-2000 tyre, date not decoded"],
            )
        return None, []

    code = groups[-1]
    if not has_dot:
        return None, []  # stray 4-digit group without DOT: ignore silently
    info = DotInfo(raw=text.strip(), plant_code=plant, date_code=code)
    return info, [_check(code, today)[1]]


def _groups(s: str) -> list[str]:
    """4-digit groups not followed by a unit (KG, LBS, BAR, PSI, KPA)."""
    return [
        m.group()
        for m in _GROUP4.finditer(s)
        if not _UNIT_AFTER.match(s, m.end())
    ]


def _check(code: str, today: date) -> tuple[date | None, str | None]:
    ww, yy = int(code[:2]), int(code[2:])
    if not 1 <= ww <= 53:
        return None, f"DOT week {code[:2]} invalid (must be 01-53)"
    try:
        made = date.fromisocalendar(2000 + yy, ww, 1)
    except ValueError:
        return None, f"DOT week {code[:2]} does not exist in {2000 + yy}"
    if made > today:
        return None, f"DOT date {code} is in the future"
    return made, None


def _build(code: str, text: str, plant: str | None, today: date) -> DotInfo:
    made, _ = _check(code, today)
    assert made is not None
    return DotInfo(
        raw=text.strip(),
        plant_code=plant,
        date_code=code,
        week=int(code[:2]),
        year=2000 + int(code[2:]),
        manufactured_on=made,
        age_years=round((today - made).days / 365.25, 1),
    )
