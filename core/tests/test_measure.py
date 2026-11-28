import json
import math

import numpy as np
import pytest

import synth
from rodi_core.contract.v1 import Calibration
from rodi_core.rules.traffic_light import traffic_light
from rodi_core.tread.calibrate import apply_calibration, fit_calibration, load_calibration
from rodi_core.tread.grooves import Groove
from rodi_core.tread.measure import fuse_zone, measure_tread
from rodi_core.tread.zones import assign_zones
from synth import homography_for, render_scene

NULLS = {"inner": None, "centre": None, "outer": None}


# --- brief tests -------------------------------------------------------------

def test_multishot_median_and_light():
    shots = [("a.jpg", render_scene([6.0, 5.0, 3.2], [100, 150, 200], H=homography_for(10, 5, 380))[0]),
             ("b.jpg", render_scene([6.0, 5.0, 3.2], [100, 150, 200], H=homography_for(-8, 8, 400))[0])]
    e = measure_tread(shots, Calibration(), orientation="inner_left")
    assert e.status == "ok" and abs(e.result.depth_mm["outer"] - 3.2) <= 0.1 and e.result.traffic_light == "PLAN"
    assert all(d.used for d in e.result.images)


def test_one_bad_shot_is_dropped_not_fatal():
    good = render_scene([6, 5, 4], [100, 150, 200])[0]
    bad = np.full_like(good, 127)
    e = measure_tread([("g.jpg", good), ("x.jpg", bad)], Calibration())
    assert e.status == "ok" and [d.reject_reason for d in e.result.images] == [None, "card_not_found"]


def test_all_bad_is_partial_with_nulls():
    e = measure_tread([("x.jpg", np.full((600, 800, 3), 127, np.uint8))], Calibration())
    assert e.status in ("partial", "failed") and e.result.depth_mm == NULLS


def test_unknown_orientation_warns():
    e = measure_tread([("g.jpg", render_scene([6, 5, 4], [100, 150, 200])[0])], Calibration())
    assert e.result.orientation == "unknown" and any("orientation" in w for w in e.warnings)


def test_calibration_applied():
    e = measure_tread([("g.jpg", render_scene([6, 5, 4], [100, 150, 200])[0])], Calibration(id="t", a=1.0, b=-0.5))
    assert abs(e.result.depth_mm["centre"] - 4.5) <= 0.1


def test_fit_offset_only_under_8_points():
    c, before, after = fit_calibration([5, 6, 7], [4.5, 5.5, 6.5])
    assert c.a == 1.0 and abs(c.b + 0.5) < 1e-6 and after < before


# --- zones -------------------------------------------------------------------

G = [Groove(100, 8, 6.0), Groove(150, 8, 5.0), Groove(200, 8, 3.2)]
SPAN = (51.6, 245.4)


def test_zones_inner_left_and_right():
    z, w = assign_zones(G, SPAN, "inner_left")
    assert z == {"inner": 6.0, "centre": 5.0, "outer": 3.2} and w == []
    z, _ = assign_zones(G, SPAN, "inner_right")
    assert z == {"inner": 3.2, "centre": 5.0, "outer": 6.0}


def test_zones_unknown_reports_left_as_inner_with_warning():
    z, w = assign_zones(G, SPAN, "unknown")
    assert z["inner"] == 6.0 and any("orientation unknown" in s for s in w)


def test_zones_deepest_in_third_and_nearest_fallback():
    z, w = assign_zones([Groove(80, 8, 4.0), Groove(100, 8, 6.0), Groove(200, 8, 3.0)], SPAN, "inner_left")
    assert z["inner"] == 6.0 and z["outer"] == 3.0
    assert z["centre"] in (6.0, 3.0) and any("centre" in s for s in w)


def test_zones_empty():
    z, _ = assign_zones([], (math.nan, math.nan), "inner_left")
    assert z == NULLS


# --- profile-level rejects (R17) ---------------------------------------------

def test_worn_tyre_is_no_grooves_found_not_ok():
    img = render_scene([0.5, 0.5, 0.5], [100, 150, 200])[0]
    e = measure_tread([("w.jpg", img)], Calibration(), orientation="inner_left")
    assert e.result.images[0].reject_reason == "no_grooves_found" and not e.result.images[0].used
    assert e.status == "failed" and e.result.depth_mm == NULLS and e.result.traffic_light is None
    assert e.engine == "fallback"


