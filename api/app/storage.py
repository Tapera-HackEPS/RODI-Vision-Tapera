"""Upload validation: size cap, real image decode (HEIC too), EXIF stripped, stored by hash."""
from __future__ import annotations

import hashlib
import io
from pathlib import Path

import numpy as np
import pillow_heif
from fastapi import HTTPException, UploadFile
from PIL import Image, ImageDraw, ImageOps, UnidentifiedImageError

from app.models import Media

pillow_heif.register_heif_opener()
MAX_PIXELS = 60_000_000  # ~ a 48 MP phone photo plus margin; bigger is a bomb or not a photo
Image.MAX_IMAGE_PIXELS = MAX_PIXELS


async def read_image(file: UploadFile, max_mb: int) -> Image.Image:
    data = await file.read(max_mb * 1024 * 1024 + 1)
    if len(data) > max_mb * 1024 * 1024:
        raise HTTPException(413, f"La foto supera {max_mb} MB: haz otra con menos resolución.")
    too_big = HTTPException(413, "La imagen tiene demasiados píxeles: haz otra con menos resolución.")
    try:
        img = Image.open(io.BytesIO(data))
        if img.width * img.height > MAX_PIXELS:
            raise too_big
        img.load()
    except Image.DecompressionBombError:
        raise too_big from None
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(415, "El archivo no es una imagen válida (usa JPG, PNG o HEIC).") from None
    return ImageOps.exif_transpose(img).convert("RGB")


def store(img: Image.Image, media_dir: Path, inspection_id: str, kind: str) -> Media:
    """Re-encode as JPEG without metadata; path is media/<inspection>/<sha>.jpg."""
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=92)
    data = buf.getvalue()
    sha = hashlib.sha256(data).hexdigest()
    folder = media_dir / inspection_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{sha}.jpg"
    path.write_bytes(data)
    return Media(inspection_id=inspection_id, kind=kind, path=str(path), sha256=sha)


def to_bgr(img: Image.Image) -> np.ndarray:
    return np.asarray(img)[:, :, ::-1].copy()


def crop_box(cx: float, cy: float, w: int, h: int, frac: float = 0.35) -> list[float]:
    """Normalised square-ish box of `frac` x the short side around (cx, cy), kept inside the image."""
    side = frac * min(w, h)
    bw, bh = side / w, side / h
    x1 = min(max(cx - bw / 2, 0.0), 1 - bw)
    y1 = min(max(cy - bh / 2, 0.0), 1 - bh)
    return [round(x1, 4), round(y1, 4), round(x1 + bw, 4), round(y1 + bh, 4)]


def store_crop(media: Media, box: list[float], media_dir: Path) -> Media:
    """Zoom photo for a damage: the box (normalised x1,y1,x2,y2) of an already stored image."""
    img = Image.open(media.path).convert("RGB")
    w, h = img.size
    x1, y1, x2, y2 = (min(max(v, 0.0), 1.0) for v in box)
    if x2 - x1 < 0.02 or y2 - y1 < 0.02:
        x1, y1, x2, y2 = crop_box((x1 + x2) / 2, (y1 + y2) / 2, w, h)
    crop = img.crop((int(x1 * w), int(y1 * h), int(x2 * w), int(y2 * h)))
    return store(crop, media_dir, media.inspection_id, "damage")


def store_marked(media: Media, box: list[float], media_dir: Path) -> Media:
    """Overview photo for a damage: a copy of the frame with a red circle around the box (the
    frame itself stays clean for the video strip)."""
    img = Image.open(media.path).convert("RGB")
    w, h = img.size
    x1, y1, x2, y2 = (min(max(v, 0.0), 1.0) for v in box)
    cx, cy = (x1 + x2) / 2 * w, (y1 + y2) / 2 * h
    short = min(w, h)
    rx = max((x2 - x1) * w * 0.65, 0.06 * short)  # a little larger than the box, never a dot
    ry = max((y2 - y1) * h * 0.65, 0.06 * short)
    ImageDraw.Draw(img).ellipse((cx - rx, cy - ry, cx + rx, cy + ry), outline=(230, 30, 30),
                                width=max(3, round(0.008 * short)))
    return store(img, media_dir, media.inspection_id, "damage")
