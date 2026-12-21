"""Pydantic-схемы для шаблонов регулярных операций."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import RecurringInterval, TransactionType


def _clean_name(value: str) -> str:
    """Убрать пробелы по краям и запретить пустое название."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Название не может быть пустым")
    return cleaned


class RecurringTemplateBase(BaseModel):
    """Общие поля шаблона регулярной операции."""

    name: str = Field(min_length=1, max_length=100, description="Название шаблона")
    account_id: int = Field(description="Id счёта операции")
    target_account_id: int | None = Field(
        default=None, description="Id счёта-получателя (только для переводов)"
    )
    category_id: int | None = Field(default=None, description="Id категории (опционально)")
    type: TransactionType = Field(description="Тип операции: income, expense или transfer")
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2, description="Сумма (> 0)")
    description: str | None = Field(default=None, max_length=255, description="Описание")
    interval: RecurringInterval = Field(
        default=RecurringInterval.MONTHLY, description="Периодичность: daily, weekly, monthly"
    )
    next_run_date: date = Field(description="Дата следующего запуска")
    is_active: bool = Field(default=True, description="Активен ли шаблон")

    @field_validator("name")
    @classmethod
    def _validate_name(cls, value: str) -> str:
        return _clean_name(value)


class RecurringTemplateCreate(RecurringTemplateBase):
    """DTO создания шаблона."""


class RecurringTemplateUpdate(BaseModel):
    """DTO частичного обновления шаблона (все поля опциональны)."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    account_id: int | None = None
    target_account_id: int | None = None
    category_id: int | None = None
    type: TransactionType | None = None
    amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    description: str | None = Field(default=None, max_length=255)
    interval: RecurringInterval | None = None
    next_run_date: date | None = None
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def _validate_name(cls, value: str | None) -> str | None:
        return None if value is None else _clean_name(value)


class RecurringTemplateResponse(RecurringTemplateBase):
    """DTO ответа по шаблону."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    # Сумма отдаётся как float (как в ответах операций и бюджетов).
    amount: float
    created_at: datetime
    updated_at: datetime
