import pytest
from rodi_core.contract.v1 import Envelope, ImageDiag, L3Result

from app.routers import tread


def _env(status="ok", depth=5.0, confidence=0.9, borrowed=(), reject=None):
    d = None if status == "failed" else depth
    return Envelope[L3Result](
        level=3, element_id="FL", status=status, confidence=confidence, engine="aruco", processing_ms=1,
        result=L3Result(depth_mm={"inner": d, "centre": d, "outer": d}, borrowed_zones=list(borrowed),
                        images=[ImageDiag(file="t.jpg", used=status != "failed", reject_reason=reject)]),
    )


@pytest.fixture
def spy(monkeypatch):
    calls = {}

    def install(env):
        def fake(imgs, orientation, element_id, **kw):
            calls["orientation"] = orientation
            calls["n"] = len(imgs)
            return env
        monkeypatch.setattr(tread, "tread_measurer", fake)
        return calls
    return install


def _post(client, insp, jpeg, pos="FL", **data):
    return client.post(f"/api/inspections/{insp}/tyres/{pos}/tread",
                       files=[("files", ("t.jpg", jpeg, "image/jpeg"))], data=data)


def test_ok_stores_depths(client, insp, jpeg_bytes, spy):
    spy(_env())
    r = _post(client, insp, jpeg_bytes).json()
    assert r["status"] == "ok" and r["reasons_es"] == []
    assert r["tyre"]["depth_centre"] == 5.0 and r["tyre"]["source_depth"] == "auto"
    assert r["tyre"]["light"] == "OK"


def test_failed_is_retake_with_spanish_reason(client, insp, jpeg_bytes, spy):
    spy(_env("failed", reject="blurry,card_tilted"))
    r = _post(client, insp, jpeg_bytes).json()
    assert r["status"] == "retake"
    assert any("movida" in x for x in r["reasons_es"]) and any("inclinada" in x for x in r["reasons_es"])
    assert r["tyre"]["depth_centre"] is None


def test_low_confidence_is_retake_but_keeps_previous(client, insp, jpeg_bytes, spy):
    spy(_env(depth=6.0))
    _post(client, insp, jpeg_bytes)
    spy(_env(depth=2.0, confidence=0.3))
    r = _post(client, insp, jpeg_bytes).json()
    assert r["status"] == "retake" and r["tyre"]["depth_centre"] == 6.0


def test_unknown_reason_has_generic_spanish(client, insp, jpeg_bytes, spy):
    spy(_env("failed", reject="processing_error:ValueError"))
    r = _post(client, insp, jpeg_bytes).json()
    assert r["reasons_es"] == ["No se ha podido medir: repite la foto o introduce la medida a mano."]


def test_default_orientation_from_position(client, insp, jpeg_bytes, spy):
    calls = spy(_env())
    _post(client, insp, jpeg_bytes, pos="FL")
    assert calls["orientation"] == "inner_right"
    _post(client, insp, jpeg_bytes, pos="RR")
    assert calls["orientation"] == "inner_left"
    _post(client, insp, jpeg_bytes, pos="RR", orientation="inner_right")
    assert calls["orientation"] == "inner_right"


def test_borrowed_zone_stored_and_caps_light(client, insp, jpeg_bytes, spy):
    spy(_env(depth=6.0, borrowed=["outer"]))
    t = _post(client, insp, jpeg_bytes).json()["tyre"]
    assert t["borrowed_zones"] == ["outer"] and t["light"] == "PLAN"


def test_manual_depth_clears_borrowed_zone(client, insp, jpeg_bytes, spy):
    spy(_env(depth=6.0, borrowed=["outer"]))
    _post(client, insp, jpeg_bytes)
    t = client.put(f"/api/inspections/{insp}/tyres/FL", json={"depth_outer": 5.5}).json()
    assert t["borrowed_zones"] == [] and t["light"] == "OK"


