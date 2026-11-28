import json
import os

import pytest

from rodi_score.cli import main


def test_l1_txt_and_csv(tmp_path):
    i, o = tmp_path / "in", tmp_path / "out"
    i.mkdir()
    (i / "a.txt").write_text("205/55 R16 91V DOT XXXX 3423")
    (i / "batch.csv").write_text("id,text\nb,195/65 R15 91H\nc,???\n")
    assert main(["l1", "--in", str(i), "--out", str(o), "--today", "2026-11-28"]) == 0
    assert {p.stem for p in o.glob("*.json")} == {"a", "b", "c"}
    assert json.loads((o / "c.json").read_text())["status"] == "failed"
    assert json.loads((o / "a.json").read_text())["element_id"] == "a"


def test_missing_input_dir_exit_1(tmp_path):
    assert main(["l1", "--in", str(tmp_path / "nope"), "--out", str(tmp_path)]) == 1


def test_jsonl_and_unsafe_id(tmp_path, capsys):
    i, o = tmp_path / "in", tmp_path / "out"
    i.mkdir()
    (i / "x.jsonl").write_text(
        '{"id": "j1", "text": "205/55 R16 91V"}\nnot json\n{"id": "../evil", "text": "x"}\n'
    )
    assert main(["l1", "--in", str(i), "--out", str(o), "--today", "2026-11-28"]) == 0
    names = {p.stem for p in o.glob("*.json")}
    assert "j1" in names and not (tmp_path / "evil.json").exists()
    assert "2 elements" in capsys.readouterr().err
    evil = json.loads((o / ".._evil.json").read_text())
    assert evil["element_id"] == "../evil"


def test_run_safely_wraps_exception():
    from rodi_score.io import run_safely

    def boom():
        raise RuntimeError("x")

    env = run_safely("e", boom, level=1)
    assert env.status == "failed" and env.warnings == ["internal_error: RuntimeError"]


def test_l3_empty_input_exit_0(tmp_path, monkeypatch):
    monkeypatch.delenv("CALIB_PATH", raising=False)
    assert main(["l3", "--in", str(tmp_path), "--out", str(tmp_path / "out")]) == 0


def test_long_id_then_valid_row(tmp_path):
    i, o = tmp_path / "in", tmp_path / "out"
    i.mkdir()
    (i / "b.csv").write_text(f"id,text\n{'a' * 300},205/55 R16 91V\nz,195/65 R15 91H\n")
    assert main(["l1", "--in", str(i), "--out", str(o), "--today", "2026-11-28"]) == 0
    files = {p.name for p in o.glob("*.json")}
    assert "z.json" in files and len(files) == 2
    long_json = json.loads(next(p for p in o.glob("a*.json")).read_text())
    assert long_json["element_id"] == "a" * 300
    assert any("sanitised" in w for w in long_json["warnings"])


def test_dotdot_id_sanitised(tmp_path):
    i, o = tmp_path / "in", tmp_path / "out"
    i.mkdir()
    (i / "b.csv").write_text("id,text\n../x,205/55 R16 91V\n..,x\n")
    assert main(["l1", "--in", str(i), "--out", str(o), "--today", "2026-11-28"]) == 0
    assert json.loads((o / ".._x.json").read_text())["element_id"] == "../x"
    assert json.loads((o / "_.json").read_text())["element_id"] == ".."


def test_bom_inputs(tmp_path):
    i, o = tmp_path / "in", tmp_path / "out"
    i.mkdir()
    (i / "b.csv").write_bytes(b"\xef\xbb\xbfid,text\nb,195/65 R15 91H\n")
    (i / "j.jsonl").write_bytes(b'\xef\xbb\xbf{"id": "j", "text": "195/65 R15 91H"}\n')
    (i / "t.txt").write_bytes(b"\xef\xbb\xbf205/55 R16 91V")
    assert main(["l1", "--in", str(i), "--out", str(o), "--today", "2026-11-28"]) == 0
    assert {p.stem for p in o.glob("*.json")} == {"b", "j", "t"}
    assert json.loads((o / "t.json").read_text())["status"] != "failed"


def test_csv_error_isolated(tmp_path, capsys):
    i, o = tmp_path / "in", tmp_path / "out"
    i.mkdir()
    (i / "a.csv").write_text("id,text\nbad," + "x" * 200_000 + "\n")
    (i / "b.txt").write_text("205/55 R16 91V")
    assert main(["l1", "--in", str(i), "--out", str(o), "--today", "2026-11-28"]) == 0
    assert (o / "b.json").exists()
    assert "a.csv" in capsys.readouterr().err


# --- final review: unwritable --out is a broken environment (R25) -----------

@pytest.mark.parametrize("level", ["l1", "l3"])
def test_unwritable_out_exits_1(tmp_path, capsys, monkeypatch, level):
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        pytest.skip("root ignores directory permissions")
    monkeypatch.delenv("CALIB_PATH", raising=False)
    i, o = tmp_path / "in", tmp_path / "out"
    i.mkdir()
    o.mkdir()
    (i / "a.txt").write_text("205/55 R16 91V DOT XXXX 3423")
    o.chmod(0o500)
    try:
        assert main([level, "--in", str(i), "--out", str(o), "--today", "2026-11-28"]) == 1
    finally:
        o.chmod(0o700)
    assert "not writable" in capsys.readouterr().err
    assert list(o.iterdir()) == []


def test_out_dir_created_with_parents(tmp_path):
    i, o = tmp_path / "in", tmp_path / "a" / "b" / "out"
    i.mkdir()
    (i / "a.txt").write_text("205/55 R16 91V")
    assert main(["l1", "--in", str(i), "--out", str(o), "--today", "2026-11-28"]) == 0
    assert [p.name for p in o.iterdir()] == ["a.json"]
