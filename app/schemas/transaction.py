"""Pydantic-схемы для сущности «Операция» (доход/расход)."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import TransactionType
from app.schemas.budget import BudgetUsage


def _reject_transfer(value: TransactionType | None) -> TransactionType | None:
    """Запретить тип transfer в эндпоинтах операций (для этого есть /transfers)."""
    if value == TransactionType.TRANSFER:
        raise ValueError("Для переводов используйте эндпоинт /api/v1/transfers")
    return value


class TransactionCreate(BaseModel):
    """DTO создания операции (доход или расход)."""

    account_id: int = Field(description="Id счёта")
    category_id: int | None = Field(default=None, description="Id категории (опционально)")
    type: TransactionType = Field(description="Тип операции: income или expense")
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2, description="Сумма (> 0)")
    description: str | None = Field(default=None, max_length=255, description="Описание")
    occurred_at: datetime | None = Field(default=None, description="Дата и время операции")

    @field_validator("type")
    @classmethod
    def _validate_type(cls, value: TransactionType) -> TransactionType:
        return _reject_transfer(value)


class TransactionUpdate(BaseModel):
    """DTO частичного обновления операции (все поля опциональны)."""

    account_id: int | None = None
    category_id: int | None = None
    type: TransactionType | None = None
    amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    description: str | None = Field(default=None, max_length=255)
    occurred_at: datetime | None = None

    @field_validator("type")
    @classmethod
    def _validate_type(cls, value: TransactionType | None) -> TransactionType | None:
        return _reject_transfer(value)


class TransactionResponse(BaseModel):
    """DTO ответа по операции."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    target_account_id: int | None
    category_id: int | None
    type: TransactionType
    amount: float
    description: str | None
    occurred_at: datetime
    created_at: datetime
    updated_at: datetime
    # Расчёт по бюджету месяца операции (только для расходов с заданным лимитом).
    budget: BudgetUsage | None = None
