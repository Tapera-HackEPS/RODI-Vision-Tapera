"""Upload validation: size cap, real image decode (HEIC too), EXIF stripped, stored by hash."""
from __future__ import annotations

import hashlib
import io
from pathlib import Path

import numpy as np
import pillow_heif
from fastapi import HTTPException, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

from app.models import Media

pillow_heif.register_heif_opener()


async def read_image(file: UploadFile, max_mb: int) -> Image.Image:
    data = await file.read(max_mb * 1024 * 1024 + 1)
    if len(data) > max_mb * 1024 * 1024:
        raise HTTPException(413, f"La foto supera {max_mb} MB: haz otra con menos resolución.")
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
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
