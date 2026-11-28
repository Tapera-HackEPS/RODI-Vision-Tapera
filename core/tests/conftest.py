import io

import pytest
from PIL import Image


@pytest.fixture
def jpeg_with_exif_4000px() -> bytes:
    im = Image.new("RGB", (4000, 3000), (120, 120, 120))
    exif = Image.Exif()
    exif[0x010F] = "SyntheticCam"  # Make
    exif[0x0132] = "2026:01:01 00:00:00"  # DateTime
    buf = io.BytesIO()
    im.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()
