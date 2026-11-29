"""L5: the 360° walkaround video -> keyframes (local) -> optional AI suggestions (pending)."""
from __future__ import annotations

import json
import logging
import time
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from PIL import Image
from pydantic import BaseModel
from rodi_core.damage.video import Keyframe, VideoDamage, detect_video_damage, extract_keyframes
from sqlalchemy import Engine
from sqlmodel import Session, select

from app.db import get_session
from app.models import Damage, Inspection, Media, VideoFrame
from app.routers.inspections import get_inspection
from app.schemas import DamageOut
from app.storage import store, store_crop, store_marked

router = APIRouter(prefix="/api")
log = logging.getLogger("rodi.video")
CHUNK = 1024 * 1024


class FrameOut(BaseModel):
    media_id: str
    t: float


class VideoOut(BaseModel):
    frames: list[FrameOut]
    damages: list[DamageOut]
    ai: str  # running: the AI pass goes on in the background; its result is Inspection.video_ai
    warnings: list[str]


def video_damage_detector(frames: list[Keyframe]) -> tuple[list[VideoDamage], list[str]]:
    """Vision provider from the core settings (none unless ALLOW_EXTERNAL_AI); tests monkeypatch this."""
    from rodi_core.ai.provider import get_provider
    from rodi_core.config import Settings

    return detect_video_damage(frames, get_provider(Settings()))


def frames_of(s: Session, inspection_id: str) -> list[FrameOut]:
    rows = s.exec(select(VideoFrame).where(VideoFrame.inspection_id == inspection_id).order_by(VideoFrame.t)).all()
    return [FrameOut(media_id=r.media_id, t=r.t) for r in rows]


async def save_video(file: UploadFile, folder: Path, max_mb: int) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"video-upload-{uuid.uuid4().hex}.tmp"  # one per request: two uploads can overlap
    size = 0
    with path.open("wb") as out:
        while chunk := await file.read(CHUNK):
            size += len(chunk)
            if size > max_mb * CHUNK:
                out.close()
                path.unlink(missing_ok=True)
                raise HTTPException(413, f"El vídeo supera {max_mb} MB: grábalo más corto o con menos resolución.")
            out.write(chunk)
    return path


@router.post("/inspections/{inspection_id}/video", response_model=VideoOut)
async def upload_video(inspection_id: str, request: Request, background: BackgroundTasks,
                       file: UploadFile = File(...), s: Session = Depends(get_session)):
    get_inspection(s, inspection_id)
    st = request.app.state.settings
    folder = Path(st.media_dir) / inspection_id
    tmp = await save_video(file, folder, st.max_video_mb)
    try:
        frames = await run_in_threadpool(extract_keyframes, tmp)
    except ValueError:
        tmp.unlink(missing_ok=True)
        raise HTTPException(415, "El archivo no es un vídeo válido (usa MP4 o MOV).") from None

    # A new video replaces the old one: its frames and its unreviewed AI suggestions.
    for old in s.exec(select(VideoFrame).where(VideoFrame.inspection_id == inspection_id)).all():
        s.delete(old)
    for old in s.exec(select(Damage).where(Damage.inspection_id == inspection_id, Damage.source == "ai",
                                           Damage.status == "pending")).all():
        s.delete(old)
    final = folder / f"video-{tmp.stat().st_mtime_ns}{Path(file.filename or '').suffix.lower()[:5] or '.mp4'}"
    tmp.rename(final)
    s.add(Media(inspection_id=inspection_id, kind="video", path=str(final), sha256=""))

    media: list[Media] = []
    for f in frames:
        m = store(Image.fromarray(f.img[:, :, ::-1]), st.media_dir, inspection_id, "frame")
        s.add(m)
        s.add(VideoFrame(inspection_id=inspection_id, media_id=m.id, t=f.t))
        media.append(m)
    run = uuid.uuid4().hex  # a newer upload changes it: a slower, older AI pass then writes nothing
    insp = get_inspection(s, inspection_id)
    insp.video_ai, insp.video_ai_note, insp.video_run = "running", None, run
    s.add(insp)
    s.commit()
    # The AI pass can take minutes: the receptionist gets the frames now and carries on.
    background.add_task(analyse, request.app.state.engine, st.media_dir, inspection_id, run, frames,
                        [m.id for m in media])
    return VideoOut(frames=frames_of(s, inspection_id), damages=[], ai="running", warnings=[])


def analyse(engine: Engine, media_dir: Path, inspection_id: str, run: str, frames: list[Keyframe],
            media_ids: list[str]) -> None:
    """Background AI pass over the keyframes: pending damages + the inspection's video_ai state."""
    t0 = time.monotonic()
    try:
        dmg, warnings = video_damage_detector(frames)
    except Exception as e:  # never leave the inspection stuck in "running"
        dmg, warnings = [], [f"frames 0-{len(frames) - 1}: {type(e).__name__}"]
    with Session(engine) as s:
        insp = s.get(Inspection, inspection_id)
        if insp is None or insp.video_run != run:
            log.info("video %s: AI result of a replaced video dropped", inspection_id)
            return
        created = 0
        for v in dmg:
            overview = s.get(Media, media_ids[v.frame_index])
            zoom = store_crop(overview, v.bbox, media_dir) if v.bbox else None
            if zoom:
                s.add(zoom)
                overview = store_marked(overview, v.bbox, media_dir)
                s.add(overview)
            s.add(Damage(inspection_id=inspection_id, zone=v.zone, type=v.type, severity=v.severity,
                         confidence=v.confidence, status="pending", source="ai", description=v.description,
                         video_t0=v.t0, video_t1=v.t1, overview_media_id=overview.id,
                         zoom_media_id=zoom.id if zoom else None, bbox=json.dumps(v.bbox) if v.bbox else None))
            created += 1
        ai_off = warnings == ["external AI disabled"]
        failed = not ai_off and not created and any(w.startswith("frames ") for w in warnings)
        for w in [] if ai_off else warnings:
            log.warning("video %s: %s", inspection_id, w)  # provider errors are already key-redacted
        state = insp.video_ai = "off" if ai_off else "error" if failed else "on"
        insp.video_ai_note = None if ai_off or not warnings else warnings[0][:300]
        s.add(insp)
        s.commit()
    log.info("video %s: AI %s, %d damages, %d frames, %.0f s", inspection_id, state, created,
             len(frames), time.monotonic() - t0)


@router.get("/inspections/{inspection_id}/frames", response_model=list[FrameOut])
def list_frames(inspection_id: str, s: Session = Depends(get_session)):
    get_inspection(s, inspection_id)
    return frames_of(s, inspection_id)
