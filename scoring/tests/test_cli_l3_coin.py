import json
import sys
from pathlib import Path

import cv2
import pytest

from rodi_score.cli import main
from rodi_score.io import coin_zone

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "core" / "tests"))
from coin_synth import coin_scene  # noqa: E402


@pytest.fixture(autouse=True)
def _no_env_calib(monkeypatch):
    monkeypatch.delenv("CALIB_PATH", raising=False)
    monkeypatch.delenv("COIN_CALIB_PATH", raising=False)


def _write(path: Path, depth: float):
    cv2.imwrite(str(path), coin_scene(depth))


def _run(i, o, *extra):
    return main(["l3", "--in", str(i), "--out", str(o), *extra])


@pytest.mark.parametrize("stem,zone", [("t1_inner", "inner"), ("t1_CENTRE", "centre"), ("t1_center", "centre"),
                                       ("t1_outer", "outer"), ("t1_int", "inner"), ("t1_ext", "outer"),
                                       ("inner", "inner"), ("t1_1", None), ("intern", None)])
def test_coin_zone_names(stem, zone):
    assert coin_zone(stem) == zone


def test_zone_named_files_are_measured_with_the_coin(tmp_path):
    i, o = tmp_path / "in", tmp_path / "out"
    i.mkdir()
    for z, d in (("inner", 3.3), ("centre", 5.0), ("outer", 4.4)):
        _write(i / f"t7_{z}.png", d)
    assert _run(i, o) == 0
    d = json.loads((o / "t7.json").read_text())
    assert d["engine"] == "coin-1eur" and d["status"] == "ok" and d["element_id"] == "t7"
    assert d["result"]["depth_mm"] == pytest.approx({"inner": 3.3, "centre": 5.0, "outer": 4.4}, abs=0.1)


def test_folder_with_zone_names(tmp_path):
    i, o = tmp_path / "in", tmp_path / "out"
    (i / "tyreA").mkdir(parents=True)
    _write(i / "tyreA" / "centre.png", 2.5)
    assert _run(i, o) == 0
    d = json.loads((o / "tyreA.json").read_text())
    assert d["engine"] == "coin-1eur" and d["status"] == "partial" and abs(d["result"]["depth_mm"]["centre"] - 2.5) <= 0.1


def test_method_coin_with_numbered_shots_maps_inner_centre_outer(tmp_path):
    i, o = tmp_path / "in", tmp_path / "out"
    i.mkdir()
    for n, d in ((1, 3.0), (2, 6.0), (3, 4.0)):
        _write(i / f"t9_{n}.png", d)
    assert _run(i, o, "--method", "coin") == 0
    d = json.loads((o / "t9.json").read_text())
    assert d["result"]["depth_mm"] == pytest.approx({"inner": 3.0, "centre": 6.0, "outer": 4.0}, abs=0.1)


def test_method_coin_with_too_many_unnamed_shots_fails_cleanly(tmp_path):
    i, o = tmp_path / "in", tmp_path / "out"
    i.mkdir()
    for n in range(1, 5):
        _write(i / f"t5_{n}.png", 4.0)
    assert _run(i, o, "--method", "coin") == 0
    d = json.loads((o / "t5.json").read_text())
    assert d["status"] == "failed"