def test_single_groove_is_implausible():
    img = render_scene([5.0], [150])[0]
    e = measure_tread([("one.jpg", img)], Calibration(), orientation="inner_left")
    assert e.result.images[0].reject_reason == "implausible_profile" and e.status == "failed"


def test_tread_wider_than_roi_is_clipped(monkeypatch):
    monkeypatch.setattr(synth, "TREAD_X_MM", (42.0, 255.0))
    img = render_scene([6, 5, 4], [100, 150, 200])[0]
    e = measure_tread([("c.jpg", img)], Calibration(), orientation="inner_left")
    assert e.result.images[0].reject_reason == "tread_clipped" and e.result.depth_mm == NULLS


def test_unreadable_shot_is_rejected():
    good = render_scene([6, 5, 4], [100, 150, 200])[0]
    e = measure_tread([("bad.jpg", None), ("g.jpg", good)], Calibration(), orientation="inner_left")
    assert [d.reject_reason for d in e.result.images] == ["unreadable", None] and e.status == "ok"


# --- output details ----------------------------------------------------------

def test_diag_and_raw_depths():
    e = measure_tread([("g.jpg", render_scene([6, 5, 4], [100, 150, 200])[0])],
                      Calibration(id="t", a=1.0, b=-0.5), orientation="inner_left")
    d = e.result.images[0]
    assert d.used and abs(d.mm_per_px - 0.2) < 0.01 and d.marker_reproj_px < 0.5
    assert [abs(g - t) <= 0.1 for g, t in zip(d.grooves_mm, [5.5, 4.5, 3.5])] == [True] * 3
    assert all(round(g, 1) == g for g in d.grooves_mm)
    assert abs(e.result.raw_depth_mm["centre"] - 5.0) <= 0.1  # uncalibrated
    assert e.engine == "aruco-profile" and e.result.calibration.id == "t"


def test_confidence_and_spread_finite_and_bounded():
    shots = [(f"{k}.jpg", render_scene([6, 5, 3.2], [100, 150, 200], H=homography_for(y, p, 390), seed=k)[0])
             for k, (y, p) in enumerate([(10, 5), (-8, 8), (0, -6)])]
    e = measure_tread(shots, Calibration(), orientation="inner_left")
    r = e.result
    assert set(r.per_zone_confidence) == {"inner", "centre", "outer"}
    for z in ("inner", "centre", "outer"):
        assert 0.0 <= r.per_zone_confidence[z] <= 1.0 and math.isfinite(r.per_zone_spread_mm[z])
    assert r.per_zone_confidence["centre"] > 0.8 and 0.0 <= e.confidence <= 1.0
    json.loads(e.model_dump_json())  # no NaN/inf serialised


def test_single_shot_confidence_below_three_shots():
    img = render_scene([6, 5, 4], [100, 150, 200])[0]
    one = measure_tread([("a.jpg", img)], Calibration(), orientation="inner_left")
    three = measure_tread([("a.jpg", img), ("b.jpg", img), ("c.jpg", img)], Calibration(), orientation="inner_left")
    assert one.confidence < three.confidence


def test_fuse_zone_drops_outlier():
    v, spread, kept = fuse_zone([4.0, 4.1, 6.0])
    assert abs(v - 4.05) < 1e-9 and kept == [0, 1] and abs(spread - 0.05) < 1e-9


def test_fuse_zone_two_far_apart_keeps_both():
    v, _, kept = fuse_zone([3.0, 5.0])
    assert v == 4.0 and kept == [0, 1]


def test_bad_orientation_rejected():
    with pytest.raises(ValueError):
        measure_tread([], Calibration(), orientation="sideways")


# --- calibration -------------------------------------------------------------

def test_fit_affine_with_8_or_more_points():
    raw = [2, 3, 4, 5, 6, 7, 8, 9]
    gauge = [1.1 * r - 0.3 for r in raw]
    c, before, after = fit_calibration(raw, gauge)
    assert abs(c.a - 1.1) < 1e-6 and abs(c.b + 0.3) < 1e-6 and after < 1e-6 < before


def test_apply_calibration_clamps_at_zero():
    assert apply_calibration(0.2, Calibration(a=1.0, b=-0.5)) == 0.0


