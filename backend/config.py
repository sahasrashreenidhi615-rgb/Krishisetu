import os

from dotenv import load_dotenv

class Config:
    # Load backend/.env if present (no-op otherwise)
    _ENV_PATH = os.path.join(os.path.dirname(__file__), ".env")
    load_dotenv(dotenv_path=_ENV_PATH, override=False)

    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "change-me-in-production")

    # DB config (defaults per requirement; can be overridden via env/.env)
    MYSQL_HOST = os.environ.get("MYSQL_HOST", "127.0.0.1")
    MYSQL_USER = os.environ.get("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "root")
    MYSQL_DB = os.environ.get("MYSQL_DB", "agriculture_db")
    MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))

    # Backwards-compatible aliases used by db.py.
    DB_HOST ="127.0.0.1"
    DB_USER = "root"
    DB_PASSWORD = "root"
    DB_NAME = "agriculture_db"
    DB_PORT = 3306

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    # SESSION_COOKIE_SECURE = True  # enable behind HTTPS in production

