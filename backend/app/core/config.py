from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(BASE_DIR / ".env"), extra="ignore")

    app_name: str = "NIHON"
    database_url: str = f"sqlite:///{BASE_DIR / 'nihon.db'}"
    jwt_secret: str = "dev-only-change-me-please-32-bytes-min"
    access_ttl_min: int = 15
    refresh_ttl_days: int = 30
    cookie_secure: bool = False  # false on http://localhost
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    openrouter_api_key: str = ""
    openrouter_model: str = "openai/gpt-4o-mini"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    llm_timeout_s: float = 12.0
    serve_unreviewed: bool = True  # N4-N1 lessons are beta until reviewed; set false in production
    google_tts_api_key: str = ""  # optional; without it the free edge-tts voice is used
    plans_per_hour: int = 5
    chat_per_min: int = 20
    chat_per_day: int = 200


settings = Settings()
