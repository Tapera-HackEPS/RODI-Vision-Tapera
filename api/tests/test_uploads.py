import io

from PIL import Image

from rodi_core.contract.v1 import Envelope, L2Result

from app.routers import tyres

FAILED = Envelope[L2Result](level=2, element_id="FL", status="failed", confidence=0.0, engine="t", processing_ms=0)


def _post(client, insp, data, name="a.jpg", mime="image/jpeg"):
    return client.post(f"/api/inspections/{insp}/tyres/FL/sidewall", files=[("files", (name, data, mime))])


def test_upload_rejects_non_image(client, insp):
    r = _post(client, insp, b"notanimage")
    assert r.status_code == 415
    assert "imagen" in r.json()["detail"].lower()


def test_upload_rejects_too_big(client, insp):
    r = _post(client, insp, b"\xff\xd8" + b"0" * (16 * 1024 * 1024))
    assert r.status_code == 413


def test_upload_accepts_heic(client, insp, heic_bytes, monkeypatch):
    seen = {}
    monkeypatch.setattr(tyres, "sidewall_reader", lambda imgs, today: (seen.setdefault("n", len(imgs)), FAILED)[1])
    r = _post(client, insp, heic_bytes, "a.heic", "image/heic")
    assert r.status_code == 200, r.text
    assert seen["n"] == 1


def test_upload_strips_exif(client, insp, settings, monkeypatch):
    monkeypatch.setattr(tyres, "sidewall_reader", lambda imgs, today: FAILED)
    img = Image.new("RGB", (32, 32))
    exif = img.getexif(); exif[0x010F] = "SecretPhoneMaker"
    buf = io.BytesIO(); img.save(buf, "JPEG", exif=exif)
    assert _post(client, insp, buf.getvalue()).status_code == 200
    stored = list(settings.media_dir.rglob("*.jpg"))
    assert len(stored) == 1 and b"SecretPhoneMaker" not in stored[0].read_bytes()


def test_decompression_bomb_rejected(client, insp):
    buf = io.BytesIO()
    Image.new("1", (20000, 20000)).save(buf, "PNG")
    r = _post(client, insp, buf.getvalue(), "b.png", "image/png")
    assert r.status_code == 413
