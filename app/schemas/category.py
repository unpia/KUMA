"""Pydantic-схемы для сущности «Категория»."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import CategoryType


class CategoryBase(BaseModel):
    """Общие поля категории."""

    name: str = Field(min_length=1, max_length=100, description="Название категории")
    type: CategoryType = Field(description="Тип категории: income или expense")
    parent_id: int | None = Field(default=None, description="Id родительской категории")
    is_active: bool = Field(default=True, description="Признак активности категории")


class CategoryCreate(CategoryBase):
    """DTO создания категории."""


class CategoryUpdate(BaseModel):
    """DTO частичного обновления категории (все поля опциональны)."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    type: CategoryType | None = None
    parent_id: int | None = None
    is_active: bool | None = None


class CategoryResponse(CategoryBase):
    """DTO ответа по категории."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
