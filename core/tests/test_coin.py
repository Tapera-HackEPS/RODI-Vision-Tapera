import pytest

from coin_synth import coin_scene, rubber_only
from rodi_core.contract.v1 import Calibration
from rodi_core.tread.coin import measure_coin_shot, measure_tread_coin


@pytest.mark.parametrize("depth", [1.2, 2.8, 4.1, 6.0, 8.5, 10.0])
@pytest.mark.parametrize("tilt", [0, 9, -14])
def test_depth_recovered(depth, tilt):
    shot = measure_coin_shot(coin_scene(depth, tilt_deg=tilt, seed=int(depth * 10) + abs(tilt)))
    assert shot.reject_reason is None, shot.reject_reason
    assert shot.depth_mm == pytest.approx(depth, abs=0.1)


@pytest.mark.parametrize("depth", [2.0, 4.5, 7.5])
@pytest.mark.parametrize("tilt", [0, -8])
def test_depth_recovered_with_real_coin_colours(depth, tilt):
    # pale ring, darker centre, light-grey rib top, beige background (as in real photos)
    shot = measure_coin_shot(coin_scene(depth, tilt_deg=tilt, realistic=True, seed=int(depth * 10)))
    assert shot.reject_reason is None, shot.reject_reason
    assert shot.depth_mm == pytest.approx(depth, abs=0.15)


@pytest.mark.parametrize("rotate", [1, 2, 3])
def test_any_phone_orientation(rotate):
    shot = measure_coin_shot(coin_scene(5.0, realistic=True, rotate=rotate))
    assert shot.reject_reason is None, shot.reject_reason
    assert shot.depth_mm == pytest.approx(5.0, abs=0.15)


def test_scale_independent_of_distance():
    near = measure_coin_shot(coin_scene(5.0, r_px=330, size=(1100, 1100), centre=(550, 520)))
    far = measure_coin_shot(coin_scene(5.0, r_px=140))
    assert near.depth_mm == pytest.approx(5.0, abs=0.1) and far.depth_mm == pytest.approx(5.0, abs=0.12)
    assert near.mm_per_px < far.mm_per_px


def test_no_coin():
    assert measure_coin_shot(rubber_only()).reject_reason == "coin_not_found"


def test_coin_too_small():
    assert measure_coin_shot(coin_scene(5.0, r_px=70)).reject_reason == "coin_too_small"


def test_coin_seen_at_an_angle():
    assert measure_coin_shot(coin_scene(5.0, aspect=0.85)).reject_reason == "coin_tilted"


def test_coin_not_in_groove():
    # nothing hides the coin: no tread line across it
    assert measure_coin_shot(coin_scene(0.0)).reject_reason == "coin_not_in_groove"


def test_unreadable():
    assert measure_coin_shot(None).reject_reason == "unreadable"


def _shots(depths):
    return [(f"t_{z}.jpg", coin_scene(d, seed=i), z) for i, (z, d) in enumerate(zip(("inner", "centre", "outer"), depths))]


def test_tyre_envelope_three_zones():
    env = measure_tread_coin(_shots([3.4, 5.1, 4.6]), Calibration(), element_id="FL")
    assert env.status == "ok" and env.engine == "coin-1eur" and env.element_id == "FL"
    r = env.result
    assert r.depth_mm == pytest.approx({"inner": 3.4, "centre": 5.1, "outer": 4.6}, abs=0.1)
    assert r.traffic_light == "PLAN" and r.min_mm == pytest.approx(3.4, abs=0.1)
    assert all(i.used for i in r.images) and env.confidence > 0.5


def test_bad_shot_gives_partial_with_reason():
    shots = _shots([3.4, 5.1, 4.6])
    shots[2] = ("t_outer.jpg", rubber_only(), "outer")
    env = measure_tread_coin(shots, Calibration())
    assert env.status == "partial" and env.result.depth_mm["outer"] is None
    assert env.result.images[2].reject_reason == "coin_not_found"


def test_all_bad_is_failed():
    env = measure_tread_coin([("x.jpg", rubber_only(), "centre")], Calibration())
    assert env.status == "failed" and env.result.images[0].reject_reason == "coin_not_found"


def test_calibration_applied_and_raw_kept():
    env = measure_tread_coin(_shots([4.0, 4.0, 4.0]), Calibration(id="c1", a=1.0, b=-0.5))
    assert env.result.depth_mm["centre"] == pytest.approx(3.5, abs=0.1)
    assert env.result.raw_depth_mm["centre"] == pytest.approx(4.0, abs=0.1)


def test_unknown_zone_rejected():
    with pytest.raises(ValueError):
        measure_tread_coin([("x.jpg", coin_scene(4.0), "middle")], Calibration())
