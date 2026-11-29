from __future__ import annotations

import logging
import os
import time
from datetime import date
from typing import Literal

import numpy as np
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from rodi_core.config import Settings
from rodi_core.contract.v1 import Envelope, L1Result, L2Result
from rodi_core.tyre.decode import parse_sidewall_text
from sqlmodel import Session, select

from app.db import get_session
from app.models import Tyre
from app.routers.inspections import get_inspection
from app.schemas import TyreOut, dumps, tyre_out
from app.storage import read_image, store, to_bgr

router = APIRouter(prefix="/api")
Position = Literal["FL", "FR", "RL", "RR"]
MAX_FILES = 3
Depth = Field(None, ge=0, le=20)


def sidewall_reader(imgs: list[np.ndarray], today: date) -> Envelope[L2Result]:
    """L2 through rodi_core (engine cached by the core); tests monkeypatch this."""
    from rodi_core.ai.provider import get_provider
    from rodi_core.ocr import get_ocr_engine, read_sidewall

    engine = get_ocr_engine(os.environ.get("RODI_OCR_ENGINE", "rapid"))
    return read_sidewall(imgs, [engine], get_provider(Settings()), today)


def get_tyre(s: Session, inspection_id: str, pos: str) -> Tyre:
    get_inspection(s, inspection_id)
    t = s.exec(select(Tyre).where(Tyre.inspection_id == inspection_id, Tyre.position == pos)).first()
    if t is None:
        raise HTTPException(404, "Neumático no encontrado")
    return t


def apply_l1(t: Tyre, r: L1Result | None, source: str) -> None:
    if r is None:
        return
    if r.size is not None:
        t.size_normalized = r.size.normalized
        t.size_json = r.size.model_dump_json()
        t.source_size = source
    if r.dot is not None and r.dot.year is not None:
        t.dot_code = r.dot.date_code or r.dot.raw
        t.age_years = r.dot.age_years
        t.source_size = source


async def save_images(request: Request, s: Session, inspection_id: str, kind: str,
                      files: list[UploadFile]) -> list[np.ndarray]:
    if not files or len(files) > MAX_FILES:
        raise HTTPException(422, f"Sube entre 1 y {MAX_FILES} fotos.")
    st = request.app.state.settings
    imgs = []
    for f in files:
        img = await read_image(f, st.max_upload_mb)
        s.add(store(img, st.media_dir, inspection_id, kind))
        imgs.append(to_bgr(img))
    return imgs


@router.post("/inspections/{inspection_id}/tyres/{pos}/sidewall", response_model=TyreOut)
async def upload_sidewall(inspection_id: str, pos: Position, request: Request,
                          files: list[UploadFile] = File(...), s: Session = Depends(get_session)):
    t = get_tyre(s, inspection_id, pos)
    imgs = await save_images(request, s, inspection_id, "sidewall", files)
    t0 = time.monotonic()
    env = await run_in_threadpool(sidewall_reader, imgs, date.today())
    logging.getLogger("rodi.tyres").info("sidewall %s %s: %s via %s in %.1f s", inspection_id, pos, env.status,
                                         env.engine, time.monotonic() - t0)
    env = env.model_copy(update={"element_id": pos})
    t.l2_json = dumps(env)
    if env.status != "failed":
        apply_l1(t, env.result, "auto")
    s.add(t)
    s.commit()
    s.refresh(t)
    return tyre_out(t)


class TyrePut(BaseModel):
    size_text: str | None = Field(None, max_length=120)
    dot_text: str | None = Field(None, max_length=120)
    depth_inner: float | None = Depth
    depth_centre: float | None = Depth
    depth_outer: float | None = Depth


@router.put("/inspections/{inspection_id}/tyres/{pos}", response_model=TyreOut)
def put_tyre(inspection_id: str, pos: Position, body: TyrePut, s: Session = Depends(get_session)):
    t = get_tyre(s, inspection_id, pos)
    today = date.today()
    if body.size_text is not None:
        r = parse_sidewall_text(body.size_text, today).result
        if r is None or r.size is None:
            raise HTTPException(422, "No se reconoce la medida. Ejemplo: 205/55 R16 91V")
        apply_l1(t, r.model_copy(update={"dot": None}), "manual")
    if body.dot_text is not None:
        r = parse_sidewall_text(body.dot_text, today).result
        if r is None or r.dot is None or r.dot.year is None:
            raise HTTPException(422, "No se reconoce la fecha DOT: escribe las 4 últimas cifras (ej. 3423).")
        apply_l1(t, r.model_copy(update={"size": None}), "manual")
    depths = body.model_dump(exclude_unset=True, include={"depth_inner", "depth_centre", "depth_outer"})
    if depths:
        borrowed = [z for z in t.borrowed_zones.split(",") if z]
        for k, v in depths.items():
            setattr(t, k, v)
            borrowed = [z for z in borrowed if f"depth_{z}" != k]
        t.borrowed_zones = ",".join(borrowed)
        t.source_depth = "manual"
    s.add(t)
    s.commit()
    s.refresh(t)
    return tyre_out(t)
