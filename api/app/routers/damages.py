from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator
from rodi_core.damage import DAMAGE_TYPES, ZONES
from sqlmodel import Session

from app.db import get_session
from app.models import Damage, Media
from app.routers.inspections import get_inspection
from app.schemas import DamageOut, damage_out
from app.storage import read_image, store

router = APIRouter(prefix="/api")
Severity = Literal["minor", "moderate", "severe", "unknown"]
Confidence = Literal["alta", "media", "baja"]
Status = Literal["confirmed", "pending"]


class _DamageFields(BaseModel):
    @field_validator("zone", check_fields=False)
    @classmethod
    def _zone(cls, v):
        if v is not None and v not in ZONES:
            raise ValueError("zona desconocida")
        return v

    @field_validator("type", check_fields=False)
    @classmethod
    def _type(cls, v):
        if v is not None and v not in DAMAGE_TYPES:
            raise ValueError("tipo de desperfecto desconocido")
        return v


class DamageIn(_DamageFields):
    zone: str
    type: str
    severity: Severity = "unknown"
    status: Status = "confirmed"
    confidence: Confidence | None = None
    location_note: str | None = Field(None, max_length=120)
    description: str | None = Field(None, max_length=500)


class DamagePatch(_DamageFields):
    zone: str | None = None
    type: str | None = None
    severity: Severity | None = None
    status: Status | None = None
    confidence: Confidence | None = None
    location_note: str | None = Field(None, max_length=120)
    description: str | None = Field(None, max_length=500)


def get_damage(s: Session, damage_id: str) -> Damage:
    d = s.get(Damage, damage_id)
    if d is None:
        raise HTTPException(404, "Desperfecto no encontrado")
    return d


@router.post("/inspections/{inspection_id}/damages", response_model=DamageOut)
def add_damage(inspection_id: str, body: DamageIn, s: Session = Depends(get_session)):
    get_inspection(s, inspection_id)
    d = Damage(inspection_id=inspection_id, source="manual", **body.model_dump())
    s.add(d)
    s.commit()
    s.refresh(d)
    return damage_out(d)


@router.patch("/damages/{damage_id}", response_model=DamageOut)
def patch_damage(damage_id: str, body: DamagePatch, s: Session = Depends(get_session)):
    d = get_damage(s, damage_id)
    for k, v in body.model_dump(exclude_unset=True).items():
        if v is None and k in ("zone", "type", "severity", "status"):
            continue
        setattr(d, k, v)
    s.add(d)
    s.commit()
    s.refresh(d)
    return damage_out(d)


@router.delete("/damages/{damage_id}", status_code=204)
def delete_damage(damage_id: str, s: Session = Depends(get_session)):
    s.delete(get_damage(s, damage_id))
    s.commit()
    return Response(status_code=204)


@router.post("/damages/{damage_id}/photo", response_model=DamageOut)
async def damage_photo(damage_id: str, request: Request, file: UploadFile = File(...),
                       s: Session = Depends(get_session)):
    d = get_damage(s, damage_id)
    st = request.app.state.settings
    m = store(await read_image(file, st.max_upload_mb), st.media_dir, d.inspection_id, "damage")
    s.add(m)
    d.overview_media_id = m.id
    s.add(d)
    s.commit()
    s.refresh(d)
    return damage_out(d)


@router.get("/media/{media_id}")
def get_media(media_id: str, request: Request, s: Session = Depends(get_session)):
    m = s.get(Media, media_id)
    root = Path(request.app.state.settings.media_dir).resolve()
    if m is None or not Path(m.path).resolve().is_relative_to(root) or not Path(m.path).is_file():
        raise HTTPException(404, "Archivo no encontrado")
    return FileResponse(m.path, media_type="image/jpeg")


@router.post("/inspections/{inspection_id}/video", status_code=501)
def upload_video(inspection_id: str, s: Session = Depends(get_session)):
    get_inspection(s, inspection_id)
    raise HTTPException(501, "El análisis del vídeo 360° llegará pronto: marca los daños en el diagrama.")
