"""Application configuration, read from environment variables (.env in development)."""
import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()


def _flag(name: str, default: str = "0") -> bool:
    return os.environ.get(name, default).strip().lower() in {"1", "true", "yes", "on"}


class Config:
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY")

    # Oracle (python-oracledb Thin mode - no Oracle Client install required)
    ORACLE_USER = os.environ.get("ORACLE_USER")
    ORACLE_PASSWORD = os.environ.get("ORACLE_PASSWORD")
    ORACLE_DSN = os.environ.get("ORACLE_DSN", "localhost:1521/FREEPDB1")
    DB_POOL_MIN = int(os.environ.get("DB_POOL_MIN", "1"))
    DB_POOL_MAX = int(os.environ.get("DB_POOL_MAX", "5"))

    # Sessions
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _flag("SESSION_COOKIE_SECURE")
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    PAGE_SIZE = int(os.environ.get("PAGE_SIZE", "15"))
    CSRF_ENABLED = True
