import pytest

from rodi_core.tyre.tables import LOAD_INDEX_KG, load_kg, speed_kmh


@pytest.mark.parametrize("li,kg", [(60, 250), (82, 475), (91, 615), (94, 670), (100, 800), (110, 1060), (126, 1700)])
def test_load_index(li, kg):
    assert load_kg(li) == kg


@pytest.mark.parametrize("sr,kmh", [("L", 120), ("N", 140), ("Q", 160), ("S", 180), ("T", 190), ("H", 210), ("V", 240), ("W", 270), ("Y", 300)])
def test_speed(sr, kmh):
    assert speed_kmh(sr) == kmh


def test_unknown():
    assert load_kg(999) is None and speed_kmh("X") is None


def test_table_complete_and_monotonic():
    assert sorted(LOAD_INDEX_KG) == list(range(60, 127))
    vals = [LOAD_INDEX_KG[i] for i in range(60, 127)]
    assert vals == sorted(vals)


def test_speed_lowercase():
    assert speed_kmh("v") == 240
