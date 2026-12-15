"""Общие Pydantic-схемы (единый формат ошибок и служебные ответы)."""

from typing import Any

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Тело ошибки в едином формате."""

    code: str = Field(description="Машиночитаемый код ошибки")
    message: str = Field(description="Человекочитаемое сообщение")
    details: Any | None = Field(default=None, description="Дополнительные детали (опционально)")


class ErrorResponse(BaseModel):
    """Обёртка ответа об ошибке."""

    error: ErrorDetail
