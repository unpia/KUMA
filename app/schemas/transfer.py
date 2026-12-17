"""Pydantic-схемы для переводов между счетами."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class TransferCreate(BaseModel):
    """DTO создания перевода между счетами."""

    from_account_id: int = Field(description="Id счёта-источника")
    to_account_id: int = Field(description="Id счёта-получателя")
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2, description="Сумма (> 0)")
    description: str | None = Field(default=None, max_length=255, description="Описание")
    occurred_at: datetime | None = Field(default=None, description="Дата и время перевода")


class TransferResponse(BaseModel):
    """DTO ответа по переводу."""

    id: int
    from_account_id: int
    to_account_id: int
    amount: float
    description: str | None
    occurred_at: datetime
    created_at: datetime
    updated_at: datetime
