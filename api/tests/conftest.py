import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import create_app
from app.settings import ApiSettings


@pytest.fixture
def settings(tmp_path):
    return ApiSettings(_env_file=None, db_path=tmp_path / "rodi.db", media_dir=tmp_path / "media")


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as c:
        yield c


@pytest.fixture
def jpeg_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (200, 200, 200)).save(buf, "JPEG")
    return buf.getvalue()


@pytest.fixture
def insp(client):
    return client.post("/api/inspections", json={"plate": "1234ABC"}).json()["id"]


@pytest.fixture
def heic_bytes():
    import pillow_heif

    buf = io.BytesIO()
    pillow_heif.from_pillow(Image.new("RGB", (64, 48), (90, 90, 90))).save(buf, quality=50)
    return buf.getvalue()
