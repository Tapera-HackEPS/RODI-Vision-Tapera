"""Scoring contract v1: the JSON written per element by the scoring CLI."""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

Zone = Literal["inner", "centre", "outer"]
TrafficLight = Literal["ILLEGAL", "REPLACE", "PLAN", "OK"]


class SizeInfo(BaseModel):
    width_mm: int | None = None
    aspect_ratio_pct: int | None = None
    construction: str | None = None
    rim_diameter_in: int | None = None
    load_index: int | None = None
    load_kg: int | None = None
    speed_rating: str | None = None
    speed_kmh: int | None = None
    normalized: str | None = None


class DotInfo(BaseModel):
    raw: str | None = None
    plant_code: str | None = None
    date_code: str | None = None
    week: int | None = None
    year: int | None = None
    manufactured_on: date | None = None
    age_years: float | None = None


class Flags(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    xl: bool = False
    run_flat: bool = False
    m_s: bool = False
    three_pmsf: bool = Field(False, alias="3pmsf")


class L1Result(BaseModel):
    raw_input: str
    size: SizeInfo | None = None
    dot: DotInfo | None = None
    flags: Flags = Field(default_factory=Flags)


class OcrToken(BaseModel):
    text: str
    conf: float


class OcrBlock(BaseModel):
    raw_text: str
    tokens: list[OcrToken] = Field(default_factory=list)


class L2Result(L1Result):
    brand: str | None = None
    model: str | None = None
    ocr: OcrBlock | None = None
    field_confidence: dict[str, float] = Field(default_factory=dict)


class ImageDiag(BaseModel):
    file: str
    used: bool
    mm_per_px: float | None = None
    marker_reproj_px: float | None = None
    grooves_mm: list[float] = Field(default_factory=list)
    reject_reason: str | None = None


class Calibration(BaseModel):
    id: str = "identity"
    a: float = 1.0
    b: float = 0.0


class L3Result(BaseModel):
    depth_mm: dict[Zone, float | None]
    min_mm: float | None = None
    traffic_light: TrafficLight | None = None
    per_zone_confidence: dict[Zone, float] = Field(default_factory=dict)
    per_zone_spread_mm: dict[Zone, float] = Field(default_factory=dict)
    images: list[ImageDiag] = Field(default_factory=list)
    calibration: Calibration = Field(default_factory=Calibration)
    orientation: Literal["inner_left", "inner_right", "unknown"] = "unknown"
    # Additive (optional, defaulted): fused per-zone depths BEFORE calibration
    # and rounding, 2 decimals. eval_l3 --fit refits on these; inverting the
    # stored calibration would compound rounding and lose the zero clamp.
    raw_depth_mm: dict[Zone, float | None] = Field(default_factory=dict)
    # Additive (optional, defaulted): zones whose third had no detected groove
    # in every kept shot, so ``depth_mm`` holds a neighbour's groove (R23).
    # Kept for grading, excluded from ``min_mm`` / ``traffic_light``, which is
    # then capped at PLAN.
    borrowed_zones: list[Zone] = Field(default_factory=list)


T = TypeVar("T", bound=BaseModel)


class Envelope(BaseModel, Generic[T]):
    schema_version: Literal["1.0"] = "1.0"
    level: int
    element_id: str
    status: Literal["ok", "partial", "failed"]
    result: T | None = None
    confidence: float
    warnings: list[str] = Field(default_factory=list)
    engine: str
    processing_ms: int


def write_envelope(env: Envelope, out_dir: Path) -> Path:
    """Write `<element_id>.json`; nulls kept, aliases used."""
    eid = env.element_id
    if not eid or "/" in eid or "\\" in eid or eid in (".", ".."):
        raise ValueError(f"unsafe element_id: {eid!r}")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{env.element_id}.json"
    path.write_text(
        env.model_dump_json(by_alias=True, exclude_none=False, indent=2),
        encoding="utf-8",
    )
    return path
