"""Pydantic-схемы для сущности «Счёт»."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import AccountType


def _clean_name(value: str) -> str:
    """Убрать пробелы по краям и запретить пустое название."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Название не может быть пустым")
    return cleaned


class AccountBase(BaseModel):
    """Общие поля счёта."""

    name: str = Field(min_length=1, max_length=100, description="Название счёта")
    type: AccountType = Field(
        default=AccountType.CASH, description="Тип счёта: cash, card, savings, bank"
    )
    currency: str = Field(default="RUB", min_length=3, max_length=3, description="Валюта (ISO-4217)")
    is_active: bool = Field(default=True, description="Признак активности счёта")

    @field_validator("name")
    @classmethod
    def _validate_name(cls, value: str) -> str:
        return _clean_name(value)


class AccountCreate(AccountBase):
    """DTO создания счёта."""

    initial_balance: float = Field(default=0.0, ge=0, description="Начальный баланс")


class AccountUpdate(BaseModel):
    """DTO частичного обновления счёта (все поля опциональны)."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    type: AccountType | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def _validate_name(cls, value: str | None) -> str | None:
        return None if value is None else _clean_name(value)


class AccountResponse(AccountBase):
    """DTO ответа по счёту."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    balance: float
    created_at: datetime
    updated_at: datetime
