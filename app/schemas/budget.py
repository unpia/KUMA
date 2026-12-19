"""Pydantic-схемы для бюджетов (месячных лимитов по категориям)."""

import re
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

BudgetStatus = Literal["ok", "warning", "exceeded"]

# Текст предупреждения при достижении 80% лимита.
WARNING_TEXT = "Достигнуто 80% лимита"

_MONTH_RE = re.compile(r"^(\d{4})-(\d{1,2})$")


def parse_period(value: str) -> tuple[int, int]:
    """Разобрать строку периода «YYYY-MM» в пару (год, месяц)."""
    match = _MONTH_RE.match(value.strip())
    if match is None:
        raise ValueError("Месяц должен быть в формате YYYY-MM")
    year, month = int(match.group(1)), int(match.group(2))
    if not 1 <= month <= 12:
        raise ValueError("Месяц должен быть в диапазоне 1-12")
    return year, month


class BudgetCreate(BaseModel):
    """DTO создания бюджета.

    Период задаётся либо парой `year` + `month` (число 1-12),
    либо строкой `month` в формате «YYYY-MM».
    """

    category_id: int = Field(description="Id категории (только тип expense)")
    year: int | None = Field(default=None, ge=2000, le=2100, description="Год")
    month: int | str = Field(description="Месяц: число 1-12 либо строка «YYYY-MM»")
    limit_amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2, description="Лимит (> 0)")
    is_strict: bool = Field(default=False, description="Блокировать превышение лимита (409)")

    @model_validator(mode="after")
    def _resolve_period(self) -> "BudgetCreate":
        if isinstance(self.month, str):
            self.year, self.month = parse_period(self.month)
        elif self.year is None:
            raise ValueError("Укажите год (year) или месяц в формате «YYYY-MM»")
        if not 1 <= int(self.month) <= 12:
            raise ValueError("Месяц должен быть в диапазоне 1-12")
        return self


class BudgetUpdate(BaseModel):
    """DTO частичного обновления бюджета (период не изменяется)."""

    category_id: int | None = None
    limit_amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    is_strict: bool | None = None


class BudgetUsage(BaseModel):
    """Расчёт использования лимита (встраивается в ответ операции)."""

    budget_id: int
    limit_amount: float
    spent: float
    usage_percent: float
    status: BudgetStatus
    warning: str | None = None


class BudgetResponse(BaseModel):
    """DTO ответа по бюджету с расчётом использования."""

    id: int
    category_id: int
    year: int
    month: int
    limit_amount: float
    is_strict: bool
    spent: float
    usage_percent: float
    status: BudgetStatus
    warning: str | None = None
    created_at: datetime
    updated_at: datetime
