"""Базовый репозиторий с общими операциями над сессией SQLAlchemy."""

from typing import Generic, TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import Base

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    """Обёртка над Session для типовых CRUD-операций."""

    model: type[ModelType]

    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, obj_id: int) -> ModelType | None:
        """Найти запись по первичному ключу."""
        return self.db.get(self.model, obj_id)

    def list(self) -> list[ModelType]:
        """Вернуть все записи."""
        return list(self.db.execute(select(self.model)).scalars().all())

    def add(self, obj: ModelType) -> ModelType:
        """Добавить запись и получить сгенерированные БД поля."""
        self.db.add(obj)
        self.db.flush()
        self.db.refresh(obj)
        return obj

    def delete(self, obj: ModelType) -> None:
        """Пометить запись на удаление."""
        self.db.delete(obj)
        self.db.flush()

    def commit(self) -> None:
        """Зафиксировать транзакцию."""
        self.db.commit()

    def rollback(self) -> None:
        """Откатить транзакцию."""
        self.db.rollback()
