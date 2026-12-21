"""Бизнес-логика аналитики: сводка доходов/расходов и разбивка по категориям."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app.models.enums import TransactionType
from app.repositories.analytics import AnalyticsRepository
from app.schemas.analytics import AnalyticsSummary, CategoryExpense
from app.services.money import to_money

_HUNDRED = Decimal("100")
_PERCENT_QUANT = Decimal("0.01")
UNCATEGORIZED = "Без категории"


class AnalyticsService:
    """Расчёт аналитических показателей по операциям за период."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = AnalyticsRepository(db)

    def summary(
        self,
        *,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> AnalyticsSummary:
        """Сводка за период: доходы, расходы, чистый итог и доли по категориям."""
        totals = self.repo.totals_by_type(date_from=date_from, date_to=date_to)
        income = to_money(totals.get(TransactionType.INCOME, Decimal("0")))
        expense = to_money(totals.get(TransactionType.EXPENSE, Decimal("0")))
        net = to_money(income - expense)

        breakdown: list[CategoryExpense] = []
        # Если расходов нет — список пустой (без деления на ноль).
        if expense > 0:
            for category_id, name, total in self.repo.expense_by_category(
                date_from=date_from, date_to=date_to
            ):
                amount = to_money(total)
                share = (amount / expense * _HUNDRED).quantize(
                    _PERCENT_QUANT, rounding=ROUND_HALF_UP
                )
                breakdown.append(
                    CategoryExpense(
                        category_id=category_id,
                        category_name=name or UNCATEGORIZED,
                        amount=float(amount),
                        share_percent=float(share),
                    )
                )

        return AnalyticsSummary(
            date_from=date_from,
            date_to=date_to,
            total_income=float(income),
            total_expense=float(expense),
            net=float(net),
            expense_by_category=breakdown,
        )
