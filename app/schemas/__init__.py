"""Pydantic DTO-схемы (Create / Update / Response)."""

from app.schemas.account import (
    AccountCreate,
    AccountResponse,
    AccountUpdate,
)
from app.schemas.category import (
    CategoryCreate,
    CategoryResponse,
    CategoryUpdate,
)
from app.schemas.common import ErrorDetail, ErrorResponse

__all__ = [
    "AccountCreate",
    "AccountUpdate",
    "AccountResponse",
    "CategoryCreate",
    "CategoryUpdate",
    "CategoryResponse",
    "ErrorDetail",
    "ErrorResponse",
]
