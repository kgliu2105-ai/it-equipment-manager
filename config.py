import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


class Config:
    SECRET_KEY = os.environ.get("IP_MANAGER_SECRET_KEY", "local-dev-change-this-secret")
    DATABASE = Path(os.environ.get("IP_MANAGER_DATABASE") or BASE_DIR / "instance" / "ip_manager.sqlite3")
    INITIAL_ADMIN_USERNAME = os.environ.get("IP_MANAGER_ADMIN_USERNAME", "admin")
    INITIAL_ADMIN_PASSWORD = os.environ.get("IP_MANAGER_ADMIN_PASSWORD", "ChangeMe123!")
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
