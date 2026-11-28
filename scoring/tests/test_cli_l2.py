import json

import cv2
import numpy as np

import rodi_score.cli as cli
from rodi_core.contract.v1 import OcrToken
from rodi_score.cli import main


class FakeEngine:
    name = "paddleocr"
    built = 0

    def read(self, img):
        return [OcrToken(text="205/55 R16 91V", conf=0.9), OcrToken(text="DOT 3423", conf=0.9)]


def _png(path):
    cv2.imwrite(str(path), np.full((20, 20, 3), 90, np.uint8))


def test_cli_l2_corrupt_image(tmp_path):
    i, o = tmp_path / "in", tmp_path / "out"
    i.mkdir()
    (i / "x.jpg").write_bytes(b"notanimage")
    assert main(["l2", "--in", str(i), "--out", str(o)]) == 0
    assert json.loads((o / "x.json").read_text())["status"] == "failed"


def test_cli_l2_files_and_folders(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(cli, "get_ocr_engine", lambda *a, **k: calls.append(a) or FakeEngine())
    i, o = tmp_path / "in", tmp_path / "out"
    (i / "tyre2").mkdir(parents=True)
    _png(i / "a.PNG")
    _png(i / "tyre2" / "size.png")
    _png(i / "tyre2" / "dot.png")
    (i / "tyre2" / "notes.txt").write_text("x")
    (i / "readme.txt").write_text("ignored")
    assert main(["l2", "--in", str(i), "--out", str(o), "--today", "2026-11-28"]) == 0
    assert {p.stem for p in o.glob("*.json")} == {"a", "tyre2"}
    d = json.loads((o / "tyre2.json").read_text())
    assert d["level"] == 2 and d["status"] == "ok" and d["engine"] == "paddleocr"
    assert d["result"]["size"]["normalized"] == "205/55 R16 91V"
    assert calls == [("rapid",)]  # built once per run, rapid by default


def test_cli_l2_engine_flag(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(cli, "get_ocr_engine", lambda *a, **k: calls.append(a) or FakeEngine())
    i = tmp_path / "in"
    i.mkdir()
    _png(i / "a.png")
    assert main(["l2", "--in", str(i), "--out", str(tmp_path / "o"), "--ocr-engine", "paddle"]) == 0
    assert calls == [("paddle",)]


def test_cli_l2_provider_failure_is_not_fatal(tmp_path, monkeypatch, capsys):
    import rodi_core.ai as ai

    def boom(settings):
        raise RuntimeError("secret-key-123")

    monkeypatch.setattr(ai, "get_provider", boom)
    monkeypatch.setattr(cli, "get_ocr_engine", lambda *a, **k: FakeEngine())
    i = tmp_path / "in"
    i.mkdir()
    _png(i / "a.png")
    assert main(["l2", "--in", str(i), "--out", str(tmp_path / "o"), "--allow-external-ai"]) == 0
    err = capsys.readouterr().err
    assert "RuntimeError" in err and "secret-key-123" not in err
