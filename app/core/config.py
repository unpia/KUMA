"""Конфигурация приложения. Значения читаются из переменных окружения и файла .env."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Настройки приложения с значениями по умолчанию."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Общие параметры
    app_name: str = "Expense Platform API"
    app_version: str = "1.0.0"
    api_v1_prefix: str = "/api/v1"
    debug: bool = False

    # База данных (SQLite-файл рядом с программой)
    database_url: str = "sqlite:///./expense_platform.db"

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
