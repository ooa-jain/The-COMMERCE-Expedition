"""Application configuration loaded from environment / .env file."""
from __future__ import annotations

import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


class Settings:
    """Strongly-typed view over environment variables."""

    # Mongo
    MONGO_URI: str = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    DB_NAME: str = os.getenv("DB_NAME", "deeksharambh2026")

    # Flask / FastAPI
    SECRET_KEY: str = os.getenv("SECRET_KEY", "change-me")
    DEBUG: bool = os.getenv("FLASK_DEBUG", "0") == "1"

    # Admin credentials (used by the admin dashboard)
    ADMIN_USERNAME: str = os.getenv("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "adminjain")

    # Collections
    RESPONSES_COLLECTION: str = "responses"
    ADMIN_SESSIONS_COLLECTION: str = "admin_sessions"

    # Rate limiting (optional — Redis if set, else in-memory)
    REDIS_URL: str | None = os.getenv("REDIS_URL") or None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()