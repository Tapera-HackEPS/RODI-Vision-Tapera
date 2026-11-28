from datetime import date

from rodi_core.tyre.decode import parse_sidewall_text

T = date(2026, 11, 28)


def test_full_ok():
    e = parse_sidewall_text("205/55 R16 91V XL M+S 3PMSF DOT EX2J ABCD 3423", T)
    assert e.status == "ok" and e.result.size.load_kg == 615 and e.result.dot.year == 2023
    assert e.result.flags.xl and e.result.flags.m_s and e.result.flags.three_pmsf
    assert e.confidence == 1.0 and e.level == 1 and e.engine == "regex" and e.element_id == ""


def test_size_only_partial():
    e = parse_sidewall_text("205/55 R16 91V", T)
    assert e.status == "partial" and e.result.dot is None and e.confidence == 0.5


def test_garbage_failed():
    e = parse_sidewall_text("lorem ipsum", T)
    assert e.status == "failed" and e.warnings and e.confidence == 0.0


def test_run_flat_flag_and_dot_only():
    e = parse_sidewall_text("RUNFLAT DOT EX2J ABCD 3423", T)
    assert e.status == "partial" and e.result.flags.run_flat and e.result.size is None


def test_invalid_dot_not_counted():
    e = parse_sidewall_text("205/55 R16 91V DOT XXXX 0023", T)
    assert e.status == "partial" and e.warnings


def test_serialises_alias():
    e = parse_sidewall_text("205/55 R16 91V 3PMSF", T)
    assert '"3pmsf": true' in e.model_dump_json(by_alias=True, indent=1)


def test_decode_with_noise_groups():
    e = parse_sidewall_text("225/45 ZR17 (94W) DOT EX2J 3423 MAX PRESS 2.5 BAR 2023", T)
    assert e.status == "ok" and e.result.dot.week == 34 and e.result.size.load_index == 94


def test_size_without_load_index_is_partial_even_with_dot():
    from datetime import date as _d
    from rodi_core.tyre.decode import parse_sidewall_text as _p
    e = _p("205/55 R16 DOT XX 3423", _d(2026, 11, 28))
    assert e.status == "partial" and e.result.size.normalized == "205/55 R16"
    assert "no load index or speed rating" in e.warnings
