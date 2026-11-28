def _add(client, insp, **kw):
    body = {"zone": "front_bumper", "type": "scratch", "severity": "minor", **kw}
    return client.post(f"/api/inspections/{insp}/damages", json=body)


def test_add_manual_damage_is_confirmed(client, insp):
    d = _add(client, insp, location_note="esquina izquierda").json()
    assert d["status"] == "confirmed" and d["source"] == "manual"
    assert client.get(f"/api/inspections/{insp}").json()["damages"][0]["id"] == d["id"]


def test_unknown_zone_422(client, insp):
    assert _add(client, insp, zone="wing").status_code == 422


def test_unknown_type_422(client, insp):
    assert _add(client, insp, type="laser").status_code == 422


def test_patch_and_delete_damage(client, insp):
    d = _add(client, insp, status="pending", confidence="media").json()
    p = client.patch(f"/api/damages/{d['id']}", json={"status": "confirmed", "zone": "hood"}).json()
    assert (p["status"], p["zone"], p["confidence"]) == ("confirmed", "hood", "media")
    assert client.patch(f"/api/damages/{d['id']}", json={"zone": "wing"}).status_code == 422
    assert client.delete(f"/api/damages/{d['id']}").status_code == 204
    assert client.get(f"/api/inspections/{insp}").json()["damages"] == []


def test_damage_photo_and_media(client, insp, jpeg_bytes):
    d = _add(client, insp).json()
    r = client.post(f"/api/damages/{d['id']}/photo", files=[("file", ("d.jpg", jpeg_bytes, "image/jpeg"))])
    mid = r.json()["overview_media_id"]
    assert mid
    m = client.get(f"/api/media/{mid}")
    assert m.status_code == 200 and m.headers["content-type"] == "image/jpeg"
    assert client.get("/api/media/nope").status_code == 404


def test_report_endpoint_html(client, insp):
    _add(client, insp)
    client.put(f"/api/inspections/{insp}/tyres/RL", json={"depth_inner": 2.0, "depth_centre": 2.0, "depth_outer": 2.0})
    r = client.get(f"/api/inspections/{insp}/report")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert "1234ABC" in r.text and "Sustituir" in r.text and 'id="front_bumper" class="dmg confirmed' in r.text


def test_report_shows_damage_photo(client, insp, jpeg_bytes):
    d = _add(client, insp).json()
    mid = client.post(f"/api/damages/{d['id']}/photo",
                      files=[("file", ("d.jpg", jpeg_bytes, "image/jpeg"))]).json()["overview_media_id"]
    assert f'src="/api/media/{mid}"' in client.get(f"/api/inspections/{insp}/report").text


def test_report_empty_inspection_renders(client, insp):
    r = client.get(f"/api/inspections/{insp}/report")
    assert r.status_code == 200 and "Sin datos" in r.text


def test_intake_endpoint_html(client, insp):
    r = client.get(f"/api/inspections/{insp}/intake")
    assert r.status_code == 200 and "Ficha de entrada" in r.text


def test_video_upload_reserved(client, insp):
    assert client.post(f"/api/inspections/{insp}/video").status_code == 501


def test_ids_match_the_public_link_pattern(client, insp, jpeg_bytes):
    # infra/Caddyfile leaves /api/inspections/<32 hex>/report and /api/media/<32 hex> public.
    import re
    d = client.post(f"/api/inspections/{insp}/damages", json={"zone": "hood", "type": "dent"}).json()
    mid = client.post(f"/api/damages/{d['id']}/photo", files=[("file", ("d.jpg", jpeg_bytes, "image/jpeg"))]).json()["overview_media_id"]
    assert re.fullmatch(r"[0-9a-f]{32}", insp) and re.fullmatch(r"[0-9a-f]{32}", mid)
