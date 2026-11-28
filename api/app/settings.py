from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class ApiSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file="infra/.env", extra="ignore")

    db_path: Path = Path("data/rodi.db")
    media_dir: Path = Path("media")
    max_upload_mb: int = 15
    cors_origins: list[str] = ["http://localhost:5173"]
    ocr_engine: str = "rapid"
