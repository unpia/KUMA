"""Репозиторий бюджетов (месячных лимитов по категориям)."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select

from app.models.budget import Budget
from app.models.enums import TransactionType
from app.models.transaction import Transaction
from app.repositories.base import BaseRepository


def month_bounds(year: int, month: int) -> tuple[datetime, datetime]:
    """Границы месяца как [начало, начало следующего) для фильтра по дате."""
    start = datetime(year, month, 1)
    end = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)
    return start, end


class BudgetRepository(BaseRepository[Budget]):
    """SQL-запросы по таблице budgets."""

    model = Budget

    def list(
        self,
        *,
        year: int | None = None,
        month: int | None = None,
        category_id: int | None = None,
    ) -> list[Budget]:
        stmt = select(Budget)
        if year is not None:
            stmt = stmt.where(Budget.year == year)
        if month is not None:
            stmt = stmt.where(Budget.month == month)
        if category_id is not None:
            stmt = stmt.where(Budget.category_id == category_id)
        stmt = stmt.order_by(Budget.year.desc(), Budget.month.desc(), Budget.id)
        return list(self.db.execute(stmt).scalars().all())

    def get_by_category_and_period(self, category_id: int, year: int, month: int) -> Budget | None:
        """Найти бюджет по категории и месяцу (ключ уникальности)."""
        stmt = select(Budget).where(
            Budget.category_id == category_id,
            Budget.year == year,
            Budget.month == month,
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def sum_spent(
        self,
        category_id: int,
        year: int,
        month: int,
        *,
        exclude_transaction_id: int | None = None,
    ) -> Decimal:
        """Сумма расходов по категории за месяц (без указанной операции, если задана)."""
        start, end = month_bounds(year, month)
        stmt = select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.type == TransactionType.EXPENSE,
            Transaction.category_id == category_id,
            Transaction.occurred_at >= start,
            Transaction.occurred_at < end,
        )
        if exclude_transaction_id is not None:
            stmt = stmt.where(Transaction.id != exclude_transaction_id)
        value = self.db.execute(stmt).scalar_one()
        return Decimal(str(value or 0))
