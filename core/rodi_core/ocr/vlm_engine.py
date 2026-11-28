"""Last-resort reader: ask the (opt-in) vision provider for the sidewall text."""
from __future__ import annotations

import cv2
import numpy as np
from pydantic import ValidationError

from rodi_core.ai import ExternalAIDisabled, ProviderError, VisionProvider
from rodi_core.ai.schemas import SidewallAI


def _ai_text(ai: SidewallAI) -> str:
    """raw_text when present, else rebuild a parseable string from structured fields."""
    if ai.raw_text and ai.raw_text.strip():
        return ai.raw_text
    parts: list[str] = []
    if ai.width_mm and ai.aspect_ratio and ai.rim_diameter_in:
        parts.append(f"{ai.width_mm}/{ai.aspect_ratio} {ai.construction or 'R'}{ai.rim_diameter_in}")
        if ai.load_index and ai.speed_rating:
            parts.append(f"{ai.load_index}{ai.speed_rating}")
    if ai.dot:
        parts.append(f"DOT {ai.dot}")
    return " ".join(parts)


def read_with_provider(
    provider: VisionProvider, imgs: list[np.ndarray]
) -> tuple[SidewallAI | None, str, list[str]]:
    """Return (validated answer, text, warnings). Never raises on provider failure."""
    warnings: list[str] = []
    for img in imgs:
        ok, buf = cv2.imencode(".jpg", img)
        if not ok:
            continue
        try:
            raw = provider.read_sidewall(buf.tobytes())
            ai = SidewallAI.model_validate(raw)
        except ExternalAIDisabled:
            return None, "", ["external AI disabled"]
        except ProviderError as e:
            warnings.append(f"provider error: {e}")
            continue
        except ValidationError:
            warnings.append("provider returned invalid output")
            continue
        text = _ai_text(ai)
        if text.strip():
            return ai, text, warnings
    return None, "", warnings
