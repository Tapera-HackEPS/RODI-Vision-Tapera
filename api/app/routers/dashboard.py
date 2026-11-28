from __future__ import annotations

from collections import Counter
from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from rodi_core.contract.v1 import TrafficLight
from rodi_core.rules import tyre_verdict
from sqlmodel import Session, select

from app.db import get_session
from app.models import Damage, Inspection, Tyre
from app.schemas import tyre_state

router = APIRouter(prefix="/api")
SEVERITY = {"ILLEGAL": 0, "REPLACE": 1, "PLAN": 2, "OK": 3}


class Kpis(BaseModel):
    inspections: int
    tyres_replace_or_illegal: int
    tyres_plan: int
    damages: int
    pending_damages: int


class InspectionRow(BaseModel):
    id: str
    plate: str | None
    created_at: datetime
    status: str
    worst_light: TrafficLight | None
    damage_count: int
    created_by_name: str | None = None


class Lead(BaseModel):
    inspection_id: str
    plate: str | None
    position: str
    min_mm: float | None
    light: TrafficLight


class Dashboard(BaseModel):
    date: date
    kpis: Kpis
    inspections: list[InspectionRow]
    leads: list[Lead]
    heatmap: dict[str, int]


def _utc_bounds(day: date) -> tuple[datetime, datetime]:
    """Bounds of the server's local day, in UTC."""
    start = datetime.combine(day, time.min).astimezone().astimezone(timezone.utc)
    return start, start + timedelta(days=1)


@router.get("/dashboard/today", response_model=Dashboard)
def dashboard(date: date | None = None, s: Session = Depends(get_session)):  # noqa: A002 - query name
    day = date or datetime.now().date()
    start, end = _utc_bounds(day)
    insps = s.exec(select(Inspection).where(Inspection.created_at >= start, Inspection.created_at < end)
                   .order_by(Inspection.created_at.desc())).all()
    ids = [i.id for i in insps]
    tyres = s.exec(select(Tyre).where(Tyre.inspection_id.in_(ids))).all() if ids else []
    damages = s.exec(select(Damage).where(Damage.inspection_id.in_(ids))).all() if ids else []
    plate = {i.id: i.plate for i in insps}

    verdicts = [(t, tyre_verdict(tyre_state(t))) for t in tyres]
    leads = sorted(
        (Lead(inspection_id=t.inspection_id, plate=plate[t.inspection_id], position=t.position,
              min_mm=v.min_mm, light=v.light) for t, v in verdicts if v.light in ("ILLEGAL", "REPLACE", "PLAN")),
        key=lambda l: (SEVERITY[l.light], l.min_mm if l.min_mm is not None else 99),
    )
    worst: dict[str, str] = {}
    for t, v in verdicts:
        if v.light and (t.inspection_id not in worst or SEVERITY[v.light] < SEVERITY[worst[t.inspection_id]]):
            worst[t.inspection_id] = v.light
    dmg_count = Counter(d.inspection_id for d in damages)
    lights = Counter(v.light for _, v in verdicts)
    return Dashboard(
        date=day,
        kpis=Kpis(inspections=len(insps), tyres_replace_or_illegal=lights["ILLEGAL"] + lights["REPLACE"],
                  tyres_plan=lights["PLAN"], damages=len(damages),
                  pending_damages=sum(d.status == "pending" for d in damages)),
        inspections=[InspectionRow(id=i.id, plate=i.plate, created_at=i.created_at, status=i.status,
                                   worst_light=worst.get(i.id), damage_count=dmg_count[i.id],
                                   created_by_name=i.created_by_name) for i in insps],
        leads=leads,
        heatmap=dict(Counter(d.zone for d in damages)),
    )
