"""Per-tyre verdicts and per-vehicle recommendations from deterministic rules."""
from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, Field

from rodi_core.contract.v1 import TrafficLight, Zone
from rodi_core.rules.traffic_light import traffic_light

Position = Literal["FL", "FR", "RL", "RR"]

PAIR_DIFF_MM = 2.0
ALIGNMENT_DIFF_MM = 1.0
PRESSURE_DIFF_MM = 1.0
INSPECT_AGE_YEARS = 6.0
REPLACE_AGE_YEARS = 10.0

AXLES: dict[str, tuple[Position, Position]] = {"FRONT": ("FL", "FR"), "REAR": ("RL", "RR")}


class TyreState(BaseModel):
    position: Position
    depth_mm: dict[Zone, float | None] = Field(default_factory=dict)
    age_years: float | None = None
    size_normalized: str | None = None
    # Zones whose value is a neighbour's groove (L3 R23): ignored for min/edges,
    # and the light is capped at PLAN because the zone was not really measured.
    borrowed_zones: list[Zone] = Field(default_factory=list)


class TyreVerdict(BaseModel):
    position: Position
    min_mm: float | None
    light: TrafficLight | None
    reasons: list[str] = Field(default_factory=list)


class Recommendation(BaseModel):
    code: str
    positions: list[Position]
    text_es: str
    text_ca: str


TEXTS: dict[str, tuple[str, str]] = {
    "REPLACE_AXLE_FRONT": (
        "Sustituir los neumáticos del eje delantero.",
        "Substituir els pneumatics de l'eix davanter.",
    ),
    "REPLACE_AXLE_REAR": (
        "Sustituir los neumáticos del eje trasero.",
        "Substituir els pneumatics de l'eix posterior.",
    ),
    "REPLACE_PAIR_FRONT": (
        "Los neumáticos delanteros difieren mucho en desgaste: conviene cambiar el par.",
        "Els pneumatics davanters difereixen molt en desgast: convé canviar el parell.",
    ),
    "REPLACE_PAIR_REAR": (
        "Los neumáticos traseros difieren mucho en desgaste: conviene cambiar el par.",
        "Els pneumatics posteriors difereixen molt en desgast: convé canviar el parell.",
    ),
    "PLAN_REPLACEMENT": (
        "Planificar el cambio de neumáticos en los próximos meses.",
        "Planificar el canvi de pneumatics en els propers mesos.",
    ),
    "CHECK_ALIGNMENT": (
        "Desgaste desigual entre interior y exterior: revisar la alineación.",
        "Desgast desigual entre interior i exterior: revisar l'alineació.",
    ),
    "CHECK_PRESSURE_OVER": (
        "Desgaste central: posible exceso de presión, revisar la presión.",
        "Desgast central: possible excés de pressió, revisar la pressió.",
    ),
    "CHECK_PRESSURE_UNDER": (
        "Desgaste en los bordes: posible falta de presión, revisar la presión.",
        "Desgast a les vores: possible manca de pressió, revisar la pressió.",
    ),
    "INSPECT_AGE": (
        "El neumático tiene más de 6 años: revisar su estado.",
        "El pneumàtic té més de 6 anys: revisar-ne l'estat.",
    ),
    "REPLACE_AGE": (
        "El neumático tiene más de 10 años: sustituirlo por antigüedad.",
        "El pneumàtic té més de 10 anys: substituir-lo per antiguitat.",
    ),
    "SIZE_MISMATCH_FRONT": (
        "Las medidas de los neumáticos delanteros no coinciden.",
        "Les mides dels pneumatics davanters no coincideixen.",
    ),
    "SIZE_MISMATCH_REAR": (
        "Las medidas de los neumáticos traseros no coinciden.",
        "Les mides dels pneumatics posteriors no coincideixen.",
    ),
}


def _depths(t: TyreState) -> list[float]:
    return [v for z, v in t.depth_mm.items()
            if z not in t.borrowed_zones and v is not None and math.isfinite(v)]


def tyre_verdict(t: TyreState) -> TyreVerdict:
    ds = _depths(t)
    if not ds:
        return TyreVerdict(position=t.position, min_mm=None, light=None,
                           reasons=["no depth measured"])
    m = min(ds)
    light = traffic_light(m)
    reasons = [f"min depth {m:.1f} mm -> {light}"]
    missing = [z for z in ("inner", "centre", "outer")
               if z not in t.borrowed_zones and (t.depth_mm.get(z) is None or not math.isfinite(t.depth_mm[z]))]
    unmeasured = list(t.borrowed_zones) + missing
    if unmeasured and light == "OK":
        light = "PLAN"
        reasons.append(f"zones not measured ({', '.join(unmeasured)}) -> capped at PLAN")
    return TyreVerdict(position=t.position, min_mm=m, light=light, reasons=reasons)


def _rec(code: str, positions: list[Position]) -> Recommendation:
    es, ca = TEXTS[code]
    return Recommendation(code=code, positions=positions, text_es=es, text_ca=ca)


def recommend(tyres: list[TyreState]) -> list[Recommendation]:
    by_pos = {t.position: t for t in tyres}
    verdicts = {t.position: tyre_verdict(t) for t in tyres}
    out: list[Recommendation] = []

    for axle, members in AXLES.items():
        present = [p for p in members if p in by_pos]
        bad = [p for p in present if verdicts[p].light in ("ILLEGAL", "REPLACE")]
        if bad:
            out.append(_rec(f"REPLACE_AXLE_{axle}", present))
        elif len(present) == 2:
            a, b = (verdicts[p].min_mm for p in present)
            if a is not None and b is not None and abs(a - b) > PAIR_DIFF_MM:
                out.append(_rec(f"REPLACE_PAIR_{axle}", present))
        if len(present) == 2:
            sa, sb = (by_pos[p].size_normalized for p in present)
            if sa and sb and sa != sb:
                out.append(_rec(f"SIZE_MISMATCH_{axle}", present))

    def collect(code: str, pred) -> None:
        ps = [t.position for t in tyres if pred(t)]
        if ps:
            out.append(_rec(code, ps))

    collect("PLAN_REPLACEMENT", lambda t: verdicts[t.position].light == "PLAN")

    def edges(t: TyreState) -> tuple[float, float, float] | None:
        if t.borrowed_zones:
            return None
        i, c, o = (t.depth_mm.get(z) for z in ("inner", "centre", "outer"))
        return None if i is None or c is None or o is None else (i, c, o)

    def misaligned(t: TyreState) -> bool:
        e = edges(t)
        return e is not None and abs(e[0] - e[2]) > ALIGNMENT_DIFF_MM

    def over(t: TyreState) -> bool:
        e = edges(t)
        return e is not None and e[1] < min(e[0], e[2]) - PRESSURE_DIFF_MM

    def under(t: TyreState) -> bool:
        e = edges(t)
        return e is not None and max(e[0], e[2]) < e[1] - PRESSURE_DIFF_MM

    collect("CHECK_ALIGNMENT", misaligned)
    collect("CHECK_PRESSURE_OVER", over)
    collect("CHECK_PRESSURE_UNDER", under)
    collect("REPLACE_AGE", lambda t: t.age_years is not None and t.age_years > REPLACE_AGE_YEARS)
    collect(
        "INSPECT_AGE",
        lambda t: t.age_years is not None
        and INSPECT_AGE_YEARS < t.age_years <= REPLACE_AGE_YEARS,
    )
    return out
