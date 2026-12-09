"""Application settings, read from environment variables (.env in development)."""
import os

from dotenv import load_dotenv

# Values already set in the environment (e.g. by docker-compose) win over .env.
load_dotenv()


class Config:
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "dev-only-change-me")
    DEBUG = os.environ.get("FLASK_DEBUG", "0") == "1"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # Database (Flask always connects as the restricted application role)
    DB_HOST = os.environ.get("DB_HOST", "localhost")
    DB_PORT = int(os.environ.get("DB_PORT", "5432"))
    DB_NAME = os.environ.get("POSTGRES_DB", "fabersql")
    DB_USER = os.environ.get("DB_USER", "fabersql_app")
    DB_PASSWORD = os.environ.get("FABERSQL_APP_PASSWORD", "")
    DB_POOL_MIN = 1
    DB_POOL_MAX = 10