def test_manual_depth_not_overwritten_by_auto(client, insp, jpeg_bytes, spy):
    client.put(f"/api/inspections/{insp}/tyres/FL", json={"depth_inner": 3.0, "depth_centre": 3.0, "depth_outer": 3.0})
    spy(_env(depth=6.0))
    r = _post(client, insp, jpeg_bytes).json()
    assert r["status"] == "ok" and r["tyre"]["depth_centre"] == 6.0 and r["tyre"]["source_depth"] == "auto"


def test_real_core_on_blank_photo_asks_retake(client, insp, jpeg_bytes):
    r = _post(client, insp, jpeg_bytes).json()
    assert r["status"] == "retake"
    assert r["reasons_es"][0].startswith("La tarjeta no se ve")


def _partial(depths, confidence=0.6):
    return Envelope[L3Result](
        level=3, element_id="FL", status="partial", confidence=confidence, engine="aruco", processing_ms=1,
        result=L3Result(depth_mm=depths, images=[ImageDiag(file="t.jpg", used=True)]),
    )


def test_partial_result_keeps_unmeasured_zone_and_never_shows_ok(client, insp, jpeg_bytes, spy):
    client.put(f"/api/inspections/{insp}/tyres/FL", json={"depth_inner": 2.0, "depth_centre": 6.0, "depth_outer": 6.0})
    spy(_partial({"inner": None, "centre": 6.0, "outer": 6.0}))
    t = _post(client, insp, jpeg_bytes).json()["tyre"]
    assert t["depth_inner"] == 2.0 and t["light"] == "REPLACE"


def test_partial_result_on_fresh_tyre_is_capped(client, insp, jpeg_bytes, spy):
    spy(_partial({"inner": None, "centre": 6.0, "outer": 6.0}))
    t = _post(client, insp, jpeg_bytes).json()["tyre"]
    assert t["depth_inner"] is None and t["light"] == "PLAN"


def test_retake_does_not_store_rejected_envelope(client, insp, jpeg_bytes, spy):
    spy(_env(depth=6.0))
    _post(client, insp, jpeg_bytes)
    spy(_env(depth=2.0, confidence=0.3))
    _post(client, insp, jpeg_bytes)
    t = client.get(f"/api/inspections/{insp}").json()["tyres"][0]
    assert t["l3"]["result"]["depth_mm"]["centre"] == 6.0


def test_coin_photo_updates_only_its_zone(client, insp, monkeypatch):
    import sys
    from pathlib import Path
    import cv2
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "core" / "tests"))
    from coin_synth import coin_scene
    ok, buf = cv2.imencode(".jpg", coin_scene(3.6), [cv2.IMWRITE_JPEG_QUALITY, 95])
    client.put(f"/api/inspections/{insp}/tyres/FL", json={"depth_inner": 6.0, "depth_outer": 6.0})
    r = client.post(f"/api/inspections/{insp}/tyres/FL/tread", files=[("files", ("c.jpg", buf.tobytes(), "image/jpeg"))],
                    data={"method": "coin", "zones": "centre"})
    body = r.json()
    assert r.status_code == 200 and body["status"] == "ok", body
    t = body["tyre"]
    assert abs(t["depth_centre"] - 3.6) <= 0.15 and t["depth_inner"] == 6.0 and t["light"] == "PLAN"
    assert body["l3"]["engine"] == "coin-1eur"


def test_coin_needs_one_zone_per_photo(client, insp, jpeg_bytes):
    r = client.post(f"/api/inspections/{insp}/tyres/FL/tread", files=[("files", ("c.jpg", jpeg_bytes, "image/jpeg"))],
                    data={"method": "coin"})
    assert r.status_code == 422 and "zona" in r.json()["detail"]


def test_coin_retake_reason_in_spanish(client, insp, jpeg_bytes):
    r = client.post(f"/api/inspections/{insp}/tyres/FL/tread", files=[("files", ("c.jpg", jpeg_bytes, "image/jpeg"))],
                    data={"method": "coin", "zones": "inner"}).json()
    assert r["status"] == "retake" and r["reasons_es"][0].startswith("No se ve la moneda")
