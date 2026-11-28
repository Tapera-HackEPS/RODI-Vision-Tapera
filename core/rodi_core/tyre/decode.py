"""Level 1: decode transcribed sidewall text into an Envelope[L1Result]."""
from __future__ import annotations

import re
import time
from datetime import date

from rodi_core.contract.v1 import Envelope, Flags, L1Result
from rodi_core.tyre.dot import decode_dot
from rodi_core.tyre.size_parser import parse_size

_XL = re.compile(r"\bXL\b|EXTRA LOAD")
_RF = re.compile(r"RUN ?FLAT|\bRFT\b|\bZP\b")
_MS = re.compile(r"M\+S|M/S|M&S")
_3PMSF = re.compile(r"3PMSF")


def extract_flags(text: str) -> Flags:
    up = text.upper()
    return Flags(
        xl=bool(_XL.search(up)),
        run_flat=bool(_RF.search(up)),
        m_s=bool(_MS.search(up)),
        three_pmsf=bool(_3PMSF.search(up)),
    )


def parse_sidewall_text(text: str, today: date) -> Envelope[L1Result]:
    t0 = time.perf_counter()
    warnings: list[str] = []

    size = parse_size(text)
    if size is None:
        warnings.append("no valid tyre size found")
    elif size.load_index is None:
        warnings.append("no load index or speed rating")
    dot, dot_warnings = decode_dot(text, today)
    warnings.extend(dot_warnings)
    dot_ok = dot is not None and dot.year is not None
    if dot is None:
        warnings.append("no DOT date code found")

    flags = extract_flags(text)

    found = (size is not None) + dot_ok
    status = ("failed", "partial", "ok")[found]
    if status == "ok" and size.load_index is None:
        status = "partial"
    confidence = (0.0, 0.5, 1.0)[found]
    if status == "ok":
        warnings = []

    return Envelope[L1Result](
        level=1,
        element_id="",
        status=status,
        result=L1Result(raw_input=text, size=size, dot=dot, flags=flags),
        confidence=confidence,
        warnings=warnings,
        engine="regex",
        processing_ms=int((time.perf_counter() - t0) * 1000),
    )
