"""DOT code decoding (week/year) and tyre age. `today` is always injected."""
from __future__ import annotations

import re
from datetime import date

from rodi_core.contract.v1 import DotInfo

_DOT_RE = re.compile(r"\bDOT\b")
_SIZE_LOOSE_RE = re.compile(
    r"\d{3}\s*/\s*\d{2}\s*[A-Z]{1,2}\s*\d{2}\s*\d{2,3}(?:/\d{2,3})?\s*[A-Z]?"
)
_GROUP4 = re.compile(r"(?<!\d)\d{4}(?!\d)")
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

    groups = _GROUP4.findall(tail)
    if not groups:
        if has_dot and _GROUP3.findall(tail):
            code = _GROUP3.findall(tail)[-1]
            return (
                DotInfo(raw=text.strip(), plant_code=plant, date_code=code),
                [f"DOT code {code} has 3 digits: pre-2000 tyre, date not decoded"],
            )
        return None, []

    code = groups[-1]
    ww, yy = int(code[:2]), int(code[2:])
    info = DotInfo(raw=text.strip(), plant_code=plant, date_code=code)
    problem = None
    made = None
    if not 1 <= ww <= 53:
        problem = f"DOT week {code[:2]} invalid (must be 01-53)"
    else:
        try:
            made = date.fromisocalendar(2000 + yy, ww, 1)
        except ValueError:
            problem = f"DOT week {code[:2]} does not exist in {2000 + yy}"
        else:
            if made > today:
                problem = f"DOT date {code} is in the future"
    if problem:
        if not has_dot:
            return None, []  # stray 4-digit group without DOT: ignore silently
        return info, [problem]

    info.week, info.year, info.manufactured_on = ww, 2000 + yy, made
    info.age_years = round((today - made).days / 365.25, 1)
    return info, []
