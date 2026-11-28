import pytest

from rodi_core.rules.recommendations import TyreState, recommend, tyre_verdict
from rodi_core.rules.traffic_light import traffic_light


@pytest.mark.parametrize(
    "mm,l",
    [(1.59, "ILLEGAL"), (1.6, "REPLACE"), (2.99, "REPLACE"), (3.0, "PLAN"),
     (3.99, "PLAN"), (4.0, "OK"), (8.0, "OK")],
)
def test_light(mm, l):
    assert traffic_light(mm) == l


def ts(p, i, c, o, age=2.0, size="205/55 R16 91V"):
    return TyreState(position=p, depth_mm={"inner": i, "centre": c, "outer": o},
                     age_years=age, size_normalized=size)


def codes(ts_):
    return {r.code for r in recommend(ts_)}


def test_rear_axle_replace():
    assert "REPLACE_AXLE_REAR" in codes(
        [ts("FL", 6, 6, 6), ts("FR", 6, 6, 6), ts("RL", 2.5, 2.6, 2.7), ts("RR", 5, 5, 5)])


def test_pair_diff():
    assert "REPLACE_PAIR_FRONT" in codes(
        [ts("FL", 7, 7, 7), ts("FR", 4.5, 4.5, 4.5), ts("RL", 6, 6, 6), ts("RR", 6, 6, 6)])


def test_alignment():
    assert "CHECK_ALIGNMENT" in codes([ts("FL", 3.5, 5, 5.2)])


def test_pressure():
    assert "CHECK_PRESSURE_OVER" in codes([ts("FL", 6, 4.5, 6)])
    assert "CHECK_PRESSURE_UNDER" in codes([ts("FL", 4.5, 6, 4.5)])


def test_age():
    assert "REPLACE_AGE" in codes([ts("FL", 6, 6, 6, age=10.5)])
    assert "INSPECT_AGE" in codes([ts("FL", 6, 6, 6, age=7)])


def test_size_mismatch():
    assert "SIZE_MISMATCH_FRONT" in codes(
        [ts("FL", 6, 6, 6), ts("FR", 6, 6, 6, size="195/65 R15 91H")])


def test_plan():
    assert "PLAN_REPLACEMENT" in codes([ts("FL", 3.5, 3.5, 3.5)])


def test_healthy_has_no_recommendations():
    assert recommend([ts(p, 6, 6, 6) for p in ("FL", "FR", "RL", "RR")]) == []


def test_missing_zone_uses_available():
    assert tyre_verdict(ts("FL", None, 5, None)).min_mm == 5


def test_verdict_no_depth():
    v = tyre_verdict(ts("FL", None, None, None))
    assert v.min_mm is None and v.light is None
