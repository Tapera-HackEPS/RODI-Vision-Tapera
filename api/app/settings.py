from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class ApiSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file="infra/.env", extra="ignore")

    db_path: Path = Path("data/rodi.db")
    media_dir: Path = Path("media")
    max_upload_mb: int = 15
    max_video_mb: int = 300
    # Auth0 (off when either is empty): tenant domain and the API identifier (audience).
    auth0_domain: str = ""
    auth0_audience: str = ""
    auth0_dashboard_permission: str = "read:dashboard"  # empty = any signed-in user sees /d
    cors_origins: list[str] = ["http://localhost:5173"]
