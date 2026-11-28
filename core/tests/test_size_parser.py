import pytest

from rodi_core.tyre.size_parser import is_plausible, normalize_ocr_text, parse_size


@pytest.mark.parametrize("text,norm", [
    ("205/55 R16 91V", "205/55 R16 91V"),
    ("205/55R16 91V", "205/55 R16 91V"),
    ("2O5/55 R16 9IV", "205/55 R16 91V"),
    ("225/45 ZR17 94W XL", "225/45 ZR17 94W"),
    ("195/65r15 91h", "195/65 R15 91H"),
    ("DOT XXXX 205/55 R16 91V 3423", "205/55 R16 91V"),
    ("195/65 R15 91S", "195/65 R15 91S"),
    ("195/65R15 91S", "195/65 R15 91S"),
    ("195/65 R15 91L", "195/65 R15 91L"),
    ("225/45ZR17 94W", "225/45 ZR17 94W"),
    ("225 / 45 ZR 17 94 W", "225/45 ZR17 94W"),
    ("2O5/55 R16 91V", "205/55 R16 91V"),
    ("205/55 R16 9lV", "205/55 R16 91V"),
    ("205/5S R16 91V", "205/55 R16 91V"),
    ("2O5/55 R16 9IS", "205/55 R16 91S"),
    ("215/6O R17 96H", "215/60 R17 96H"),
    ("2I5/65 R16 98T", "215/65 R16 98T"),
    ("185/65 R15 88T", "185/65 R15 88T"),
    ("265/70 R16 112/109S", "265/70 R16 112S"),
    ("245/40 R18 97Y XL", "245/40 R18 97Y"),
    ("sidewall: 205/55 R16 91V M+S", "205/55 R16 91V"),
    ("215/55 R17 94W", "215/55 R17 94W"),
    ("175/65 R14 82T", "175/65 R14 82T"),
    ("235/35 ZR19 91Y", "235/35 ZR19 91Y"),
    ("225/45 ZR17 (94W)", "225/45 ZR17 94W"),
    ("225/45 ZR17 (94S)", "225/45 ZR17 94S"),
    ("205/65 R16C 107/105T", "205/65 R16 107T"),
    ("205/65R16 C 107/105T", "205/65 R16 107T"),
    ("225/75 R16LT 115/112S", "225/75 R16 115S"),
])
def test_parse_size(text, norm):
    assert parse_size(text).normalized == norm


def test_fields():
    s = parse_size("205/55 R16 91V")
    assert (s.width_mm, s.aspect_ratio_pct, s.construction, s.rim_diameter_in, s.load_index,
            s.load_kg, s.speed_rating, s.speed_kmh) == (205, 55, "R", 16, 91, 615, "V", 240)


def test_speed_s_kept():
    s = parse_size("195/65 R15 91S")
    assert s.speed_rating == "S" and s.speed_kmh == 180


@pytest.mark.parametrize("bad", [
    "203/55 R16 91V", "205/57 R16 91V", "205/55 R40 91V", "hello", "",
    "205/55 R16 91X", "205/55 R16 20V", "105/55 R16 91V", "205/90 R16 91V",
])
def test_implausible_rejected(bad):
    assert parse_size(bad) is None


def test_normalize_keeps_construction_and_speed():
    assert normalize_ocr_text("225/45ZR17 94W") == "225/45ZR17 94W"
    assert normalize_ocr_text("195/65 R15 91S") == "195/65 R15 91S"
    assert normalize_ocr_text("2o5/55 r16 9iv") == "205/55 R16 91V"


def test_is_plausible():
    assert is_plausible(parse_size("205/55 R16 91V"))


@pytest.mark.parametrize("text", ["205/55R16", "205/55 R16", "205155R16", "MICHELIN 205/55R16 TUBELESS"])
def test_size_without_service_description_is_partial(text):
    # The load index and speed rating are often printed away from the size, out of the photo.
    s = parse_size(text)
    assert (s.width_mm, s.aspect_ratio_pct, s.rim_diameter_in, s.load_index, s.speed_rating) == (205, 55, 16, None, None)
    assert s.normalized == "205/55 R16"


def test_full_size_with_slash_read_as_one():
    assert parse_size("205155R16 91V").normalized == "205/55 R16 91V"


def test_partial_size_still_checks_plausibility():
    assert parse_size("203/55R16") is None and parse_size("205/57R16") is None
