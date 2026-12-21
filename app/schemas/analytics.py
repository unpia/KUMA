"""Pydantic-схемы для аналитики."""

from datetime import date

from pydantic import BaseModel, Field


class CategoryExpense(BaseModel):
    """Доля расходов по одной категории за период."""

    category_id: int | None = Field(description="Id категории (None — операция без категории)")
    category_name: str = Field(description="Название категории")
    amount: float = Field(description="Сумма расходов по категории")
    share_percent: float = Field(description="Доля в общих расходах, % (округлено до 2 знаков)")


class AnalyticsSummary(BaseModel):
    """Сводка за период: доходы, расходы, чистый итог и разбивка по категориям."""

    date_from: date | None = Field(default=None, description="Начало периода (включительно)")
    date_to: date | None = Field(default=None, description="Конец периода (включительно)")
    total_income: float = Field(description="Общий доход за период")
    total_expense: float = Field(description="Общий расход за период")
    net: float = Field(description="Чистый итог (доход − расход)")
    expense_by_category: list[CategoryExpense] = Field(
        default_factory=list,
        description="Разбивка расходов по категориям (пусто, если расходов нет)",
    )
