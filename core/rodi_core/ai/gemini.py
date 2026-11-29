from __future__ import annotations

import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ValidationError

from .provider import ProviderError, prepare_image
from .schemas import DamageAI, DamageRequest, SidewallAI

if TYPE_CHECKING:
    from rodi_core.config import Settings

TIMEOUT_S = 30
SIDEWALL_TIMEOUT_S = 20  # one try only: the receptionist waits on it (the phone gives up at 90 s)
QUOTA_PAUSE_S = 600  # after "requests per day" exhausted, don't call (and wait on) Gemini for this long
_quota_until = 0.0  # module-level: a provider is built per request
DAMAGE_TIMEOUT_S = 240  # the whole walkaround (up to ~90 frames) in one request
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
    "Eres el recepcionista de un taller revisando la vuelta de 360° a un coche que entra. Las "
    "imágenes son fotogramas en orden de esa vuelta. Haz la ficha de entrada: todo desperfecto "
    "que el cliente podría decir después que no tenía.\n"
    "Qué contar:\n"
    "- Golpes y marcas: rayadas, rozaduras, raspones, abolladuras, picotazos de piedra, grietas.\n"
    "- Piezas rotas, desencajadas o que faltan (tapacubos, tapa de combustible, embellecedores).\n"
    "- Desgaste visible: pintura o barniz quemado por el sol, faros opacos o amarillentos, "
    "plásticos y retrovisores descoloridos, llantas rascadas.\n"
    "Cómo mirar:\n"
    "- Repasa pieza por pieza: paragolpes, capó, aletas, puertas, taloneras, portón, techo y sus "
    "bordes, lunas, faros y pilotos, retrovisores, ruedas y llantas.\n"
    "- Mira todos los fotogramas, también los primeros y los últimos: la vuelta empieza y acaba "
    "en el mismo sitio y ahí también hay daños.\n"
    "- Fíjate sobre todo en las esquinas de los paragolpes, los bajos, las taloneras y los "
    "pasos de rueda: es donde más rozaduras hay. Una rozadura suele verse como una marca clara o "
    "blanquecina sobre la pintura, o pintura levantada en el borde.\n"
    "- Una abolladura casi nunca se ve directamente: se nota porque el reflejo se deforma o se "
    "dobla en la chapa.\n"
    "- Un daño real está en el mismo sitio de la pieza en fotogramas seguidos, aunque cambie el "
    "ángulo. Un reflejo, una gota o una mancha de suciedad se mueve, cambia o desaparece de un "
    "fotograma al siguiente: eso NO es un daño. Si el coche está mojado o sucio, no marques "
    "puntos en capó, techo o lunas como picotazos salvo que se repitan igual en varios "
    "fotogramas.\n"
    "- Sombras, reflejos limpios y líneas de diseño de la carrocería NO son daños.\n"
    "Para cada daño: type y vehicle_area de las listas dadas; description breve en español con "
    "qué es y dónde exactamente (ej. 'Rayada vertical bajo la maneta'); severity (minor, "
    "moderate, severe, unknown); confidence de 0 a 1; image_index del fotograma donde mejor se "
    "ve; y bbox_normalized [x1,y1,x2,y2] del daño en ese fotograma.\n"
    "Cada daño una sola vez aunque salga en varios fotogramas; dos daños distintos en la misma "
    "pieza van por separado. Una persona revisará la lista: si algo parece un daño pero dudas, "
    "inclúyelo con confidence baja (0.2 a 0.5) en vez de callarlo. No inventes nada que no se vea. "
    "Devuelve JSON estructurado."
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


def _daily_quota(exc: BaseException) -> bool:
    """429 for the per-day free-tier limit: retrying cannot help until the quota resets."""
    msg = str(exc).lower()
    return getattr(exc, "code", None) == 429 and ("per day" in msg or "perday" in msg)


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

    def _call(self, prompt: str, images: list[bytes], schema: type[BaseModel], extra: str = "",
              labels: list[str] | None = None, timeout_s: int = TIMEOUT_S, high_res: bool = False,
              request_schema: type[BaseModel] | None = None, retries: int = MAX_RETRIES) -> dict:
        global _quota_until
        key = self._key()
        if time.monotonic() < _quota_until:
            raise ProviderError("Gemini daily quota exhausted: try again later")
        parts: list[Any] = []
        try:
            from google.genai import types

            for i, img in enumerate(images):
                if labels and i < len(labels):
                    parts.append(labels[i])  # "Imagen 3 · 0:12": anchors image_index and time
                parts.append(types.Part.from_bytes(data=prepare_image(img), mime_type="image/jpeg"))
            config = types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=request_schema or schema,
                http_options=types.HttpOptions(timeout=timeout_s * 1000),
                media_resolution=types.MediaResolution.MEDIA_RESOLUTION_HIGH if high_res else None,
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
        for attempt in range(retries + 1):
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
                if _daily_quota(e):
                    _quota_until = time.monotonic() + QUOTA_PAUSE_S
                    break
                if not _retryable(e) or attempt == retries:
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
        return self._call(SIDEWALL_PROMPT, [img], SidewallAI, timeout_s=SIDEWALL_TIMEOUT_S, retries=0)

    def detect_damage(self, frames: list[bytes], hints: list[str], labels: list[str] | None = None) -> dict:
        extra = "\n" + "\n".join(hints) if hints else ""
        return self._call(DAMAGE_PROMPT, frames, DamageAI, extra, labels=labels, timeout_s=DAMAGE_TIMEOUT_S, high_res=True,
                          request_schema=DamageRequest)
