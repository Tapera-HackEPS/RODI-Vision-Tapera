import io
import json

import pytest
from PIL import Image

from rodi_core.ai import gemini as gemini_mod
from rodi_core.ai.cache import DiskCache
from rodi_core.ai.mock import MockProvider
from rodi_core.ai.provider import (
    ExternalAIDisabled,
    ProviderError,
    get_provider,
    prepare_image,
)
from rodi_core.config import Settings

KEY = "sk-super-secret-key-123"


def _tiny():
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (1, 2, 3)).save(buf, format="JPEG")
    return buf.getvalue()


IMG = _tiny()


def S(**kw):
    return Settings(_env_file=None, **kw)


class FakeResponse:
    def __init__(self, text):
        self.text = text


class FakeModels:
    def __init__(self, behaviour):
        self.behaviour = behaviour
        self.calls = 0

    def generate_content(self, **kwargs):
        self.calls += 1
        return self.behaviour(self.calls)


class FakeClient:
    def __init__(self, behaviour):
        self.models = FakeModels(behaviour)


class FakeAPIError(Exception):
    def __init__(self, code, msg="boom"):
        super().__init__(msg)
        self.code = code


def gemini(monkeypatch, behaviour, key=KEY):
    client = FakeClient(behaviour)
    monkeypatch.setattr(gemini_mod, "_make_client", lambda api_key: client)
    monkeypatch.setattr(gemini_mod, "_quota_until", 0.0)
    sleeps = []
    p = get_provider(S(provider="gemini", allow_external_ai=True, gemini_api_key=key))
    p._sleep = sleeps.append
    return p, client, sleeps


