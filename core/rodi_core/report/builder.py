"""Build the report model from validated data only, then render it with Jinja."""
from __future__ import annotations

import re
from datetime import date
from functools import lru_cache
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup
from pydantic import BaseModel, Field

from rodi_core.contract.v1 import SizeInfo, TrafficLight
from rodi_core.damage.zones import (CONFIDENCE_LABELS, SEVERITY_LABELS, STATUS_LABELS, TYPE_LABELS,
                                    ZONE_GROUPS, ZONE_LABELS)
from rodi_core.rules import Recommendation, TyreState, recommend, tyre_verdict

TEMPLATES = Path(__file__).parent / "templates"
POSITIONS = ("FL", "FR", "RL", "RR")
POSITION_ES = {"FL": "Delantera izquierda", "FR": "Delantera derecha",
               "RL": "Trasera izquierda", "RR": "Trasera derecha"}
WHEEL_ZONE = {"FL": "front_left_wheel", "FR": "front_right_wheel",
              "RL": "rear_left_wheel", "RR": "rear_right_wheel"}
LIGHT_ES = {"ILLEGAL": "Ilegal", "REPLACE": "Sustituir", "PLAN": "Planificar", "OK": "Correcto"}
ZONE3_ES = {"inner": "Interior", "centre": "Centro", "outer": "Exterior"}


class InspectionInfo(BaseModel):
    plate: str | None = None
    date: date
    make_model: str | None = None
    colour: str | None = None
    km: int | None = None
    order_no: str | None = None
    customer: str | None = None
    centre: str | None = None
    received_by: str | None = None  # receptionist who did the intake (signed-in name)


class TyreInput(BaseModel):
    state: TyreState
    size: SizeInfo | None = None
    dot_code: str | None = None


class DamageInput(BaseModel):
    zone: str
    type: str
    severity: str = "unknown"
    status: str = "confirmed"
    confidence: str | None = None
    location_note: str | None = None
    description: str | None = None
    video_t0: float | None = None
    video_t1: float | None = None
    overview_src: str | None = None
    zoom_src: str | None = None


class TyreReport(BaseModel):
    position: str
    label_es: str
    size_normalized: str | None
    size_human: str | None
    dot_code: str | None
    age_years: float | None
    depths: dict[str, float | None]
    borrowed: list[str]
    min_mm: float | None
    light: TrafficLight | None
    light_es: str | None


class DamageReport(BaseModel):
    n: int
    zone: str
    title: str
    type_es: str
    severity_es: str
    confidence_es: str | None
    status: str
    status_es: str
    description: str | None
    when: str | None
    overview_src: str | None
    zoom_src: str | None


class ReportModel(BaseModel):
    inspection: InspectionInfo
    today: date
    tyres: list[TyreReport]
    recommendations: list[Recommendation]
    damages: list[DamageReport]
    summary_es: str
    clean_groups: list[str]
    diagram_svg: str = Field(repr=False)


def size_human(s: SizeInfo | None) -> str | None:
    if s is None or s.width_mm is None:
        return None
    parts = [f"{s.width_mm} mm de ancho"]
    if s.aspect_ratio_pct is not None:
        parts.append(f"perfil {s.aspect_ratio_pct} %")
    if s.rim_diameter_in is not None:
        parts.append(f'llanta {s.rim_diameter_in}"')
    if s.load_kg is not None:
        parts.append(f"carga {s.load_kg} kg")
    if s.speed_kmh is not None:
        parts.append(f"hasta {s.speed_kmh} km/h")
    return ", ".join(parts)


def _clock(t: float) -> str:
    t = int(round(t))
    return f"{t // 60}:{t % 60:02d}"


def _when(d: DamageInput) -> str | None:
    if d.video_t0 is None:
        return None
    if d.video_t1 is None or round(d.video_t1) == round(d.video_t0):
        return _clock(d.video_t0)
    return f"{_clock(d.video_t0)}-{_clock(d.video_t1)}"


