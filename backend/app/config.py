"""Настройки программы. Берутся из переменных окружения или файла .env (префикс MRKG_)."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MRKG_", env_file=ROOT_DIR / ".env", extra="ignore")

    # Для перехода на сервер: MRKG_DATABASE_URL=postgresql+psycopg://user:pass@host/mrkg
    database_url: str = f"sqlite:///{ROOT_DIR / 'data' / 'mrkg.db'}"
    host: str = "127.0.0.1"
    port: int = 8765
    # Папка со собранным интерфейсом (frontend/dist)
    frontend_dist: Path = ROOT_DIR / "frontend" / "dist"
    # Сдвиг кассы по умолчанию для новых МП, мес.
    default_cash_shift: int = 3


settings = Settings()
