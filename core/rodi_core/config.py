from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="infra/.env", extra="ignore")

    allow_external_ai: bool = False
    provider: Literal["none", "mock", "gemini"] = "none"
    gemini_model: str = "gemini-2.5-flash"
    gemini_api_key: SecretStr | None = None
    calib_path: Path | None = None
    coin_calib_path: Path | None = None  # separate fit for the coin method
