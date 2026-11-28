import json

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
    err = capsys.readouterr().err
    assert "unsafe" in err and "2 elements" in err


def test_run_safely_wraps_exception():
    from rodi_score.io import run_safely

    def boom():
        raise RuntimeError("x")

    env = run_safely("e", boom, level=1)
    assert env.status == "failed" and env.warnings == ["internal_error: RuntimeError"]


def test_l2_not_implemented(tmp_path):
    assert main(["l2", "--in", str(tmp_path), "--out", str(tmp_path)]) == 1
