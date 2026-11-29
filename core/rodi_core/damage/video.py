"""Level 5: 360° walkaround video -> sharp keyframes (local) -> damage proposals (vision provider).

Keyframes never leave the machine unless the provider is an external AI that was explicitly
allowed (ALLOW_EXTERNAL_AI). Proposals are suggestions: the API stores them as pending.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from rodi_core.ai.provider import ExternalAIDisabled, ProviderError, VisionProvider, prepare_image
from rodi_core.ai.schemas import DamageAI

from .zones import DAMAGE_TYPES, ZONE_LABELS, ZONES

MAX_SIDE = 1280  # keyframes are downscaled to this (memory: ~100 frames of a 4K video)
MERGE_GAP_S = 3.0  # same zone + type seen again within this gap = the same damage
TYPE_ALIASES = {"paint_damage": "faded_paint", "paint": "faded_paint", "rim": "wheel_damage",
                "scuff": "scratch", "scrape": "scratch", "stone_chip": "chip", "broken": "broken_part",
                "missing": "missing_part"}


@dataclass
class Keyframe:
    t: float  # seconds from the start of the video
    img: np.ndarray  # BGR
    sharpness: float


@dataclass
class VideoDamage:
    zone: str
    type: str
    description: str | None
    severity: str
    confidence: str | None  # alta | media | baja
    t0: float
    t1: float
    frame_index: int  # keyframe with the most confident sighting (overview photo)
    bbox: list[float] | None
    _score: float = field(default=-1.0, repr=False)


def _sharpness(img: np.ndarray) -> float:
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    s = 480 / max(g.shape)
    if s < 1:
        g = cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    return float(cv2.Laplacian(g, cv2.CV_64F).var())


def _shrink(img: np.ndarray) -> np.ndarray:
    s = MAX_SIDE / max(img.shape[:2])
    return cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else img


def extract_keyframes(path: str | Path, step_s: float = 0.5, max_frames: int = 90) -> list[Keyframe]:
    """The sharpest frame of each `step_s` window, spread over the whole video (at most `max_frames`).

    Two views per second by default: a real damage stays put on the panel across neighbouring
    frames while reflections and water drops move, and the model needs those extra views to tell.
    """
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError("unreadable video")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    n = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    if n > 0:
        step_s = max(step_s, n / fps / max_frames)
    best: dict[int, Keyframe] = {}
    i = 0
    while True:
        ok, img = cap.read()
        if not ok:
            break
        t = i / fps
        i += 1
        w = int(t / step_s)
        sharp = _sharpness(img)
        if w not in best or sharp > best[w].sharpness:
            best[w] = Keyframe(t=round(t, 2), img=_shrink(img), sharpness=sharp)
    cap.release()
    if not best:
        raise ValueError("unreadable video")
    frames = [best[k] for k in sorted(best)]
    if len(frames) > max_frames:  # frame count unknown up front: thin out evenly
        idx = np.linspace(0, len(frames) - 1, max_frames).round().astype(int)
        frames = [frames[j] for j in idx]
    return frames


def _zone(area: str | None) -> str | None:
    if not area:
        return None
    a = area.strip()
    if a in ZONE_LABELS:
        return a
    key = a.lower().replace(" ", "_").replace("-", "_")
    if key in ZONE_LABELS:
        return key
    by_label = {v.lower(): k for k, v in ZONE_LABELS.items()}
    return by_label.get(a.lower())


def _type(t: str | None) -> str:
    key = (t or "").strip().lower().replace(" ", "_")
    key = TYPE_ALIASES.get(key, key)
    return key if key in DAMAGE_TYPES else "other"


def _confidence(c: float | None) -> str | None:
    if c is None:
        return None
    return "alta" if c >= 0.75 else "media" if c >= 0.5 else "baja"


def _clock(t: float) -> str:
    return f"{int(t // 60)}:{int(t % 60):02d}"


def _hints() -> list[str]:
    return [
        "Las imágenes van en orden: son la vuelta completa al coche. Usa la secuencia para saber qué "
        "lado del coche se ve en cada momento. Cada imagen va precedida de 'Imagen N · m:ss'; "
        "image_index = N.",
        "Izquierda y derecha son las del conductor sentado mirando hacia delante.",
        "vehicle_area debe ser uno de estos ids: " + ", ".join(ZONES),
        "type debe ser uno de: " + ", ".join(DAMAGE_TYPES),
    ]


def _jpeg(img: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not ok:
        raise ProviderError("could not encode frame")
    return prepare_image(buf.tobytes())


def _box(b: list[float] | None) -> list[float] | None:
    """Model box -> [x1, y1, x2, y2] in 0..1. Accepts the 0..1000 scale and swapped corners;
    an empty or out-of-frame box gives None (no zoom photo rather than a wrong one)."""
    if not b or len(b) != 4:
        return None
    if max(b) > 1.5:
        b = [v / 1000 for v in b]
    x1, x2 = sorted(min(max(v, 0.0), 1.0) for v in (b[0], b[2]))
    y1, y2 = sorted(min(max(v, 0.0), 1.0) for v in (b[1], b[3]))
    if x2 - x1 < 0.01 or y2 - y1 < 0.01:
        return None
    return [round(x1, 4), round(y1, 4), round(x2, 4), round(y2, 4)]


def detect_video_damage(frames: list[Keyframe], provider: VisionProvider,
                        batch: int = 120) -> tuple[list[VideoDamage], list[str]]:
    """Ask the provider about the keyframes (the whole walkaround in one call by default, so the
    model knows which side of the car it is looking at); merge sightings of the same damage."""
    warnings: list[str] = []
    sightings: list[tuple[int, VideoDamage, float]] = []
    for start in range(0, len(frames), batch):
        chunk = frames[start:start + batch]
        try:
            labels = [f"Imagen {i} · {_clock(f.t)}" for i, f in enumerate(chunk)]
            raw = provider.detect_damage([_jpeg(f.img) for f in chunk], _hints(), labels=labels)
            out = DamageAI.model_validate(raw)
        except ExternalAIDisabled:
            return [], ["external AI disabled"]
        except (ProviderError, ValueError) as e:
            warnings.append(f"frames {start}-{start + len(chunk) - 1}: {e}")
            continue
        warnings += out.warnings
        for d in out.detections:
            i = d.image_index if d.image_index is not None and 0 <= d.image_index < len(chunk) else 0
            zone = _zone(d.vehicle_area)
            if zone is None:
                warnings.append(f"unknown zone dropped: {d.vehicle_area}")
                continue
            k = start + i
            sev = d.severity if d.severity in ("minor", "moderate", "severe") else "unknown"
            bbox = _box(d.bbox_normalized)
            sightings.append((k, VideoDamage(zone=zone, type=_type(d.type), description=d.description,
                                             severity=sev, confidence=_confidence(d.confidence),
                                             t0=frames[k].t, t1=frames[k].t, frame_index=k, bbox=bbox),
                              d.confidence if d.confidence is not None else 0.0))
    merged: list[VideoDamage] = []
    for k, v, score in sorted(sightings, key=lambda s: s[0]):
        same = next((m for m in reversed(merged)
                     if m.zone == v.zone and m.type == v.type and v.t0 - m.t1 <= MERGE_GAP_S), None)
        if same is None:
            v._score = score
            merged.append(v)
            continue
        same.t1 = max(same.t1, v.t1)
        if score > same._score:
            same._score, same.frame_index, same.bbox = score, k, v.bbox
            same.confidence, same.description, same.severity = v.confidence, v.description, v.severity
    return merged, warnings
