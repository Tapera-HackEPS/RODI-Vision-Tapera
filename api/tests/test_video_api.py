import cv2
import numpy as np
import pytest

from app.routers import video
from rodi_core.damage.video import VideoDamage


def video_bytes(tmp_path, seconds=4, fps=10) -> bytes:
    p = tmp_path / "walk.mp4"
    w = cv2.VideoWriter(str(p), cv2.VideoWriter_fourcc(*"mp4v"), fps, (160, 120))
    for i in range(seconds * fps):
        img = np.full((120, 160, 3), 90, np.uint8)
        cv2.rectangle(img, (i % 120, 30), (i % 120 + 30, 70), (250, 250, 250), -1)
        w.write(img)
    w.release()
    return p.read_bytes()


def one_damage(frames):
    return [VideoDamage(zone="rear_bumper", type="dent", description="Golpe bajo el piloto", severity="moderate",
                        confidence="alta", t0=frames[1].t, t1=frames[2].t, frame_index=1,
                        bbox=[0.2, 0.3, 0.6, 0.7])], []


def upload(client, insp, data, name="walk.mp4"):
    return client.post(f"/api/inspections/{insp}/video", files={"file": (name, data, "video/mp4")})


def test_video_gives_frames_and_pending_ai_damages(client, insp, tmp_path, monkeypatch):
    monkeypatch.setattr(video, "video_damage_detector", one_damage)
    r = upload(client, insp, video_bytes(tmp_path))
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body["frames"]) == 8 and body["ai"] == "on"  # 2 per second
    (d,) = body["damages"]
    assert (d["zone"], d["status"], d["source"], d["confidence"]) == ("rear_bumper", "pending", "ai", "alta")
    assert d["overview_media_id"] == body["frames"][1]["media_id"] and d["zoom_media_id"]
    assert d["video_t0"] == body["frames"][1]["t"] and d["video_t1"] == body["frames"][2]["t"]
    assert client.get(f"/api/inspections/{insp}/frames").json() == body["frames"]
    assert client.get(f"/api/media/{d['zoom_media_id']}").status_code == 200
    assert client.get(f"/api/inspections/{insp}").json()["damages"][0]["id"] == d["id"]


def test_without_ai_only_frames(client, insp, tmp_path, monkeypatch):
    monkeypatch.setattr(video, "video_damage_detector", lambda frames: ([], ["external AI disabled"]))
    body = upload(client, insp, video_bytes(tmp_path)).json()
    assert body["ai"] == "off" and body["damages"] == [] and len(body["frames"]) == 8


def test_not_a_video_is_415(client, insp):
    r = upload(client, insp, b"definitely not a video")
    assert r.status_code == 415 and "vídeo" in r.json()["detail"]


def test_video_too_big_is_413(settings, tmp_path):
    from fastapi.testclient import TestClient

    from app.main import create_app

    settings.max_video_mb = 1
    with TestClient(create_app(settings)) as c:
        i = c.post("/api/inspections", json={"plate": "X"}).json()["id"]
        r = upload(c, i, b"0" * (1024 * 1024 + 10))
    assert r.status_code == 413


def test_new_video_replaces_frames_and_old_ai_suggestions(client, insp, tmp_path, monkeypatch):
    monkeypatch.setattr(video, "video_damage_detector", one_damage)
    first = upload(client, insp, video_bytes(tmp_path)).json()
    client.patch(f"/api/damages/{first['damages'][0]['id']}", json={"status": "confirmed"})
    client.post(f"/api/inspections/{insp}/damages", json={"zone": "hood", "type": "chip"})
    monkeypatch.setattr(video, "video_damage_detector", one_damage)
    second = upload(client, insp, video_bytes(tmp_path, seconds=3)).json()
    assert len(client.get(f"/api/inspections/{insp}/frames").json()) == len(second["frames"]) == 6
    damages = client.get(f"/api/inspections/{insp}").json()["damages"]
    # confirmed AI damage and manual damage stay; the new suggestion is added
    assert sorted((d["source"], d["status"]) for d in damages) == [("ai", "confirmed"), ("ai", "pending"), ("manual", "confirmed")]


def test_damage_tagged_on_a_frame(client, insp, tmp_path, monkeypatch):
    monkeypatch.setattr(video, "video_damage_detector", lambda frames: ([], []))
    frame = upload(client, insp, video_bytes(tmp_path)).json()["frames"][2]
    r = client.post(f"/api/inspections/{insp}/damages",
                    json={"zone": "front_right_door", "type": "scratch", "frame_id": frame["media_id"], "point": [0.5, 0.4]})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["overview_media_id"] == frame["media_id"] and d["zoom_media_id"]
    assert d["video_t0"] == d["video_t1"] == frame["t"] and d["source"] == "manual"


def test_frame_from_another_inspection_rejected(client, insp, tmp_path, monkeypatch):
    monkeypatch.setattr(video, "video_damage_detector", lambda frames: ([], []))
    frame = upload(client, insp, video_bytes(tmp_path)).json()["frames"][0]
    other = client.post("/api/inspections", json={"plate": "Y"}).json()["id"]
    r = client.post(f"/api/inspections/{other}/damages", json={"zone": "hood", "type": "chip", "frame_id": frame["media_id"]})
    assert r.status_code == 404


@pytest.mark.parametrize("point", [[1.5, 0.2], [0.1]])
def test_bad_point_rejected(client, insp, point):
    r = client.post(f"/api/inspections/{insp}/damages", json={"zone": "hood", "type": "chip", "point": point})
    assert r.status_code == 422


def test_the_video_file_itself_is_never_served(client, insp, tmp_path, monkeypatch, settings):
    from sqlmodel import Session, select

    from app.models import Media

    monkeypatch.setattr(video, "video_damage_detector", lambda frames: ([], []))
    upload(client, insp, video_bytes(tmp_path))
    with Session(client.app.state.engine) as s:
        vid = s.exec(select(Media).where(Media.kind == "video")).one()
    assert client.get(f"/api/media/{vid.id}").status_code == 404


def test_provider_failure_is_reported_not_hidden(client, insp, tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(video, "video_damage_detector",
                        lambda frames: ([], ["frames 0-3: Gemini request failed: 403 PERMISSION_DENIED"]))
    body = upload(client, insp, video_bytes(tmp_path)).json()
    assert body["ai"] == "error" and "PERMISSION_DENIED" in body["warnings"][0]
    assert "PERMISSION_DENIED" in caplog.text


def test_concurrent_uploads_do_not_share_a_temp_file(tmp_path):
    import asyncio
    import io

    from fastapi import UploadFile

    async def both():
        a = UploadFile(io.BytesIO(b"a" * 10), filename="a.mp4")
        b = UploadFile(io.BytesIO(b"b" * 10), filename="b.mp4")
        return await asyncio.gather(video.save_video(a, tmp_path, 1), video.save_video(b, tmp_path, 1))

    pa, pb = asyncio.run(both())
    assert pa != pb and pa.read_bytes() == b"a" * 10 and pb.read_bytes() == b"b" * 10
