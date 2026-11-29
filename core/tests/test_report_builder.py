import re
from datetime import date

from rodi_core.contract.v1 import SizeInfo
from rodi_core.damage import ZONES
from rodi_core.report import (DamageInput, InspectionInfo, TyreInput, build_report, car_diagram_svg,
                              render_intake, render_report)
from rodi_core.rules import TyreState

T = date(2026, 11, 28)
INSP = InspectionInfo(plate="6494 MGP", date=T, make_model="Toyota Corolla Touring Sports", colour="Blanco")
SIZE = SizeInfo(width_mm=205, aspect_ratio_pct=55, rim_diameter_in=16, load_kg=615, speed_kmh=240,
                normalized="205/55 R16 91V")


def tyre(pos, mm, borrowed=()):
    d = {"inner": mm, "centre": mm, "outer": mm}
    return TyreInput(state=TyreState(position=pos, depth_mm=d, age_years=3.3, size_normalized=SIZE.normalized,
                                     borrowed_zones=list(borrowed)),
                     size=SIZE, dot_code="3423")


def damage(zone, type_="scratch", status="confirmed", note=None, **kw):
    return DamageInput(zone=zone, type=type_, status=status, location_note=note, **kw)


ELISENDA = [
    damage("rear_bumper", "dent", note="esquina derecha", description="Golpe bajo el piloto derecho."),
    damage("rear_bumper", "crack", note="borde inferior derecho"),
    damage("right_rear_quarter", "dent"),
    damage("tailgate", "scratch", "pending", note="a la izquierda del logotipo", confidence="media"),
    damage("front_right_wheel", "wheel_damage", "pending", video_t0=44, video_t1=52),
]


def test_svg_has_every_zone():
    svg = car_diagram_svg()
    for z in ZONES:
        assert f'id="{z}"' in svg, z


def test_report_has_lights_and_recommendation():
    m = build_report(INSP, [tyre("RL", 2.5), tyre("RR", 2.8), tyre("FL", 6), tyre("FR", 6)], [], T)
    html = render_report(m)
    assert "REPLACE_AXLE_REAR" in {r.code for r in m.recommendations}
    assert "Sustituir" in html
    assert "205 mm de ancho, perfil 55 %" in html


def test_tyre_without_data_renders_sin_datos():
    m = build_report(INSP, [TyreInput(state=TyreState(position="FL"))], [], T)
    assert "Sin datos" in render_report(m)


def test_missing_tyres_are_filled_in_order():
    m = build_report(INSP, [tyre("RR", 5)], [], T)
    assert [t.position for t in m.tyres] == ["FL", "FR", "RL", "RR"]
    assert m.tyres[0].light is None


def test_borrowed_zone_marked_and_capped():
    m = build_report(INSP, [tyre("FL", 6, borrowed=["outer"])], [], T)
    fl = m.tyres[0]
    assert fl.light == "PLAN" and fl.borrowed == ["outer"]
    assert "estimado" in render_report(m)


def test_damage_zone_highlighted_in_svg():
    m = build_report(INSP, [], [damage("front_bumper")], T)
    assert 'id="front_bumper" class="dmg confirmed' in render_report(m)


def test_pdf_layout_statuses_and_summary():
    m = build_report(INSP, [], ELISENDA, T)
    html = render_report(m)
    summary = html.split('id="resumen"')[1].split("</section>")[0]
    assert summary.count(">Confirmado<") == 3
    assert summary.count(">Pendiente de verificar<") == 2
    assert "Se han detectado 5 desperfectos" in html
    assert "Paragolpes trasero, esquina derecha" in html
    for section in ("Resumen", "Neumáticos", "Detalle de los desperfectos", "Conformidad del cliente"):
        assert section in html


def test_clean_groups_listed():
    m = build_report(INSP, [], ELISENDA, T)
    assert m.clean_groups == ["frontal", "capó", "lateral izquierdo", "techo", "lunas"]
    assert "Sin daños apreciables en: frontal, capó, lateral izquierdo, techo y lunas." in render_report(m)


def test_no_damage_sentence():
    m = build_report(INSP, [], [], T)
    assert "No se han detectado desperfectos" in render_report(m)


def test_html_escapes_user_text():
    m = build_report(InspectionInfo(plate="<script>x</script>", date=T), [], [damage("hood", note="<b>x</b>")], T)
    html = render_report(m)
    assert "<script>x</script>" not in html and "<b>x</b>" not in html


def test_intake_sheet_table():
    m = build_report(INSP, [tyre("FL", 2.0)], ELISENDA, T)
    html = render_intake(m)
    assert "Dónde se ve" in html and "0:44-0:52" in html
    assert re.search(r">\s*Media\s*<", html)


def test_damage_without_zoom_shows_only_the_overview():
    m = build_report(INSP, [], [damage("hood", overview_src="/api/media/a")], T)
    detail = render_report(m).split('id="detalle"')[1]
    assert "Sin ampliación" not in detail and "Izquierda" not in detail
    assert 'alt="Vista general 1"' in detail
