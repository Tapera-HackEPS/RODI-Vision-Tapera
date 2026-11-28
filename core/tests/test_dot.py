from datetime import date

import pytest

from rodi_core.tyre.dot import decode_dot

T = date(2026, 11, 28)


def test_3423():
    d, w = decode_dot("DOT EX2J ABCD 3423", T)
    assert (d.week, d.year, d.date_code, d.manufactured_on) == (34, 2023, "3423", date(2023, 8, 21))
    assert d.age_years == 3.3 and w == []
    assert d.plant_code == "EX"


@pytest.mark.parametrize("bad", ["DOT XXXX 0023", "DOT XXXX 5423", "DOT XXXX 0128"])
def test_invalid_week_or_future(bad):
    d, w = decode_dot(bad, T)
    assert d is None or d.week is None
    assert w


def test_legacy_3_digit():
    d, w = decode_dot("DOT XXXX 349", T)
    assert d is None or d.year is None
    assert any("pre-2000" in x for x in w)


def test_no_dot():
    assert decode_dot("205/55 R16 91V", T) == (None, [])


def test_size_digits_not_taken_as_dot():
    assert decode_dot("DOT XXXX 205/55 R16 91V 3423", T)[0].date_code == "3423"


def test_no_dot_keyword_valid_group():
    d, w = decode_dot("205/55 R16 91V 3423", T)
    assert d.date_code == "3423" and w == []


def test_week_53_nonexistent_year():
    d, w = decode_dot("DOT XXXX 5323", T)  # 2023 has 52 ISO weeks
    assert (d is None or d.week is None) and w


@pytest.mark.parametrize("text", [
    "DOT EX2J ABCD 3423 MAX LOAD 615 KG 1356 LBS",
    "DOT EX2J 3423 MAX PRESS 2.5 BAR 2023",
])
def test_picks_last_valid_group(text):
    d, w = decode_dot(text, T)
    assert (d.week, d.year, d.date_code) == (34, 2023, "3423") and w == []


def test_commercial_size_not_legacy_dot():
    d, w = decode_dot("DOT XXXX 205/65 R16C 107/105T", T)
    assert d is None and w == []
