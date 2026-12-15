"""Pydantic-схемы для сущности «Счёт»."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import AccountType


class AccountBase(BaseModel):
    """Общие поля счёта."""

    name: str = Field(min_length=1, max_length=100, description="Название счёта")
    type: AccountType = Field(default=AccountType.CASH, description="Тип счёта")
    currency: str = Field(default="RUB", min_length=3, max_length=3, description="Валюта (ISO-4217)")
    is_active: bool = Field(default=True, description="Признак активности счёта")


class AccountCreate(AccountBase):
    """DTO создания счёта."""

    initial_balance: float = Field(default=0.0, ge=0, description="Начальный баланс")


class AccountUpdate(BaseModel):
    """DTO частичного обновления счёта (все поля опциональны)."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    type: AccountType | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    is_active: bool | None = None


class AccountResponse(AccountBase):
    """DTO ответа по счёту."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    balance: float
    created_at: datetime
    updated_at: datetime
