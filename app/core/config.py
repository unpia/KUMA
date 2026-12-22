"""Конфигурация приложения. Значения читаются из переменных окружения и файла .env."""

import sys
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def app_base_dir() -> Path:
    """Каталог приложения.

    Из замороженного .exe (PyInstaller) — каталог рядом с самим исполняемым файлом
    (``Path(sys.executable).parent``), а НЕ временный каталог распаковки ``_MEIPASS``.
    Тогда база данных и ``.env`` создаются/читаются рядом с .exe и сохраняются
    между запусками. Из исходников — корень проекта.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def default_database_url() -> str:
    """Абсолютный sqlite-URL: файл БД рядом с .exe (или в корне проекта)."""
    db_path = app_base_dir() / "expense_platform.db"
    # as_posix() даёт прямые слэши — корректный sqlite-URL на Windows.
    return f"sqlite:///{db_path.as_posix()}"


class Settings(BaseSettings):
    """Настройки приложения с значениями по умолчанию."""

    model_config = SettingsConfigDict(
        env_file=str(app_base_dir() / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Общие параметры
    app_name: str = "Expense Platform API"
    app_version: str = "1.0.0"
    api_v1_prefix: str = "/api/v1"
    debug: bool = False

    # База данных (SQLite-файл рядом с программой/исполняемым файлом)
    database_url: str = default_database_url()

    # Сетевые параметры backend
    host: str = "127.0.0.1"
    port: int = 8000
    log_level: str = "info"

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def base_url(self) -> str:
        """Базовый адрес backend для HTTP-клиента UI."""
        return f"http://{self.host}:{self.port}"


@lru_cache
def get_settings() -> Settings:
    """Вернуть единственный экземпляр настроек (кешируется)."""
    return Settings()


settings = get_settings()
