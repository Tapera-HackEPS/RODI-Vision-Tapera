from __future__ import annotations

from typing import Literal

import numpy as np
from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from rodi_core.config import Settings
from rodi_core.contract.v1 import Envelope, L3Result
from sqlmodel import Session

from app.db import get_session
from app.routers.tyres import Position, get_tyre, save_images
from app.schemas import TyreOut, dumps, tyre_out

router = APIRouter(prefix="/api")
MIN_CONFIDENCE = 0.5

REASONS_ES: dict[str, str] = {
    "card_not_found": "La tarjeta no se ve: encuádrala entera, con los 4 cuadros negros.",
    "markers_too_small": "La tarjeta sale muy pequeña: acércate o usa el zoom 2×.",
    "card_tilted": "Tarjeta inclinada: ponla recta frente a la cámara.",
    "reprojection_error": "La tarjeta está doblada o la foto distorsionada: alísala y repite.",
    "blurry": "Foto movida: apoya el móvil y repite.",
    "unreadable": "No se puede abrir la foto: repítela.",
    "no_grooves_found": "No se ven los surcos contra la tarjeta: pega la tarjeta al dibujo.",
    "tread_clipped": "El dibujo sale cortado: encuadra la banda de rodadura entera.",
    "implausible_profile": "El perfil no parece un neumático: revisa que la tarjeta toque el dibujo.",
}
GENERIC_ES = "No se ha podido medir: repite la foto o introduce la medida a mano."

_calib = None


def tread_measurer(imgs: list[tuple[str, np.ndarray]], orientation: str, element_id: str) -> Envelope[L3Result]:
    """L3 through rodi_core; calibration loaded once. Tests monkeypatch this."""
    global _calib
    from rodi_core.tread.calibrate import load_calibration
    from rodi_core.tread.measure import measure_tread

    if _calib is None:
        _calib = load_calibration(Settings().calib_path)
    return measure_tread(imgs, _calib, orientation=orientation, element_id=element_id)


def default_orientation(pos: str) -> str:
    # Photo taken from in front of the tyre: the car's inside is on the right for left tyres.
    return "inner_right" if pos in ("FL", "RL") else "inner_left"


def reasons_es(env: Envelope[L3Result]) -> list[str]:
    codes: list[str] = []
    for img in env.result.images if env.result else []:
        if not img.used and img.reject_reason:
            codes += img.reject_reason.split(",")
    out: list[str] = []
    for c in codes:
        msg = REASONS_ES.get(c, GENERIC_ES)
        if msg not in out:
            out.append(msg)
    return out or [GENERIC_ES]


class TreadOut(BaseModel):
    status: Literal["ok", "retake"]
    l3: Envelope[L3Result]
    reasons_es: list[str]
    tyre: TyreOut


@router.post("/inspections/{inspection_id}/tyres/{pos}/tread", response_model=TreadOut)
async def upload_tread(inspection_id: str, pos: Position, request: Request,
                       files: list[UploadFile] = File(...),
                       orientation: Literal["inner_left", "inner_right"] | None = Form(None),
                       s: Session = Depends(get_session)):
    t = get_tyre(s, inspection_id, pos)
    imgs = await save_images(request, s, inspection_id, "tread", files)
    named = [(f"{pos}_{k + 1}", img) for k, img in enumerate(imgs)]
    env = await run_in_threadpool(tread_measurer, named, orientation or default_orientation(pos), pos)
    retake = env.status == "failed" or env.result is None or env.confidence < MIN_CONFIDENCE
    if not retake:
        # Only accepted results are stored; a partial result leaves unmeasured zones as they were.
        r = env.result
        t.l3_json = dumps(env)
        borrowed = [z for z in t.borrowed_zones.split(",") if z]
        for z in ("inner", "centre", "outer"):
            v = r.depth_mm.get(z)
            if v is not None:
                setattr(t, f"depth_{z}", v)
                borrowed = [b for b in borrowed if b != z] + ([z] if z in r.borrowed_zones else [])
        t.borrowed_zones = ",".join(borrowed)
        t.source_depth = "auto"
    s.add(t)
    s.commit()
    s.refresh(t)
    return TreadOut(status="retake" if retake else "ok", l3=env,
                    reasons_es=reasons_es(env) if retake else [], tyre=tyre_out(t))
