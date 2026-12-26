"""
app/config.py
-------------
Central configuration for the ThreatWise Flask backend.
All sensitive values and changeable policies are loaded from environment
variables (the .env file), so nothing secret is hard-coded in source code.
"""

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

# Base directory of the backend folder (backend/)
BASE_DIR = Path(__file__).resolve().parent.parent

# Load variables from backend/.env if the file exists
load_dotenv(BASE_DIR / ".env")


def _to_bool(value: str, default: bool = False) -> bool:
    """Convert a string env value like 'true'/'1'/'yes' into a Python bool."""
    if value is None:
        return default
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _parse_age_groups(raw_config: str) -> list[dict]:
    """
    Parse AGE_GROUPS_CONFIG into a list of configurable age-group dicts.

    Format: "code:min_age:max_age:label,..."
    Example: "children:6:12:Children,teens:13:17:Teens,adults:18:59:Adults,seniors:60:120:Seniors"
    """
    default_groups = [
        {"code": "children", "min_age": 6, "max_age": 12, "label": "Children"},
        {"code": "teens", "min_age": 13, "max_age": 17, "label": "Teens"},
        {"code": "adults", "min_age": 18, "max_age": 59, "label": "Adults"},
        {"code": "seniors", "min_age": 60, "max_age": 120, "label": "Seniors"},
    ]
    if not raw_config:
        return default_groups

    parsed = []
    for item in raw_config.split(","):
        parts = [p.strip() for p in item.split(":")]
        if len(parts) != 4:
            continue
        code, min_s, max_s, label = parts
        try:
            min_age = int(min_s)
            max_age = int(max_s)
        except ValueError:
            continue
        if min_age <= max_age:
            parsed.append(
                {
                    "code": code.lower(),
                    "min_age": min_age,
                    "max_age": max_age,
                    "label": label,
                }
            )
    return parsed or default_groups


class Config:
    """Default configuration shared across environments."""

    # Flask core
    SECRET_KEY = os.getenv("SECRET_KEY", "unsafe-dev-key-change-me")
    DEBUG = _to_bool(os.getenv("FLASK_DEBUG", "False"))
    TESTING = False

    # JWT Authentication
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "unsafe-jwt-dev-key-change-me")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        hours=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES_HOURS", "24"))
    )
    # Read JWT tokens from the standard Authorization: Bearer <token> header
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_HEADER_NAME = "Authorization"
    JWT_HEADER_TYPE = "Bearer"

    # MySQL database settings
    DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "threatwise_db")
    DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "5"))

    # CORS settings for React frontend
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:3000,http://localhost:5173",
        ).split(",")
        if origin.strip()
    ]

    # Configurable age groups
    AGE_GROUPS = _parse_age_groups(os.getenv("AGE_GROUPS_CONFIG", ""))

    # Configurable daily lives policy
    DAILY_LIVES_MAX = int(os.getenv("DAILY_LIVES_MAX", "5"))
    # "global" (shared across all games) or "per_game" (separate per game)
    LIVES_SCOPE = os.getenv("LIVES_SCOPE", "global").strip().lower()
    LIVES_RESET_HOUR = int(os.getenv("LIVES_RESET_HOUR", "0"))
    LIVES_RESET_MINUTE = int(os.getenv("LIVES_RESET_MINUTE", "0"))
    LIVES_RESET_TIMEZONE = os.getenv("LIVES_RESET_TIMEZONE", "UTC").strip()
    DEDUCT_LIFE_ON_FAILURE = _to_bool(os.getenv("DEDUCT_LIFE_ON_FAILURE", "True"), True)

    # Scoring policy: "first_completion_only" or "allow_repeat_improvement"
    POINTS_POLICY = os.getenv("POINTS_POLICY", "first_completion_only").strip().lower()

    # Optional internal API key for protected maintenance endpoint POST /api/lives/reset
    INTERNAL_API_KEY = os.getenv("INTERNAL_API_KEY", "").strip()

    # Upload validation (for QR code images)
    UPLOAD_FOLDER = str(BASE_DIR / "uploads")
    MAX_UPLOAD_SIZE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "5"))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_SIZE_MB * 1024 * 1024  # Flask rejects larger uploads automatically
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # Rate limiting
    RATELIMIT_ENABLED = _to_bool(os.getenv("RATELIMIT_ENABLED", "True"), True)
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_HEADERS_ENABLED = True


class TestConfig(Config):
    """Configuration used by automated pytest tests."""

    TESTING = True
    DEBUG = False
    RATELIMIT_ENABLED = False
    JWT_SECRET_KEY = "test-jwt-secret-key-at-least-32-bytes-long!"
    SECRET_KEY = "test-flask-secret-key-at-least-32-bytes-long!"
    INTERNAL_API_KEY = "test-internal-key"
    DAILY_LIVES_MAX = 5
    LIVES_SCOPE = "global"
    LIVES_RESET_HOUR = 0
    LIVES_RESET_MINUTE = 0
    LIVES_RESET_TIMEZONE = "UTC"