def _join_es(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " y " + items[-1]


@lru_cache(maxsize=1)
def car_diagram_svg() -> str:
    return (TEMPLATES / "car_diagram.svg").read_text(encoding="utf-8")


def paint_svg(classes: dict[str, str]) -> str:
    svg = car_diagram_svg()
    for zone, cls in classes.items():
        svg = re.sub(rf'id="{re.escape(zone)}"', f'id="{zone}" class="{cls}"', svg, count=1)
    return svg


def build_report(insp: InspectionInfo, tyres: list[TyreInput], damages: list[DamageInput],
                 today: date) -> ReportModel:
    by_pos = {t.state.position: t for t in tyres}
    full = [by_pos.get(p) or TyreInput(state=TyreState(position=p)) for p in POSITIONS]
    reports: list[TyreReport] = []
    for t in full:
        v = tyre_verdict(t.state)
        reports.append(TyreReport(
            position=t.state.position, label_es=POSITION_ES[t.state.position],
            size_normalized=t.state.size_normalized, size_human=size_human(t.size),
            dot_code=t.dot_code, age_years=t.state.age_years,
            depths={z: t.state.depth_mm.get(z) for z in ZONE3_ES},
            borrowed=list(t.state.borrowed_zones), min_mm=v.min_mm, light=v.light,
            light_es=LIGHT_ES.get(v.light) if v.light else None,
        ))
    recs = recommend([t.state for t in full])

    dmg: list[DamageReport] = []
    for n, d in enumerate(damages, start=1):
        zone_es = ZONE_LABELS.get(d.zone, d.zone)
        dmg.append(DamageReport(
            n=n, zone=d.zone, title=f"{zone_es}, {d.location_note}" if d.location_note else zone_es,
            type_es=TYPE_LABELS.get(d.type, d.type), severity_es=SEVERITY_LABELS.get(d.severity, d.severity),
            confidence_es=CONFIDENCE_LABELS.get(d.confidence) if d.confidence else None,
            status=d.status, status_es=STATUS_LABELS.get(d.status, d.status),
            description=d.description, when=_when(d), overview_src=d.overview_src, zoom_src=d.zoom_src,
        ))

    damaged = {d.zone for d in damages}
    clean = [g for g, zs in ZONE_GROUPS.items() if not damaged.intersection(zs)]
    if damages:
        n = len(damages)
        summary = f"Se han detectado {n} desperfecto{'s' if n != 1 else ''} en el exterior del vehículo."
        if any(d.status == "pending" for d in damages):
            summary += " Los puntos marcados como pendiente de verificar se revisarán junto al cliente antes de firmar."
    else:
        summary = "No se han detectado desperfectos en el exterior del vehículo."

    classes: dict[str, str] = {}
    for d in damages:
        prev = classes.get(d.zone)
        classes[d.zone] = "dmg confirmed" if d.status == "confirmed" or prev == "dmg confirmed" else "dmg pending"
    for t in reports:
        if t.light:
            wz = WHEEL_ZONE[t.position]
            classes[wz] = f"{classes[wz]} light-{t.light}" if wz in classes else f"light-{t.light}"

    return ReportModel(inspection=insp, today=today, tyres=reports, recommendations=recs, damages=dmg,
                       summary_es=summary, clean_groups=clean, diagram_svg=paint_svg(classes))


@lru_cache(maxsize=1)
def _env() -> Environment:
    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html", "j2"]))
    env.filters["mm"] = lambda v: "—" if v is None else f"{v:.1f} mm"
    env.filters["join_es"] = _join_es
    return env


def _render(name: str, m: ReportModel) -> str:
    return _env().get_template(name).render(m=m, svg=Markup(m.diagram_svg), zone3=ZONE3_ES)


def render_report(m: ReportModel) -> str:
    return _render("report.html.j2", m)


def render_intake(m: ReportModel) -> str:
    return _render("intake_sheet.html.j2", m)
