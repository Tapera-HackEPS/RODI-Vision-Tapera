from __future__ import annotations

import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ValidationError

from .provider import ProviderError, prepare_image
from .schemas import DamageAI, SidewallAI

if TYPE_CHECKING:
    from rodi_core.config import Settings

TIMEOUT_S = 30
MAX_RETRIES = 2
BACKOFF_BASE_S = 1.0

SIDEWALL_PROMPT = (
    "Lee únicamente la información visible en el flanco del neumático. No infieras ni inventes "
    "datos. Si un campo no se distingue con seguridad, devuelve null. Devuelve JSON conforme al "
    "esquema. Extrae marca, modelo, anchura, perfil, construcción, diámetro de llanta, índice de "
    "carga, índice de velocidad y código DOT. Incluye texto visible relevante y advertencias de "
    "legibilidad."
)
DAMAGE_PROMPT = (
    "Inspecciona la imagen del vehículo y enumera exclusivamente daños que sean visibles. Para "
    "cada daño, describe brevemente, asigna una categoría (scratch, dent, paint_damage, "
    "broken_part, wheel_damage, other) y una severidad visual aproximada (minor, moderate, "
    "severe, unknown), indica la zona del vehículo y, si puedes, una bounding box normalizada "
    "[x1,y1,x2,y2] relativa a la imagen. No inventes daños. Si no estás seguro, expresa la "
    "incertidumbre. Devuelve JSON estructurado."
)


def _make_client(api_key: str) -> Any:
    from google import genai  # imported lazily: never loaded while the gate is closed

    return genai.Client(api_key=api_key)


def _transport_errors() -> tuple[type[BaseException], ...]:
    """Network-level errors google-genai can raise (it uses httpx2, or httpx when installed)."""
    errs: list[type[BaseException]] = [TimeoutError, ConnectionError]
    for name in ("httpx2", "httpx"):
        try:
            mod = __import__(name)
        except ImportError:
            continue
        errs.append(mod.TransportError)  # parent of TimeoutException, ConnectError, ReadError...
    return tuple(errs)


def _retryable(exc: BaseException) -> bool:
    if isinstance(exc, _transport_errors()):
        return True
    code = getattr(exc, "code", None)
    return isinstance(code, int) and (code == 429 or 500 <= code < 600)


class GeminiProvider:
    def __init__(self, settings: Settings, sleep: Callable[[float], None] = time.sleep):
        # No client, no import, no network here. The client is built on first use.
        self._settings = settings
        self._client: Any = None
        self._sleep = sleep

    def _key(self) -> str:
        secret = self._settings.gemini_api_key
        key = secret.get_secret_value() if secret else ""
        if not key:
            raise ProviderError("GEMINI_API_KEY not set")
        return key

    def _redact(self, text: str, key: str) -> str:
        return text.replace(key, "***") if key else text

    def _call(self, prompt: str, images: list[bytes], schema: type[BaseModel], extra: str = "") -> dict:
        key = self._key()
        parts: list[Any] = []
        try:
            from google.genai import types

            for img in images:
                parts.append(types.Part.from_bytes(data=prepare_image(img), mime_type="image/jpeg"))
            config = types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=schema,
                http_options=types.HttpOptions(timeout=TIMEOUT_S * 1000),
            )
        except ProviderError:
            raise
        except Exception as e:
            build_err = f"request build failed: {type(e).__name__}"
        else:
            build_err = None
        if build_err is not None:
            raise ProviderError(self._redact(build_err, key))
        contents = [prompt + extra, *parts]

        failure: str | None = None
        for attempt in range(MAX_RETRIES + 1):
            try:
                if self._client is None:
                    self._client = _make_client(key)
                resp = self._client.models.generate_content(
                    model=self._settings.gemini_model, contents=contents, config=config
                )
                return self._validate(resp.text, schema, key)
            except ProviderError:
                raise
            except Exception as e:
                failure = self._redact(f"{type(e).__name__}: {e}", key)
                if not _retryable(e) or attempt == MAX_RETRIES:
                    break
                self._sleep(BACKOFF_BASE_S * (2**attempt))
        raise ProviderError(f"Gemini request failed: {failure}")

    def _validate(self, text: str | None, schema: type[BaseModel], key: str) -> dict:
        try:
            return schema.model_validate_json(text or "").model_dump()
        except ValidationError:
            pass
        raise ProviderError("Gemini returned invalid JSON for the expected schema")

    def read_sidewall(self, img: bytes) -> dict:
        return self._call(SIDEWALL_PROMPT, [img], SidewallAI)

    def detect_damage(self, frames: list[bytes], hints: list[str]) -> dict:
        extra = f"\nPistas de zona: {', '.join(hints)}" if hints else ""
        return self._call(DAMAGE_PROMPT, frames, DamageAI, extra)