def test_load_calibration(tmp_path):
    assert load_calibration(None) == Calibration()
    p = tmp_path / "c.json"
    p.write_text('{"id": "x", "a": 1.05, "b": -0.2}')
    assert load_calibration(p) == Calibration(id="x", a=1.05, b=-0.2)
    with pytest.raises(ValueError, match="not found"):
        load_calibration(tmp_path / "missing.json")
    p.write_text("{nope")
    with pytest.raises(ValueError, match="invalid calibration"):
        load_calibration(p)
    p.write_text('{"id": "x", "a": -1, "b": 0}')
    with pytest.raises(ValueError, match="invalid calibration"):
        load_calibration(p)


# --- traffic light hardening -------------------------------------------------

@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_traffic_light_rejects_non_finite(bad):
    with pytest.raises(ValueError):
        traffic_light(bad)


# --- fix round 1: safe calibration bounds (R20) ------------------------------

def test_fit_narrow_range_stays_offset_only():
    raw = [6.0, 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 6.7]
    noise = [0.3, -0.3, 0.2, -0.2, 0.3, -0.3, 0.1, -0.1]
    gauge = [r - 0.4 + e for r, e in zip(raw, noise)]
    c, _, _ = fit_calibration(raw, gauge)
    assert c.a == 1.0 and c.id.startswith("fit-offset")
    assert traffic_light(apply_calibration(2.0, c)) in ("ILLEGAL", "REPLACE")


def test_fit_wide_range_recovers_slope():
    raw = [1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.0, 3.0, 6.0]
    noise = [0.02, -0.02, 0.01, -0.01, 0.02, -0.02, 0.01, -0.01, 0.0, 0.0]
    gauge = [1.1 * r - 0.3 + e for r, e in zip(raw, noise)]
    c, before, after = fit_calibration(raw, gauge)
    assert abs(c.a - 1.1) < 0.02 and c.id.startswith("fit-affine") and after < before


def test_fit_all_gauge_equal_is_offset_only():
    raw = [2, 3, 4, 5, 6, 7, 8, 9]
    c, _, _ = fit_calibration(raw, [5.0] * 8)
    assert c.a == 1.0 and c.id == "fit-offset-n8"


def test_load_calibration_rejects_out_of_bounds_slope(tmp_path):
    p = tmp_path / "c.json"
    p.write_text('{"id": "bad", "a": 0.095, "b": 5.745}')
    with pytest.raises(ValueError, match="invalid calibration"):
        load_calibration(p)
    p.write_text('{"id": "bad", "a": 1.3, "b": 0}')
    with pytest.raises(ValueError, match="invalid calibration"):
        load_calibration(p)


# --- fix round 1: borrowed zones at half confidence (R19) --------------------

def test_borrowed_zone_gets_half_confidence():
    img = render_scene([6.0, 4.0], [100, 200])[0]  # nothing in the centre third
    e = measure_tread([("a.jpg", img)], Calibration(), orientation="inner_left")
    c = e.result.per_zone_confidence
    assert e.status == "ok" and abs(c["centre"] - c["inner"] / 2) < 1e-3
    assert any("centre" in w for w in e.warnings)


def test_assign_zones_detail_reports_borrowed():
    from rodi_core.tread.zones import _assign_zones_detail

    vals, borrowed, _ = _assign_zones_detail([Groove(100, 8, 6.0), Groove(200, 8, 4.0)], SPAN, "inner_left")
    assert borrowed == {"centre"} and vals["inner"] == 6.0 and vals["outer"] == 4.0


# --- final review: borrowed zones never improve the verdict (R23, R24) ------

BORROW_WARN = "outer third: no groove detected — check by hand, possible wear below 0.8 mm"


def test_shoulder_wear_detail_borrows_outer():
    from rodi_core.tread.zones import _assign_zones_detail

    # outer groove is 0.7 mm: below MIN_DEPTH_MM, so it is never detected
    vals, borrowed, _ = _assign_zones_detail([Groove(100, 8, 6.0), Groove(150, 8, 6.1)], SPAN, "inner_left")
    assert borrowed == {"outer"} and vals["outer"] == 6.1


def test_shoulder_wear_is_not_ok():
    img = render_scene([6.0, 6.1, 0.7], [100, 150, 200])[0]
    e = measure_tread([("a.jpg", img)], Calibration(), orientation="inner_left")
    r = e.result
    assert r.borrowed_zones == ["outer"]
    assert r.depth_mm["outer"] is not None  # still graded
    assert r.traffic_light != "OK" and r.traffic_light == "PLAN"
    assert BORROW_WARN in e.warnings


