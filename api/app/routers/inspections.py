from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from rodi_core.damage import vocab
from sqlmodel import Session, select

from app.auth import LOCAL, User, current_user
from app.db import get_session
from app.models import Damage, Inspection, Tyre
from app.schemas import InspectionOut, inspection_out

router = APIRouter(prefix="/api")
POSITIONS = ("FL", "FR", "RL", "RR")


class InspectionIn(BaseModel):
    plate: str | None = Field(None, max_length=16)
    phase: str = Field("checkin", pattern="^(checkin|checkout)$")
    parent_id: str | None = None


class VehiclePatch(BaseModel):
    plate: str | None = Field(None, max_length=16)
    make_model: str | None = Field(None, max_length=80)
    colour: str | None = Field(None, max_length=40)
    km: int | None = Field(None, ge=0, le=2_000_000)
    order_no: str | None = Field(None, max_length=40)
    customer: str | None = Field(None, max_length=80)
    centre: str | None = Field(None, max_length=80)
    status: str | None = Field(None, pattern="^(open|done)$")


def get_inspection(s: Session, inspection_id: str) -> Inspection:
    i = s.get(Inspection, inspection_id)
    if i is None:
        raise HTTPException(404, "Inspección no encontrada")
    return i


def load_out(s: Session, i: Inspection) -> InspectionOut:
    tyres = s.exec(select(Tyre).where(Tyre.inspection_id == i.id)).all()
    damages = s.exec(select(Damage).where(Damage.inspection_id == i.id).order_by(Damage.created_at)).all()
    return inspection_out(i, list(tyres), list(damages))


@router.post("/inspections", response_model=InspectionOut)
def create_inspection(body: InspectionIn, user: User = Depends(current_user), s: Session = Depends(get_session)):
    if body.parent_id is not None:
        get_inspection(s, body.parent_id)
    plate = body.plate.strip().upper() if body.plate else None
    i = Inspection(plate=plate, phase=body.phase, parent_id=body.parent_id,
                   created_by=None if user is LOCAL else user.sub, created_by_name=None if user is LOCAL else user.name)
    s.add(i)
    for p in POSITIONS:
        s.add(Tyre(inspection_id=i.id, position=p))
    s.commit()
    s.refresh(i)
    return load_out(s, i)


@router.get("/inspections", response_model=list[InspectionOut])
def list_inspections(limit: int = 50, s: Session = Depends(get_session)):
    rows = s.exec(select(Inspection).order_by(Inspection.created_at.desc()).limit(min(limit, 200))).all()
    return [load_out(s, i) for i in rows]


@router.get("/inspections/{inspection_id}", response_model=InspectionOut)
def read_inspection(inspection_id: str, s: Session = Depends(get_session)):
    return load_out(s, get_inspection(s, inspection_id))


@router.patch("/inspections/{inspection_id}", response_model=InspectionOut)
def patch_inspection(inspection_id: str, body: VehiclePatch, s: Session = Depends(get_session)):
    i = get_inspection(s, inspection_id)
    for k, v in body.model_dump(exclude_unset=True).items():
        if k == "plate" and v:
            v = v.strip().upper()
        setattr(i, k, v)
    s.add(i)
    s.commit()
    s.refresh(i)
    return load_out(s, i)


@router.get("/vocab")
def get_vocab() -> dict:
    return vocab()
