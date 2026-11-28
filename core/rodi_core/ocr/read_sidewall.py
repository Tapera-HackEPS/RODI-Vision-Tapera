"""Level 2: read a sidewall photo, vote across image variants, decode with the L1 parser."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import date

import numpy as np

from rodi_core.ai import VisionProvider
from rodi_core.contract.v1 import (
    DotInfo,
    Envelope,
    L2Result,
    OcrBlock,
    OcrToken,
    SizeInfo,
)
from rodi_core.tyre.decode import extract_flags, parse_sidewall_text
from rodi_core.tyre.dot import decode_dot
from rodi_core.tyre.size_parser import parse_size

from .base import OcrEngine
from .preprocess import preprocess_variants
from .vlm_engine import read_with_provider


@dataclass
class _Vote:
    confs: list[float] = field(default_factory=list)
    engines: list[str] = field(default_factory=list)
    value: SizeInfo | DotInfo | None = None
    text: str = ""

    def add(self, conf: float, engine: str, value, text: str) -> None:
        self.confs.append(conf)
        self.engines.append(engine)
        if self.value is None:
            self.value, self.text = value, text

    @property
    def mean_conf(self) -> float:
        return sum(self.confs) / len(self.confs)

    @property
    def score(self) -> float:
        return self.mean_conf * (1 + 0.5 * len(self.confs))

    @property
    def confidence(self) -> float:
        """Mean OCR confidence, boosted by agreement (3+ votes = full weight)."""
        return round(min(1.0, self.mean_conf * (0.7 + 0.3 * min(len(self.confs), 3) / 3)), 3)


def _windows(tokens: list[OcrToken]):
    """Contiguous token windows, smallest first."""
    n = len(tokens)
    for width in range(1, n + 1):
        for i in range(n - width + 1):
            yield tokens[i : i + width]


def _mean(ts: list[OcrToken]) -> float:
    return sum(t.conf for t in ts) / len(ts)


def _size_matches(tokens: list[OcrToken]) -> dict[str, tuple[float, SizeInfo, str]]:
    found: dict[str, tuple[float, SizeInfo, str]] = {}
    for w in _windows(tokens):
        for text in (" ".join(t.text for t in w), "".join(t.text for t in w)):
            size = parse_size(text)
            if size is not None and size.normalized and size.normalized not in found:
                found[size.normalized] = (_mean(w), size, text)
    # A size without load index inside a full one from the same tokens is the same reading.
    return {k: v for k, v in found.items() if not any(o.startswith(k + " ") for o in found)}


def _fold_partial_sizes(votes: dict[str, _Vote]) -> dict[str, _Vote]:
    """Votes for "205/55 R16" count for "205/55 R16 91V" when a variant read the full size."""
    out = dict(votes)
    for key in list(out):
        full = [k for k in out if k.startswith(key + " ")]
        if full:
            target = max(full, key=lambda k: out[k].score)
            out[target].confs += out[key].confs
            out[target].engines += out[key].engines
            del out[key]
    return out


def _dot_matches(tokens: list[OcrToken], today: date) -> dict[str, tuple[float, DotInfo, str]]:
    found: dict[str, tuple[float, DotInfo, str]] = {}
    for w in _windows(tokens):
        text = " ".join(t.text for t in w)
        dot, _ = decode_dot(text, today)
        if dot is not None and dot.year is not None and dot.date_code:
            found.setdefault(dot.date_code, (_mean(w), dot, text))
    return found


def _best(votes: dict[str, _Vote]) -> _Vote | None:
    return max(votes.values(), key=lambda v: v.score, default=None)


def _failed(engine: str, warnings: list[str], t0: float, raw: str = "") -> Envelope[L2Result]:
    return Envelope[L2Result](
        level=2,
        element_id="",
        status="failed",
        result=L2Result(raw_input=raw, ocr=OcrBlock(raw_text=raw)),
        confidence=0.0,
        warnings=warnings,
        engine=engine,
        processing_ms=int((time.perf_counter() - t0) * 1000),
    )


def read_sidewall(
    imgs: list[np.ndarray],
    engines: list[OcrEngine],
    provider: VisionProvider | None,
    today: date,
) -> Envelope[L2Result]:
    t0 = time.perf_counter()
    default_engine = engines[0].name if engines else "none"
    if not imgs or not engines:
        return _failed(default_engine, ["no image or no OCR engine"], t0)

    size_votes: dict[str, _Vote] = {}
    dot_votes: dict[str, _Vote] = {}
    pooled: dict[str, OcrToken] = {}
    all_text: list[str] = []

    for img in imgs:
        for variant in preprocess_variants(img):
            for eng in engines:
                tokens = eng.read(variant)
                if not tokens:
                    continue
                spaced = " ".join(t.text for t in tokens)
                all_text.append(spaced)
                for t in tokens:
                    old = pooled.get(t.text)
                    if old is None or t.conf > old.conf:
                        pooled[t.text] = t
                # One vote per distinct value per (image, variant); its confidence is the
                # mean of the tokens in the smallest window that yields the value.
                for key, (conf, size, text) in _size_matches(tokens).items():
                    size_votes.setdefault(key, _Vote()).add(conf, eng.name, size, text)
                full_dot, _ = decode_dot(spaced, today)
                for key, (conf, dot, text) in _dot_matches(tokens, today).items():
                    if full_dot is not None and full_dot.date_code == key:
                        dot = full_dot  # keeps the plant code that sits outside the window
                    dot_votes.setdefault(key, _Vote()).add(conf, eng.name, dot, text)

    best_size, best_dot = _best(_fold_partial_sizes(size_votes)), _best(dot_votes)
    ocr_text = "\n".join(all_text)
    ocr_block = OcrBlock(raw_text=ocr_text, tokens=list(pooled.values()))

    if best_size is None and best_dot is None:
        return _fallback(imgs, provider, default_engine, ocr_block, today, t0)

    field_conf: dict[str, float] = {}
    warnings: list[str] = []
    size = dot = None
    winner = default_engine
    if best_size is not None:
        size = best_size.value
        field_conf["size"] = best_size.confidence
        winner = max(set(best_size.engines), key=best_size.engines.count)
    if best_dot is not None:
        dot = best_dot.value
        field_conf["dot"] = best_dot.confidence
        if best_size is None:
            winner = max(set(best_dot.engines), key=best_dot.engines.count)
    else:
        warnings.append("no DOT date code found")
    if best_size is None:
        warnings.append("no valid tyre size found")
    elif size.load_index is None:
        warnings.append("no load index or speed rating")

    found = len(field_conf)
    status = "ok" if found == 2 and size.load_index is not None else "partial"
    if status == "ok":
        warnings = []
    return Envelope[L2Result](
        level=2,
        element_id="",
        status=status,
        result=L2Result(
            raw_input=ocr_text,
            size=size,
            dot=dot,
            flags=extract_flags(ocr_text),
            ocr=ocr_block,
            field_confidence=field_conf,
        ),
        confidence=round(sum(field_conf.values()) / 2, 3),
        warnings=warnings,
        engine=winner,
        processing_ms=int((time.perf_counter() - t0) * 1000),
    )


def _fallback(
    imgs: list[np.ndarray],
    provider: VisionProvider | None,
    default_engine: str,
    ocr_block: OcrBlock,
    today: date,
    t0: float,
) -> Envelope[L2Result]:
    warnings = ["OCR found no plausible size or DOT"]
    if provider is None:
        return _failed(default_engine, warnings, t0, ocr_block.raw_text).model_copy(
            update={"result": L2Result(raw_input=ocr_block.raw_text, ocr=ocr_block)}
        )
    ai, text, prov_warnings = read_with_provider(provider, imgs)
    warnings += prov_warnings
    if ai is None:
        return _failed(default_engine, warnings, t0, ocr_block.raw_text).model_copy(
            update={"result": L2Result(raw_input=ocr_block.raw_text, ocr=ocr_block)}
        )
    l1 = parse_sidewall_text(text, today)
    assert l1.result is not None
    conf = min(l1.confidence, ai.confidence) if ai.confidence is not None else l1.confidence
    fc = {}
    if l1.result.size:
        fc["size"] = conf
    if l1.result.dot and l1.result.dot.year is not None:
        fc["dot"] = conf
    return Envelope[L2Result](
        level=2,
        element_id="",
        status=l1.status,
        result=L2Result(
            raw_input=text,
            size=l1.result.size,
            dot=l1.result.dot,
            flags=l1.result.flags,
            brand=ai.brand,
            model=ai.model,
            ocr=ocr_block,
            field_confidence=fc,
        ),
        confidence=conf,
        warnings=[*warnings, "read by external AI fallback", *l1.warnings],
        engine="gemini",
        processing_ms=int((time.perf_counter() - t0) * 1000),
    )