def _fake_shots(monkeypatch, raw, substituted=frozenset()):
    from rodi_core.contract.v1 import ImageDiag
    from rodi_core.tread import measure

    def fake(name, img, calib, orientation):
        return measure._Shot(ImageDiag(file=name, used=True), dict(raw), set(substituted), 1.0, [])

    monkeypatch.setattr(measure, "_measure_shot", fake)


@pytest.mark.parametrize("raw, light, shown", [(2.96, "REPLACE", 3.0), (1.56, "ILLEGAL", 1.6), (3.96, "PLAN", 4.0)])
def test_light_from_unrounded_depth(monkeypatch, raw, light, shown):
    _fake_shots(monkeypatch, {"inner": 6.0, "centre": 5.0, "outer": raw})
    e = measure_tread([("a.jpg", None)], Calibration(), orientation="inner_left")
    assert e.result.traffic_light == light and e.result.min_mm == shown
    assert e.result.depth_mm["outer"] == shown and e.result.borrowed_zones == []


def test_light_from_unrounded_calibrated_depth(monkeypatch):
    _fake_shots(monkeypatch, {"inner": 6.0, "centre": 5.0, "outer": 3.26})
    e = measure_tread([("a.jpg", None)], Calibration(id="t", a=1.0, b=-0.3), orientation="inner_left")
    assert e.result.traffic_light == "REPLACE" and e.result.min_mm == 3.0


def test_borrowed_zone_excluded_from_light_and_caps_at_plan(monkeypatch):
    # the borrowed value is shallow, but it is a neighbour's groove: excluded;
    # the light is still capped at PLAN because the outer third is unknown.
    _fake_shots(monkeypatch, {"inner": 6.0, "centre": 5.0, "outer": 2.0}, {"outer"})
    e = measure_tread([("a.jpg", None)], Calibration(), orientation="inner_left")
    r = e.result
    assert r.borrowed_zones == ["outer"] and r.depth_mm["outer"] == 2.0
    assert r.traffic_light == "PLAN" and r.min_mm == 5.0
    assert BORROW_WARN in e.warnings


def test_borrowed_cap_never_improves_a_worse_light(monkeypatch):
    _fake_shots(monkeypatch, {"inner": 1.2, "centre": 5.0, "outer": 6.0}, {"outer"})
    e = measure_tread([("a.jpg", None)], Calibration(), orientation="inner_left")
    assert e.result.traffic_light == "ILLEGAL"


def test_zone_borrowed_in_only_some_shots_is_not_borrowed(monkeypatch):
    from rodi_core.contract.v1 import ImageDiag
    from rodi_core.tread import measure

    subs = iter([{"outer"}, set()])

    def fake(name, img, calib, orientation):
        return measure._Shot(ImageDiag(file=name, used=True), {"inner": 6.0, "centre": 5.0, "outer": 4.5},
                             next(subs), 1.0, [])

    monkeypatch.setattr(measure, "_measure_shot", fake)
    e = measure_tread([("a.jpg", None), ("b.jpg", None)], Calibration(), orientation="inner_left")
    assert e.result.borrowed_zones == [] and e.result.traffic_light == "OK"


# --- final review: bounded calibration offset ---------------------------------

def test_load_calibration_rejects_large_offset(tmp_path):
    p = tmp_path / "c.json"
    p.write_text('{"id": "bad", "a": 1.0, "b": 1.5}')
    with pytest.raises(ValueError, match="invalid calibration"):
        load_calibration(p)
    p.write_text('{"id": "bad", "a": 1.0, "b": -1.5}')
    with pytest.raises(ValueError, match="invalid calibration"):
        load_calibration(p)
    p.write_text('{"id": "ok", "a": 1.0, "b": -1.0}')
    assert load_calibration(p).b == -1.0


def test_fit_raises_on_out_of_bounds_offset():
    raw = [3.0, 4.0, 5.0, 6.0]
    with pytest.raises(ValueError, match="calibration offset out of bounds"):
        fit_calibration(raw, [r + 1.5 for r in raw])


def test_fit_raises_on_out_of_bounds_affine_offset():
    raw = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]
    with pytest.raises(ValueError, match="calibration offset out of bounds"):
        fit_calibration(raw, [1.2 * r - 1.6 for r in raw])
