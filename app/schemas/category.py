"""Pydantic-схемы для сущности «Категория»."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import CategoryType


def _clean_name(value: str) -> str:
    """Убрать пробелы по краям и запретить пустое название."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Название не может быть пустым")
    return cleaned


class CategoryBase(BaseModel):
    """Общие поля категории."""

    name: str = Field(min_length=1, max_length=100, description="Название категории")
    type: CategoryType = Field(description="Тип категории: income или expense")
    parent_id: int | None = Field(default=None, description="Id родительской категории")
    is_active: bool = Field(default=True, description="Признак активности категории")

    @field_validator("name")
    @classmethod
    def _validate_name(cls, value: str) -> str:
        return _clean_name(value)


class CategoryCreate(CategoryBase):
    """DTO создания категории."""


class CategoryUpdate(BaseModel):
    """DTO частичного обновления категории (все поля опциональны)."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    type: CategoryType | None = None
    parent_id: int | None = None
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def _validate_name(cls, value: str | None) -> str | None:
        return None if value is None else _clean_name(value)


class CategoryResponse(CategoryBase):
    """DTO ответа по категории."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
