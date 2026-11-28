from datetime import date

import cv2
import numpy as np
import pytest

from rodi_core.ai.mock import MockProvider
from rodi_core.contract.v1 import OcrToken
from rodi_core.ocr import get_ocr_engine, preprocess_variants, read_sidewall

T = date(2026, 11, 28)
IMG = np.zeros((10, 10, 3), np.uint8)


class FakeEngine:
    name = "paddleocr"

    def __init__(self, calls):
        self.calls, self.n = calls, 0

    def read(self, img):
        out = self.calls[self.n % len(self.calls)]
        self.n += 1
        return [OcrToken(text=t, conf=0.9) for t in out]


def test_votes_across_variants():
    eng = FakeEngine([["2O5/55R16", "91V"], ["205/55 R16 91V"], ["DOT", "EX2J", "3423"]])
    e = read_sidewall([IMG], [eng], None, T)
    assert e.result.size.normalized == "205/55 R16 91V"
    assert e.result.dot.year == 2023
    assert e.engine == "paddleocr" and e.status == "ok" and e.level == 2
    assert e.result.field_confidence["size"] > 0


def test_majority_beats_single_noisy_read():
    eng = FakeEngine([["195/65 R15 91H"], ["205/55 R16 91V"], ["205/55 R16 91V"]])
    e = read_sidewall([IMG], [eng], None, T)
    assert e.result.size.normalized == "205/55 R16 91V"
    assert e.status == "partial"


def test_fallback_to_provider_only_when_nothing_plausible():
    prov = MockProvider({"raw_text": "205/55 R16 91V DOT 3423"})
    e = read_sidewall([IMG], [FakeEngine([["noise"]])], prov, T)
    assert e.engine == "gemini" and e.result.size
    ok = read_sidewall([IMG], [FakeEngine([["205/55 R16 91V"]])], prov, T)
    assert ok.engine == "paddleocr"


def test_provider_disabled_becomes_warning():
    from rodi_core.ai import NoneProvider

    e = read_sidewall([IMG], [FakeEngine([["noise"]])], NoneProvider(), T)
    assert e.status == "failed" and any("disabled" in w for w in e.warnings)


def test_no_provider_no_text_failed():
    e = read_sidewall([IMG], [FakeEngine([["noise"]])], None, T)
    assert e.status == "failed" and e.result.size is None and e.engine == "paddleocr"


def test_preprocess_variants():
    v = preprocess_variants(np.full((20, 30, 3), 100, np.uint8))
    assert len(v) == 6 and all(x.shape == (20, 30, 3) for x in v)
    assert preprocess_variants(np.zeros((8, 8), np.uint8))[0].ndim == 3


def test_paddle_falls_back_to_rapid(monkeypatch, capsys):
    import rodi_core.ocr.base as base

    monkeypatch.setattr(base, "_CACHE", {})
    monkeypatch.setitem(__import__("sys").modules, "rodi_core.ocr.paddle_engine", None)
    with pytest.raises(ImportError):  # module blocked entirely: rapid import also fails
        get_ocr_engine("paddle")
    assert "warning" in capsys.readouterr().err


@pytest.mark.slow
def test_real_engine_on_synthetic_render():
    try:
        eng = get_ocr_engine("paddle")
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"no OCR engine available offline: {e}")
    img = np.full((200, 900, 3), 128, np.uint8)
    cv2.putText(img, "205/55 R16 91V", (20, 120), cv2.FONT_HERSHEY_SIMPLEX, 2.5, (255, 255, 255), 6)
    e = read_sidewall([img], [eng], None, T)
    assert e.result.size is not None and e.result.size.normalized == "205/55 R16 91V"
