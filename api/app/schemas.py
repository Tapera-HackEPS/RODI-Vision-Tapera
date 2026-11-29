"""API payloads. Envelopes are passed through untouched from rodi_core."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field
from rodi_core.contract.v1 import Envelope, L2Result, L3Result, SizeInfo, TrafficLight
from rodi_core.rules import TyreState, tyre_verdict

from app.models import Damage, Inspection, Tyre

ZONES3 = ("inner", "centre", "outer")


class TyreOut(BaseModel):
    position: str
    size_normalized: str | None
    size: SizeInfo | None
    dot_code: str | None
    age_years: float | None
    depth_inner: float | None
    depth_centre: float | None
    depth_outer: float | None
    borrowed_zones: list[str]
    source_size: str | None
    source_depth: str | None
    min_mm: float | None
    light: TrafficLight | None
    l2: Envelope[L2Result] | None
    l3: Envelope[L3Result] | None


class DamageOut(BaseModel):
    id: str
    zone: str
    location_note: str | None
    type: str
    severity: str
    confidence: str | None
    status: str
    source: str
    description: str | None
    video_t0: float | None
    video_t1: float | None
    overview_media_id: str | None
    zoom_media_id: str | None


class InspectionOut(BaseModel):
    id: str
    plate: str | None
    phase: str
    parent_id: str | None
    created_at: datetime
    status: str
    created_by_name: str | None = None
    video_ai: str | None = None
    video_ai_note: str | None = None
    make_model: str | None
    colour: str | None
    km: int | None
    order_no: str | None
    customer: str | None
    centre: str | None
    tyres: list[TyreOut] = Field(default_factory=list)
    damages: list[DamageOut] = Field(default_factory=list)


def tyre_state(t: Tyre) -> TyreState:
    return TyreState(
        position=t.position,
        depth_mm={z: getattr(t, f"depth_{z}") for z in ZONES3},
        age_years=t.age_years,
        size_normalized=t.size_normalized,
        borrowed_zones=[z for z in t.borrowed_zones.split(",") if z],
    )


def tyre_out(t: Tyre) -> TyreOut:
    v = tyre_verdict(tyre_state(t))
    return TyreOut(
        position=t.position, size_normalized=t.size_normalized,
        size=SizeInfo.model_validate_json(t.size_json) if t.size_json else None,
        dot_code=t.dot_code, age_years=t.age_years,
        depth_inner=t.depth_inner, depth_centre=t.depth_centre, depth_outer=t.depth_outer,
        borrowed_zones=[z for z in t.borrowed_zones.split(",") if z],
        source_size=t.source_size, source_depth=t.source_depth,
        min_mm=v.min_mm, light=v.light,
        l2=Envelope[L2Result].model_validate_json(t.l2_json) if t.l2_json else None,
        l3=Envelope[L3Result].model_validate_json(t.l3_json) if t.l3_json else None,
    )


def damage_out(d: Damage) -> DamageOut:
    return DamageOut.model_validate(d, from_attributes=True)


def inspection_out(i: Inspection, tyres: list[Tyre], damages: list[Damage]) -> InspectionOut:
    order = {"FL": 0, "FR": 1, "RL": 2, "RR": 3}
    data = i.model_dump()
    data["tyres"] = [tyre_out(t) for t in sorted(tyres, key=lambda t: order[t.position])]
    data["damages"] = [damage_out(d) for d in damages]
    return InspectionOut.model_validate(data)


def dumps(model: BaseModel) -> str:
    return model.model_dump_json(by_alias=True)


__all__ = ["DamageOut", "InspectionOut", "TyreOut", "damage_out", "dumps", "inspection_out",
           "tyre_out", "tyre_state"]
