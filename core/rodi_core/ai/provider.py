from __future__ import annotations

import io
from typing import TYPE_CHECKING, Protocol

from PIL import Image, ImageOps

if TYPE_CHECKING:
    from rodi_core.config import Settings


class ExternalAIDisabled(Exception):
    """External AI is switched off (provider none, or gemini without ALLOW_EXTERNAL_AI)."""


class ProviderError(Exception):
    """The provider failed (network, quota, invalid output, missing key...)."""


class VisionProvider(Protocol):
    def read_sidewall(self, img: bytes) -> dict: ...

    def detect_damage(self, frames: list[bytes], hints: list[str], labels: list[str] | None = None) -> dict: ...


class NoneProvider:
    """Every method raises ExternalAIDisabled. Never touches the network."""

    def read_sidewall(self, img: bytes) -> dict:
        raise ExternalAIDisabled("external AI is disabled")

    def detect_damage(self, frames: list[bytes], hints: list[str], labels: list[str] | None = None) -> dict:
        raise ExternalAIDisabled("external AI is disabled")


def prepare_image(img: bytes, max_side: int = 1600) -> bytes:
    """Re-encode as JPEG, downscale so the longest side <= max_side, drop EXIF."""
    try:
        im = Image.open(io.BytesIO(img))
        im = ImageOps.exif_transpose(im)  # apply orientation before metadata is dropped
        im = im.convert("RGB")
    except Exception as e:
        raise ProviderError("invalid image") from e
    if max(im.size) > max_side:
        im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    clean = Image.new("RGB", im.size)
    clean.paste(im)  # fresh image: no info/exif carried over
    buf = io.BytesIO()
    clean.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def get_provider(settings: Settings) -> VisionProvider:
    if settings.provider == "mock":
        from .mock import MockProvider

        return MockProvider()
    if settings.provider == "gemini" and settings.allow_external_ai:
        from .gemini import GeminiProvider

        return GeminiProvider(settings)
    return NoneProvider()
