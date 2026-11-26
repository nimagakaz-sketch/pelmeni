from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Telegram Bot & Mini App
    bot_token: str = ""
    webapp_url: str = "http://localhost:5173"
    bot_use_webhook: bool = False
    bot_webhook_url: str = ""

    # Database
    database_url: str = "sqlite+aiosqlite:///./airfryer.db"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Scheduler & Timezone
    timezone: str = "Europe/Moscow"
    daily_scrape_hour: int = 0
    daily_scrape_minute: int = 0
    morning_digest_hour: int = 8
    morning_digest_minute: int = 30

    # Media Storage
    media_dir: Path = Path("./media")
    media_base_url: str = "/media"

    # LLM Normalization & Nutrition (optional)
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"

    # Store Price Parsers
    price_city: str = "Москва"
    price_cache_ttl_hours: int = 24
    http_proxy: str = ""

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: List[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
