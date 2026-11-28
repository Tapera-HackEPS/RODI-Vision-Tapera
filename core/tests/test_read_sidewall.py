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
    assert len(v) == 8 and all(x.shape == (20, 30, 3) for x in v)
    assert preprocess_variants(np.zeros((8, 8), np.uint8))[0].ndim == 3


def ribbed_sidewall(text: str = "205/55R16") -> np.ndarray:
    """Black-on-black sidewall: fine vertical ribs, raised letters that are smooth (no ribs)."""
    h, w = 380, 1400
    x = np.arange(w)
    ribs = np.where((x // 4) % 2 == 0, 45, 75).astype(np.uint8)
    img = np.tile(ribs, (h, 1))
    mask = np.zeros((h, w), np.uint8)
    cv2.putText(mask, text, (60, 250), cv2.FONT_HERSHEY_DUPLEX, 5.0, 255, 22, cv2.LINE_AA)
    img[mask > 127] = 58  # same mean brightness as the ribs: only the texture differs
    return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)


def test_texture_variant_turns_smooth_raised_letters_dark():
    img = np.tile(np.where((np.arange(400) // 4) % 2 == 0, 45, 75).astype(np.uint8), (200, 1))
    img[70:130, 140:260] = 60  # smooth block, same mean as the ribs
    tex = cv2.cvtColor(preprocess_variants(cv2.cvtColor(img, cv2.COLOR_GRAY2BGR))[3], cv2.COLOR_BGR2GRAY)
    assert tex[85:115, 160:240].mean() + 60 < tex[20:50, 20:380].mean()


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


class TokFake:
    """Returns fixed (text, conf) tokens per call, cycling."""

    name = "paddleocr"

    def __init__(self, calls):
        self.calls, self.n = calls, 0

    def read(self, img):
        out = self.calls[self.n % len(self.calls)]
        self.n += 1
        return [OcrToken(text=t, conf=c) for t, c in out]


def test_confidence_ignores_junk_tokens():
    eng = TokFake([[("205/55 R16 91V", 0.95), ("blah", 0.3), ("xx", 0.3)]])
    e = read_sidewall([IMG], [eng], None, T)
    assert e.result.field_confidence["size"] >= 0.9


def test_spaced_and_glued_forms_are_one_vote():
    # tokens form the size both spaced and glued; one variant must be one vote
    eng = TokFake([[("205/55", 0.9), ("R16", 0.9), ("91V", 0.9)]])
    e = read_sidewall([IMG], [eng], None, T)
    # 6 variants, 1 vote each -> confidence capped by the 3+ votes rule, no inflation beyond 1
    assert e.result.size.normalized == "205/55 R16 91V"
    assert e.result.field_confidence["size"] == 0.9


def test_reversed_junk_does_not_outvote_clean_variants():
    eng = TokFake([[("205/55 R16 91V", 0.9)], [("16R 55/502", 0.99)], [("205/55 R16 91V", 0.9)]])
    e = read_sidewall([IMG], [eng], None, T)
    assert e.result.size.normalized == "205/55 R16 91V"


@pytest.mark.slow
def test_real_engine_reads_ribbed_black_on_black_sidewall():
    env = read_sidewall([ribbed_sidewall()], [get_ocr_engine("rapid")], None, T)
    assert env.result.size is not None and env.result.size.normalized == "205/55 R16"


def test_partial_size_votes_join_the_matching_full_size():
    eng = TokFake([[("205/55R16", 0.9)], [("205/55 R16 91V", 0.8)]])
    e = read_sidewall([IMG], [eng], None, T)
    assert e.result.size.normalized == "205/55 R16 91V"


def test_size_without_load_index_is_kept_with_a_warning():
    e = read_sidewall([IMG], [TokFake([[("205/55R16", 0.95)]])], None, T)
    assert e.status == "partial" and e.result.size.normalized == "205/55 R16"
    assert "no load index or speed rating" in e.warnings
