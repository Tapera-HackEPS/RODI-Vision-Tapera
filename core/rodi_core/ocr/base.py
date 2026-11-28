"""OCR engine protocol and the lazily built, cached engine factory."""
from __future__ import annotations

import sys
from typing import Literal, Protocol

import numpy as np

from rodi_core.contract.v1 import OcrToken


class OcrEngine(Protocol):
    name: str

    def read(self, img: np.ndarray) -> list[OcrToken]: ...


_CACHE: dict[str, OcrEngine] = {}


def get_ocr_engine(name: Literal["paddle", "rapid"] = "paddle") -> OcrEngine:
    """Build each engine once. `paddle` falls back to `rapid` (stderr warning) on failure."""
    if name in _CACHE:
        return _CACHE[name]
    if name == "paddle":
        try:
            from .paddle_engine import PaddleEngine

            engine: OcrEngine = PaddleEngine()
        except Exception as e:  # noqa: BLE001 - ImportError or any init failure
            print(
                f"warning: paddleocr unavailable ({type(e).__name__}: {e}); using rapidocr",
                file=sys.stderr,
            )
            engine = get_ocr_engine("rapid")
    elif name == "rapid":
        from .paddle_engine import RapidEngine

        engine = RapidEngine()
    else:
        raise ValueError(f"unknown OCR engine: {name!r}")
    _CACHE[name] = engine
    return engine
