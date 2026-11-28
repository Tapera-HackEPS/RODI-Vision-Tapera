import json
import sys
from pathlib import Path

import cv2
import pytest

from rodi_score.cli import main

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "core" / "tests"))
from synth import render_scene  # noqa: E402


@pytest.fixture(scope="module")
def scene_png(tmp_path_factory):
    p = tmp_path_factory.mktemp("scene") / "scene.png"
    cv2.imwrite(str(p), render_scene([6.0, 5.0, 3.2], [100, 150, 200])[0])
    return p.read_bytes()


@pytest.fixture(autouse=True)
def _no_env_calib(monkeypatch):
    monkeypatch.delenv("CALIB_PATH", raising=False)


def _run(i, o, *extra):
    return main(["l3", "--in", str(i), "--out", str(o), *extra])


def test_cli_l3_groups_by_prefix(tmp_path, scene_png):
    i, o = tmp_path / "in", tmp_path / "out"
    i.mkdir()
    for name in ("t1_1.png", "t1_2.png", "t2_1.png"):
        (i / name).write_bytes(scene_png)
    assert _run(i, o, "--orientation", "inner_left") == 0
    assert {p.stem for p in o.glob("*.json")} == {"t1", "t2_1"}  # R21: a lone _1 is not grouped
    d = json.loads((o / "t1.json").read_text())
    assert d["level"] == 3 and d["element_id"] == "t1" and d["status"] == "ok"
    assert [im["file"] for im in d["result"]["images"]] == ["t1_1.png", "t1_2.png"]
    assert abs(d["result"]["depth_mm"]["outer"] - 3.2) <= 0.1 and d["result"]["orientation"] == "inner_left"


def test_cli_l3_folders_single_files_and_corrupt(tmp_path, scene_png):
    i, o = tmp_path / "in", tmp_path / "out"
    (i / "front_left").mkdir(parents=True)
    (i / "front_left" / "a.png").write_bytes(scene_png)
    (i / "front_left" / "b.jpg").write_bytes(b"notanimage")
    (i / "rear_tyre.png").write_bytes(scene_png)  # no _N suffix: single-shot element "rear_tyre"
    (i / "junk_1.jpg").write_bytes(b"garbage")  # lone _1: its own element "junk_1"
    (i / "notes.txt").write_text("ignored")
    assert _run(i, o) == 0
    assert {p.stem for p in o.glob("*.json")} == {"front_left", "rear_tyre", "junk_1"}
    fl = json.loads((o / "front_left.json").read_text())
    assert fl["status"] == "ok"
    assert [im["reject_reason"] for im in fl["result"]["images"]] == [None, "unreadable"]
    junk = json.loads((o / "junk_1.json").read_text())
    assert junk["status"] == "failed" and junk["engine"] == "fallback"
    assert junk["result"]["depth_mm"] == {"inner": None, "centre": None, "outer": None}
    assert junk["result"]["images"][0]["reject_reason"] == "unreadable"
    assert any("orientation" in w for w in fl["warnings"])


def test_cli_l3_shot_order(tmp_path, scene_png):
    i, o = tmp_path / "in", tmp_path / "out"
    i.mkdir()
    for n in (3, 2, 1):
        (i / f"a_b_{n}.png").write_bytes(scene_png)
    assert _run(i, o) == 0
    d = json.loads((o / "a_b.json").read_text())
    assert [im["file"] for im in d["result"]["images"]] == ["a_b_1.png", "a_b_2.png", "a_b_3.png"]


def test_cli_l3_grouping_rules(tmp_path):
    from rodi_score.io import iter_l3_inputs

    i = tmp_path / "in"
    i.mkdir()
    for name in ("IMG_1234.jpg", "IMG_1235.jpg", "tyre_01.jpg", "t1_1.jpg", "t1_2.jpg", "t1_3.jpg", "t2_1.jpg"):
        (i / name).write_bytes(b"x")
    got = {eid: [p.name for p in ps] for eid, ps in iter_l3_inputs(i)}
    assert got == {
        "IMG_1234": ["IMG_1234.jpg"],
        "IMG_1235": ["IMG_1235.jpg"],
        "tyre_01": ["tyre_01.jpg"],
        "t1": ["t1_1.jpg", "t1_2.jpg", "t1_3.jpg"],
        "t2_1": ["t2_1.jpg"],
    }


def test_cli_l3_sanitised_id_keeps_original(tmp_path, scene_png):
    i, o = tmp_path / "in", tmp_path / "out"
    (i / "front left #1").mkdir(parents=True)
    (i / "front left #1" / "a.png").write_bytes(scene_png)
    assert _run(i, o) == 0
    d = json.loads((o / "front_left__1.json").read_text())
    assert d["element_id"] == "front left #1" and any("sanitised" in w for w in d["warnings"])


def test_cli_l3_calib_file(tmp_path, scene_png):
    i, o = tmp_path / "in", tmp_path / "out"
    i.mkdir()
    (i / "t.png").write_bytes(scene_png)
    c = tmp_path / "cal.json"
    c.write_text('{"id": "lab1", "a": 1.0, "b": -0.5}')
    assert _run(i, o, "--calib", str(c), "--orientation", "inner_left") == 0
    d = json.loads((o / "t.json").read_text())["result"]
    assert d["calibration"]["id"] == "lab1" and abs(d["depth_mm"]["centre"] - 4.5) <= 0.1
    assert abs(d["raw_depth_mm"]["centre"] - 5.0) <= 0.1


def test_cli_l3_calib_from_settings_env(tmp_path, scene_png, monkeypatch):
    i, o = tmp_path / "in", tmp_path / "out"
    i.mkdir()
    (i / "t.png").write_bytes(scene_png)
    c = tmp_path / "cal.json"
    c.write_text('{"id": "env", "a": 1.0, "b": 0.0}')
    monkeypatch.setenv("CALIB_PATH", str(c))
    assert _run(i, o) == 0
    assert json.loads((o / "t.json").read_text())["result"]["calibration"]["id"] == "env"


def test_cli_l3_bad_calib_exits_1(tmp_path, capsys):
    i = tmp_path / "in"
    i.mkdir()
    assert _run(i, tmp_path / "out", "--calib", str(tmp_path / "missing.json")) == 1
    assert "calibration" in capsys.readouterr().err


def test_cli_l3_internal_error_still_returns_l3result(tmp_path, scene_png, monkeypatch):
    import rodi_score.cli as cli

    def boom(*a, **k):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(cli, "measure_tread", boom)
    i, o = tmp_path / "in", tmp_path / "out"
    i.mkdir()
    (i / "t1.png").write_bytes(scene_png)
    assert _run(i, o) == 0
    d = json.loads((o / "t1.json").read_text())
    assert d["status"] == "failed" and d["engine"] == "fallback" and d["element_id"] == "t1"
    r = d["result"]
    assert r is not None and r["depth_mm"] == {"inner": None, "centre": None, "outer": None}
    assert r["traffic_light"] is None and r["min_mm"] is None
    assert [im["file"] for im in r["images"]] == ["t1.png"] and not r["images"][0]["used"]
    assert "internal_error: RuntimeError" in d["warnings"]
    assert not any("secret" in w for w in d["warnings"])
