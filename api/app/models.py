"""SQLite tables. Auto values are kept next to manual overrides (source_*)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Literal

from sqlmodel import Field, SQLModel

Phase = Literal["checkin", "checkout"]
Source = Literal["auto", "manual"]
DamageStatus = Literal["confirmed", "pending"]
MediaKind = Literal["sidewall", "tread", "damage", "video", "frame"]


def _id() -> str:
    return uuid.uuid4().hex


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Inspection(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    plate: str | None = None
    phase: str = "checkin"
    parent_id: str | None = None
    created_at: datetime = Field(default_factory=_now, index=True)
    status: str = "open"
    make_model: str | None = None
    colour: str | None = None
    km: int | None = None
    order_no: str | None = None
    customer: str | None = None
    centre: str | None = None
    created_by: str | None = None  # Auth0 subject of the receptionist (None with auth off)
    created_by_name: str | None = None
    video_ai: str | None = None  # 360° video AI pass: running | on | off | error
    video_ai_note: str | None = None  # first provider warning, for the receptionist
    video_run: str | None = None  # id of the latest upload: an older AI pass may not write


class Tyre(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    inspection_id: str = Field(foreign_key="inspection.id", index=True)
    position: str
    l2_json: str | None = None
    l3_json: str | None = None
    size_normalized: str | None = None
    size_json: str | None = None
    dot_code: str | None = None
    age_years: float | None = None
    depth_inner: float | None = None
    depth_centre: float | None = None
    depth_outer: float | None = None
    borrowed_zones: str = ""  # comma-separated Zone ids
    source_size: str | None = None
    source_depth: str | None = None


class Damage(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    inspection_id: str = Field(foreign_key="inspection.id", index=True)
    zone: str
    location_note: str | None = None
    type: str
    severity: str = "unknown"
    confidence: str | None = None
    status: str = "confirmed"
    source: str = "manual"
    description: str | None = None
    video_t0: float | None = None
    video_t1: float | None = None
    overview_media_id: str | None = None
    zoom_media_id: str | None = None
    bbox: str | None = None
    created_at: datetime = Field(default_factory=_now)


class Media(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    inspection_id: str = Field(foreign_key="inspection.id", index=True)
    kind: str
    path: str
    sha256: str


class VideoFrame(SQLModel, table=True):
    """A keyframe of the inspection's 360° video (the image itself is a Media of kind frame)."""
    id: str = Field(default_factory=_id, primary_key=True)
    inspection_id: str = Field(foreign_key="inspection.id", index=True)
    media_id: str = Field(foreign_key="media.id")
    t: float
