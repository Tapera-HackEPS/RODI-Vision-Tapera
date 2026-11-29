from __future__ import annotations

import json
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field, field_validator
from rodi_core.damage import DAMAGE_TYPES, ZONES
from PIL import Image
from sqlmodel import Session, select

from app.db import get_session
from app.models import Damage, Media, VideoFrame
from app.routers.inspections import get_inspection
from app.schemas import DamageOut, damage_out
from app.storage import crop_box, read_image, store, store_crop, store_marked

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
    frame_id: str | None = None  # a keyframe of the 360° video (Media id): overview photo + time
    point: list[float] | None = Field(None, min_length=2, max_length=2)  # tap on that frame, 0..1

    @field_validator("point")
    @classmethod
    def _point(cls, v):
        if v is not None and not all(0.0 <= c <= 1.0 for c in v):
            raise ValueError("punto fuera de la imagen")
        return v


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
def add_damage(inspection_id: str, body: DamageIn, request: Request, s: Session = Depends(get_session)):
    get_inspection(s, inspection_id)
    d = Damage(inspection_id=inspection_id, source="manual", **body.model_dump(exclude={"frame_id", "point"}))
    if body.frame_id:
        frame = s.exec(select(VideoFrame).where(VideoFrame.media_id == body.frame_id,
                                                VideoFrame.inspection_id == inspection_id)).first()
        if frame is None:
            raise HTTPException(404, "Fotograma no encontrado")
        media = s.get(Media, frame.media_id)
        d.overview_media_id, d.video_t0, d.video_t1 = media.id, frame.t, frame.t
        if body.point:
            with Image.open(media.path) as im:
                box = crop_box(body.point[0], body.point[1], *im.size)
            media_dir = request.app.state.settings.media_dir
            zoom, marked = store_crop(media, box, media_dir), store_marked(media, box, media_dir)
            s.add(zoom)
            s.add(marked)
            d.zoom_media_id, d.overview_media_id, d.bbox = zoom.id, marked.id, json.dumps(box)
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
