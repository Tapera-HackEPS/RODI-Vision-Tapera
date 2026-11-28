import json

from rodi_core.contract.v1 import Calibration, Envelope, L3Result, write_envelope
from rodi_score import eval_l3


def _pred(out, eid, depth, raw=None, calib=None, borrowed=None):
    r = L3Result(depth_mm=depth, raw_depth_mm=raw or {}, calibration=calib or Calibration(),
                 borrowed_zones=borrowed or [])
    env = Envelope[L3Result](level=3, element_id=eid, status="ok", result=r, confidence=0.9,
                             engine="aruco-profile", processing_ms=1)
    write_envelope(env, out)


def _gauge(path, rows):
    path.write_text("element_id,zone,gauge_mm\n" + "".join(f"{e},{z},{g}\n" for e, z, g in rows))


def test_eval_l3_reports_mae(tmp_path, capsys):
    pred = tmp_path / "pred"
    _pred(pred, "t1", {"inner": 5.0, "centre": 4.0, "outer": 3.0})
    _pred(pred, "t2", {"inner": 6.0, "centre": None, "outer": 2.0})
    g = tmp_path / "g.csv"
    # errors: t1 inner +0.2, centre -0.4, outer +1.0; t2 inner 0.0, outer -0.6; t2 centre missing
    _gauge(g, [("t1", "inner", 4.8), ("t1", "centre", 4.4), ("t1", "outer", 2.0),
               ("t2", "inner", 6.0), ("t2", "centre", 5.0), ("t2", "outer", 2.6)])
    assert eval_l3.main(["--pred", str(pred), "--gauge", str(g)]) == 0
    out = capsys.readouterr().out
    assert "MAE" in out
    overall = next(line for line in out.splitlines() if line.startswith("overall"))
    assert "0.440" in overall  # (0.2+0.4+1.0+0+0.6)/5
    assert "missing=1" in overall and "n=5" in overall
    s = eval_l3.summarise([0.2, -0.4, 1.0, 0.0, -0.6])
    assert abs(s["mae"] - 0.44) < 1e-9 and abs(s["bias"] - 0.04) < 1e-9 and s["max"] == 1.0
    assert s["within_0_5"] == 60.0 and s["within_1_0"] == 100.0


def test_eval_l3_missing_prediction_file_counts_as_missing(tmp_path, capsys):
    pred = tmp_path / "pred"
    _pred(pred, "t1", {"inner": 5.0, "centre": 4.0, "outer": 3.0})
    g = tmp_path / "g.csv"
    _gauge(g, [("t1", "inner", 5.0), ("nope", "inner", 5.0)])
    assert eval_l3.main(["--pred", str(pred), "--gauge", str(g)]) == 0
    overall = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("overall"))
    assert "n=1" in overall and "missing=1" in overall


def test_eval_l3_fit_uses_raw_depths(tmp_path, capsys):
    pred = tmp_path / "pred"
    old = Calibration(id="old", a=1.0, b=0.3)
    _pred(pred, "t1", {"inner": 5.3, "centre": 4.3, "outer": 3.3},
          raw={"inner": 5.0, "centre": 4.0, "outer": 3.0}, calib=old)
    _pred(pred, "t2", {"inner": 6.3, "centre": None, "outer": None}, calib=old)  # no raw: inverted
    g = tmp_path / "g.csv"
    _gauge(g, [("t1", "inner", 4.5), ("t1", "centre", 3.5), ("t1", "outer", 2.5), ("t2", "inner", 5.5)])
    cal = tmp_path / "cal.json"
    assert eval_l3.main(["--pred", str(pred), "--gauge", str(g), "--fit", "--out", str(cal)]) == 0
    c = json.loads(cal.read_text())
    assert set(c) == {"id", "a", "b"} and c["a"] == 1.0 and abs(c["b"] + 0.5) < 1e-6
    out = capsys.readouterr().out
    assert "LOO MAE" in out


def test_eval_l3_fit_requires_out(tmp_path, capsys):
    pred = tmp_path / "pred"
    pred.mkdir()
    g = tmp_path / "g.csv"
    _gauge(g, [])
    assert eval_l3.main(["--pred", str(pred), "--gauge", str(g), "--fit"]) != 0


def test_eval_l3_fit_excludes_borrowed_but_mae_includes_them(tmp_path, capsys):
    pred = tmp_path / "pred"
    # t1 outer is borrowed (a neighbour's groove): way off the gauge. It must
    # still count in the graded MAE, but must not drag the calibration fit.
    _pred(pred, "t1", {"inner": 5.0, "centre": 4.0, "outer": 4.0},
          raw={"inner": 5.0, "centre": 4.0, "outer": 4.0}, borrowed=["outer"])
    g = tmp_path / "g.csv"
    _gauge(g, [("t1", "inner", 4.5), ("t1", "centre", 3.5), ("t1", "outer", 1.0)])
    cal = tmp_path / "cal.json"
    assert eval_l3.main(["--pred", str(pred), "--gauge", str(g), "--fit", "--out", str(cal)]) == 0
    c = json.loads(cal.read_text())
    assert c["id"] == "fit-offset-n2" and abs(c["b"] + 0.5) < 1e-6
    overall = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("overall"))
    assert "n=3" in overall and "MAE=1.333" in overall  # (0.5 + 0.5 + 3.0) / 3


def test_eval_l3_fit_out_of_bounds_offset_exits_1(tmp_path, capsys):
    pred = tmp_path / "pred"
    _pred(pred, "t1", {"inner": 5.0, "centre": 4.0, "outer": 3.0},
          raw={"inner": 5.0, "centre": 4.0, "outer": 3.0})
    g = tmp_path / "g.csv"
    _gauge(g, [("t1", "inner", 6.5), ("t1", "centre", 5.5), ("t1", "outer", 4.5)])
    cal = tmp_path / "cal.json"
    assert eval_l3.main(["--pred", str(pred), "--gauge", str(g), "--fit", "--out", str(cal)]) == 1
    assert "calibration offset out of bounds" in capsys.readouterr().err and not cal.exists()
