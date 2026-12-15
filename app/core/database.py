"""Подключение к базе данных SQLite, сессии и инициализация схемы."""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    """Базовый декларативный класс для всех ORM-моделей."""


# check_same_thread=False нужен, т.к. Uvicorn обслуживает запросы в отдельных потоках.
_connect_args = {"check_same_thread": False} if settings.is_sqlite else {}

engine = create_engine(
    settings.database_url,
    connect_args=_connect_args,
    echo=False,
    future=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
    class_=Session,
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI-зависимость: выдаёт сессию БД и гарантированно её закрывает."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Создать все таблицы по метаданным моделей (если их ещё нет)."""
    # Импорт регистрирует все модели в Base.metadata.
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