def test_gemini_blocked_without_flag(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("client must not be created")

    monkeypatch.setattr(gemini_mod, "_make_client", boom)
    p = get_provider(S(provider="gemini", allow_external_ai=False, gemini_api_key=KEY))
    with pytest.raises(ExternalAIDisabled):
        p.read_sidewall(b"x")
    with pytest.raises(ExternalAIDisabled):
        p.detect_damage([b"x"], [])


def test_none_provider_disabled():
    with pytest.raises(ExternalAIDisabled):
        get_provider(S()).read_sidewall(b"x")


def test_mock_returns_fixture():
    p = get_provider(S(provider="mock"))
    assert "raw_text" in p.read_sidewall(b"x")
    assert p.detect_damage([b"x"], [])["detections"]


def test_mock_custom_values():
    p = MockProvider(sidewall={"raw_text": "A"}, damage={"detections": [], "warnings": []})
    assert p.read_sidewall(b"x") == {"raw_text": "A"}
    assert p.detect_damage([], []) == {"detections": [], "warnings": []}


def test_prepare_image_strips_exif_and_resizes(jpeg_with_exif_4000px):
    assert Image.open(io.BytesIO(jpeg_with_exif_4000px)).getexif()
    out = prepare_image(jpeg_with_exif_4000px)
    im = Image.open(io.BytesIO(out))
    assert im.format == "JPEG"
    assert max(im.size) == 1600 and not im.getexif()


def test_prepare_image_invalid_raises_provider_error():
    with pytest.raises(ProviderError):
        prepare_image(b"not an image")


def test_gemini_no_key_raises_on_use(monkeypatch):
    monkeypatch.setattr(gemini_mod, "_make_client", lambda k: pytest.fail("no client"))
    p = get_provider(S(provider="gemini", allow_external_ai=True))
    with pytest.raises(ProviderError, match="GEMINI_API_KEY not set"):
        p.read_sidewall(IMG)


def test_gemini_success_validates(monkeypatch, jpeg_with_exif_4000px):
    good = json.dumps({"raw_text": "205/55 R16", "width_mm": 205})
    p, client, _ = gemini(monkeypatch, lambda n: FakeResponse(good))
    out = p.read_sidewall(jpeg_with_exif_4000px)
    assert out["raw_text"] == "205/55 R16" and out["brand"] is None
    assert client.models.calls == 1


def test_gemini_malformed_json_raises_provider_error(monkeypatch):
    p, _, _ = gemini(monkeypatch, lambda n: FakeResponse("not json"))
    with pytest.raises(ProviderError):
        p.read_sidewall(IMG)


def test_gemini_schema_violation_raises_provider_error(monkeypatch):
    p, _, _ = gemini(monkeypatch, lambda n: FakeResponse(json.dumps({"width_mm": "wide"})))
    with pytest.raises(ProviderError):
        p.read_sidewall(IMG)


def test_gemini_timeout_raises_provider_error_after_3_attempts(monkeypatch):
    def b(n):
        raise TimeoutError("slow")

    p, client, sleeps = gemini(monkeypatch, b)
    with pytest.raises(ProviderError):
        p.detect_damage([IMG], [])
    assert client.models.calls == 3
    assert len(sleeps) == 2 and sleeps[1] > sleeps[0]


def test_sidewall_fallback_is_one_short_try(monkeypatch):
    """The receptionist is waiting on the sidewall: 3 x 30 s on an overloaded model outlasts the phone."""
    seen = []

    def b(n):
        raise FakeAPIError(503, "UNAVAILABLE: high demand")

    p, client, sleeps = gemini(monkeypatch, b)
    real = client.models.generate_content
    client.models.generate_content = lambda **kw: (seen.append(kw["config"].http_options.timeout), real(**kw))[1]
    with pytest.raises(ProviderError):
        p.read_sidewall(IMG)
    assert client.models.calls == 1 and sleeps == []
    assert seen[0] <= 25_000


def test_daily_quota_exhausted_skips_gemini_for_a_while(monkeypatch):
    def b(n):
        raise FakeAPIError(429, "RESOURCE_EXHAUSTED: Generate content requests per day limit exceeded on Free Tier")

    p, client, _ = gemini(monkeypatch, b)
    with pytest.raises(ProviderError):
        p.read_sidewall(IMG)
    calls = client.models.calls
    with pytest.raises(ProviderError, match="quota"):
        p.detect_damage([IMG], [])  # fails at once: no waiting on a call that cannot succeed
    assert client.models.calls == calls == 1


def test_gemini_retries_on_429_then_succeeds(monkeypatch):
    def b(n):
        if n < 3:
            raise FakeAPIError(429)
        return FakeResponse(json.dumps({"detections": [], "warnings": []}))

    p, client, _ = gemini(monkeypatch, b)
    assert p.detect_damage([IMG], ["front"])["detections"] == []
    assert client.models.calls == 3


def test_gemini_no_retry_on_400(monkeypatch):
    def b(n):
        raise FakeAPIError(400)

    p, client, _ = gemini(monkeypatch, b)
    with pytest.raises(ProviderError):
        p.read_sidewall(IMG)
    assert client.models.calls == 1


def test_key_never_in_error_message(monkeypatch):
    def b(n):
        raise FakeAPIError(500, f"bad request key={KEY}")

    p, _, _ = gemini(monkeypatch, b)
    with pytest.raises(ProviderError) as ei:
        p.read_sidewall(IMG)
    assert KEY not in str(ei.value)
    assert KEY not in repr(ei.value)
    assert KEY not in repr(ei.value.__cause__)
    assert KEY not in repr(ei.value.__context__)
    assert ei.value.__context__ is None


def test_malformed_json_error_has_no_context(monkeypatch):
    p, _, _ = gemini(monkeypatch, lambda n: FakeResponse("not json"))
    with pytest.raises(ProviderError) as ei:
        p.read_sidewall(IMG)
    assert ei.value.__context__ is None and ei.value.__cause__ is None


def test_gemini_httpx_timeout_retried_3_times(monkeypatch):
    import httpx2

    def b(n):
        raise httpx2.TimeoutException("read timeout")

    p, client, sleeps = gemini(monkeypatch, b)
    with pytest.raises(ProviderError):
        p.detect_damage([IMG], [])
    assert client.models.calls == 3 and len(sleeps) == 2


def test_gemini_httpx_connect_error_retried(monkeypatch):
    import httpx2

    def b(n):
        raise httpx2.ConnectError("refused")

    p, client, _ = gemini(monkeypatch, b)
    with pytest.raises(ProviderError):
        p.detect_damage([IMG], [])
    assert client.models.calls == 3


def test_packaged_mock_defaults_load_via_importlib_resources():
    from importlib import resources

    for name in ("sidewall.json", "damage.json"):
        txt = resources.files("rodi_core.ai").joinpath("fixtures", name).read_text(encoding="utf-8")
        assert json.loads(txt)
    SidewallAI = __import__("rodi_core.ai.schemas", fromlist=["x"]).SidewallAI
    DamageAI = __import__("rodi_core.ai.schemas", fromlist=["x"]).DamageAI
    SidewallAI.model_validate(MockProvider().read_sidewall(IMG))
    DamageAI.model_validate(MockProvider().detect_damage([IMG], []))


def test_disk_cache(tmp_path):
    c = DiskCache(tmp_path / "cache")
    calls = []

    def fn():
        calls.append(1)
        return {"a": 1}

    assert c.get_or_call((b"img", "prompt"), fn) == {"a": 1}
    assert c.get_or_call((b"img", "prompt"), fn) == {"a": 1}
    assert len(calls) == 1
    assert c.get_or_call((b"img", "other"), fn) == {"a": 1}
    assert len(calls) == 2
    assert DiskCache(tmp_path / "cache").get_or_call((b"img", "prompt"), fn) == {"a": 1}
    assert len(calls) == 2


def test_damage_call_labels_each_frame_and_waits_longer(monkeypatch):
    seen = {}

    class Models:
        def generate_content(self, **kw):
            seen.update(kw)
            return FakeResponse(json.dumps({"detections": [], "warnings": []}))

    client = type("C", (), {"models": Models()})()
    monkeypatch.setattr(gemini_mod, "_make_client", lambda api_key: client)
    p = get_provider(S(provider="gemini", allow_external_ai=True, gemini_api_key=KEY))
    p.detect_damage([IMG, IMG], ["pista"], labels=["Imagen 0 · 0:00", "Imagen 1 · 0:01"])
    c = seen["contents"]
    assert c[0].startswith(gemini_mod.DAMAGE_PROMPT) and "pista" in c[0]
    assert c[1] == "Imagen 0 · 0:00" and c[3] == "Imagen 1 · 0:01" and len(c) == 5
    assert seen["config"].http_options.timeout == gemini_mod.DAMAGE_TIMEOUT_S * 1000
    assert seen["config"].media_resolution.name == "MEDIA_RESOLUTION_HIGH"  # fine scuffs need detail
    assert gemini_mod.DAMAGE_TIMEOUT_S >= 180


def test_mock_and_none_accept_labels():
    assert get_provider(S(provider="mock")).detect_damage([b"x"], [], labels=["a"])["detections"]
    with pytest.raises(ExternalAIDisabled):
        get_provider(S()).detect_damage([b"x"], [], labels=["a"])


def test_damage_prompt_covers_wear_low_confidence_and_a_checklist():
    p = gemini_mod.DAMAGE_PROMPT.lower()
    for must in ("amarillent", "descolorid", "reflejo", "confidence baja", "primeros", "retrovisores", "llantas",
                 "mismo sitio", "esquinas", "blanquecin", "mojado"):
        assert must in p, must


def test_damage_request_schema_requires_box_and_frame(monkeypatch):
    """Optional fields get skipped by the model: without a box the report has no zoom photo."""
    seen = {}

    class Models:
        def generate_content(self, **kw):
            seen.update(kw)
            return FakeResponse(json.dumps({"detections": [{"type": "scratch"}], "warnings": []}))

    client = type("C", (), {"models": Models()})()
    monkeypatch.setattr(gemini_mod, "_make_client", lambda api_key: client)
    p = get_provider(S(provider="gemini", allow_external_ai=True, gemini_api_key=KEY))
    out = p.detect_damage([IMG], [])
    det_schema = seen["config"].response_schema.model_json_schema()["$defs"]
    item = next(v for k, v in det_schema.items() if "bbox_normalized" in v["properties"])
    assert {"bbox_normalized", "image_index"} <= set(item["required"])
    assert out["detections"][0]["bbox_normalized"] is None  # a reply without it is still accepted
