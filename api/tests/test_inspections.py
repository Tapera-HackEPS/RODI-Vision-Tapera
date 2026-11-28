from rodi_core.contract.v1 import DotInfo, Envelope, L2Result, SizeInfo

from app.routers import tyres


def test_create_has_four_tyres(client):
    i = client.post("/api/inspections", json={"plate": "1234ABC"}).json()
    assert sorted(t["position"] for t in i["tyres"]) == ["FL", "FR", "RL", "RR"]
    assert i["damages"] == []


def test_get_unknown_inspection_404(client):
    assert client.get("/api/inspections/nope").status_code == 404


def test_patch_vehicle_fields(client, insp):
    r = client.patch(f"/api/inspections/{insp}", json={"make_model": "Toyota Corolla", "colour": "Blanco", "km": 81234})
    assert r.status_code == 200
    got = client.get(f"/api/inspections/{insp}").json()
    assert (got["make_model"], got["colour"], got["km"], got["plate"]) == ("Toyota Corolla", "Blanco", 81234, "1234ABC")


def test_list_inspections_newest_first(client):
    a = client.post("/api/inspections", json={"plate": "A"}).json()["id"]
    b = client.post("/api/inspections", json={"plate": "B"}).json()["id"]
    ids = [i["id"] for i in client.get("/api/inspections").json()]
    assert ids.index(b) < ids.index(a)


def test_manual_size_override(client, insp):
    t = client.put(f"/api/inspections/{insp}/tyres/FL",
                   json={"size_text": "205/55 R16 91V", "dot_text": "DOT XX 3423"}).json()
    assert t["size_normalized"] == "205/55 R16 91V"
    assert t["source_size"] == "manual"
    assert t["age_years"] is not None
    assert t["size"]["load_kg"] == 615


def test_manual_bad_size_422(client, insp):
    r = client.put(f"/api/inspections/{insp}/tyres/FL", json={"size_text": "hola"})
    assert r.status_code == 422
    assert "medida" in r.json()["detail"].lower()


def test_manual_depths(client, insp):
    t = client.put(f"/api/inspections/{insp}/tyres/RR",
                   json={"depth_inner": 3.1, "depth_centre": 3.4, "depth_outer": 2.9}).json()
    assert (t["depth_inner"], t["depth_outer"], t["source_depth"]) == (3.1, 2.9, "manual")
    assert t["light"] == "REPLACE"


def test_bad_position_422(client, insp):
    assert client.put(f"/api/inspections/{insp}/tyres/XX", json={}).status_code == 422


def _l2_ok() -> Envelope[L2Result]:
    return Envelope[L2Result](
        level=2, element_id="FL", status="ok", confidence=0.9, engine="test", processing_ms=1,
        result=L2Result(raw_input="205/55 R16 91V DOT 3423",
                        size=SizeInfo(normalized="205/55 R16 91V", load_kg=615, speed_kmh=240),
                        dot=DotInfo(raw="3423", week=34, year=2023, age_years=3.3)),
    )


def test_sidewall_upload_uses_core(client, insp, monkeypatch, jpeg_bytes):
    monkeypatch.setattr(tyres, "sidewall_reader", lambda imgs, today: _l2_ok())
    r = client.post(f"/api/inspections/{insp}/tyres/FL/sidewall",
                    files=[("files", ("a.jpg", jpeg_bytes, "image/jpeg"))])
    assert r.status_code == 200, r.text
    t = r.json()
    assert t["size_normalized"] == "205/55 R16 91V" and t["source_size"] == "auto"
    assert t["l2"]["status"] == "ok" and t["age_years"] == 3.3


def test_sidewall_failed_keeps_fields_empty(client, insp, monkeypatch, jpeg_bytes):
    failed = Envelope[L2Result](level=2, element_id="FL", status="failed", confidence=0.0,
                                engine="test", processing_ms=1,
                                result=L2Result(raw_input="2O5/5S"))
    monkeypatch.setattr(tyres, "sidewall_reader", lambda imgs, today: failed)
    t = client.post(f"/api/inspections/{insp}/tyres/FL/sidewall",
                    files=[("files", ("a.jpg", jpeg_bytes, "image/jpeg"))]).json()
    assert t["size_normalized"] is None and t["source_size"] is None
    assert t["l2"]["result"]["raw_input"] == "2O5/5S"


def test_manual_override_survives_later_failed_ocr(client, insp, monkeypatch, jpeg_bytes):
    client.put(f"/api/inspections/{insp}/tyres/FL", json={"size_text": "205/55 R16 91V"})
    failed = Envelope[L2Result](level=2, element_id="FL", status="failed", confidence=0.0,
                                engine="test", processing_ms=1)
    monkeypatch.setattr(tyres, "sidewall_reader", lambda imgs, today: failed)
    t = client.post(f"/api/inspections/{insp}/tyres/FL/sidewall",
                    files=[("files", ("a.jpg", jpeg_bytes, "image/jpeg"))]).json()
    assert t["size_normalized"] == "205/55 R16 91V" and t["source_size"] == "manual"


def test_vocab_has_spanish_labels(client):
    v = client.get("/api/vocab").json()
    assert v["zones"]["tailgate"] == "Portón trasero"
    assert "trunk" not in v["zones"]
    assert v["types"]["chip"] == "Picotazo"
    assert set(v["groups"]) >= {"frontal", "trasera", "ruedas"}
