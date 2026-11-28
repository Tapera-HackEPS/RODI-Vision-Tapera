from __future__ import annotations

from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from rodi_core.contract.v1 import SizeInfo
from rodi_core.report import DamageInput, InspectionInfo, ReportModel, TyreInput, build_report, render_intake, render_report
from sqlmodel import Session, select

from app.db import get_session
from app.models import Damage, Inspection, Media, Tyre
from app.routers.inspections import get_inspection
from app.schemas import tyre_state

router = APIRouter(prefix="/api")
# What the customer's shared link opens: no login, addressed by unguessable 128-bit ids.
public = APIRouter(prefix="/api")


def media_url(media_id: str | None) -> str | None:
    return f"/api/media/{media_id}" if media_id else None


def report_model(s: Session, i: Inspection) -> ReportModel:
    tyres = s.exec(select(Tyre).where(Tyre.inspection_id == i.id)).all()
    damages = s.exec(select(Damage).where(Damage.inspection_id == i.id).order_by(Damage.created_at)).all()
    info = InspectionInfo(date=i.created_at.date(), received_by=i.created_by_name, **i.model_dump(include={
        "plate", "make_model", "colour", "km", "order_no", "customer", "centre"}))
    t_in = [TyreInput(state=tyre_state(t), dot_code=t.dot_code,
                      size=SizeInfo.model_validate_json(t.size_json) if t.size_json else None) for t in tyres]
    d_in = [DamageInput(**d.model_dump(include={"zone", "type", "severity", "status", "confidence", "location_note",
                                                "description", "video_t0", "video_t1"}),
                        overview_src=media_url(d.overview_media_id), zoom_src=media_url(d.zoom_media_id))
            for d in damages]
    return build_report(info, t_in, d_in, date.today())


@public.get("/inspections/{inspection_id}/report", response_class=HTMLResponse)
def report(inspection_id: str, s: Session = Depends(get_session)):
    return render_report(report_model(s, get_inspection(s, inspection_id)))


@router.get("/inspections/{inspection_id}/intake", response_class=HTMLResponse)
def intake(inspection_id: str, s: Session = Depends(get_session)):
    return render_intake(report_model(s, get_inspection(s, inspection_id)))


@public.get("/media/{media_id}")
def get_media(media_id: str, request: Request, s: Session = Depends(get_session)):
    m = s.get(Media, media_id)
    root = Path(request.app.state.settings.media_dir).resolve()
    if (m is None or m.kind == "video" or not Path(m.path).resolve().is_relative_to(root)
            or not Path(m.path).is_file()):
        raise HTTPException(404, "Archivo no encontrado")
    return FileResponse(m.path, media_type="image/jpeg")
