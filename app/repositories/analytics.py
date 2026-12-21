"""Репозиторий аналитики: агрегация операций по типам и категориям."""

from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.enums import TransactionType
from app.models.transaction import Transaction


class AnalyticsRepository:
    """Агрегирующие SQL-запросы по таблице transactions."""

    def __init__(self, db: Session) -> None:
        self.db = db

    @staticmethod
    def _apply_period(
        stmt: Select,
        date_from: date | None,
        date_to: date | None,
    ) -> Select:
        """Добавить фильтр по периоду (границы включительно)."""
        if date_from is not None:
            stmt = stmt.where(Transaction.occurred_at >= datetime.combine(date_from, time.min))
        if date_to is not None:
            stmt = stmt.where(Transaction.occurred_at <= datetime.combine(date_to, time.max))
        return stmt

    def totals_by_type(
        self,
        *,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> dict[TransactionType, Decimal]:
        """Суммы операций в разрезе типов за период."""
        stmt = select(
            Transaction.type,
            func.coalesce(func.sum(Transaction.amount), 0),
        ).group_by(Transaction.type)
        stmt = self._apply_period(stmt, date_from, date_to)

        result: dict[TransactionType, Decimal] = {}
        for tx_type, total in self.db.execute(stmt).all():
            result[tx_type] = Decimal(str(total or 0))
        return result

    def expense_by_category(
        self,
        *,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[tuple[int | None, str | None, Decimal]]:
        """Суммы расходов по категориям за период (по убыванию суммы)."""
        stmt = (
            select(
                Transaction.category_id,
                Category.name,
                func.coalesce(func.sum(Transaction.amount), 0),
            )
            .join(Category, Category.id == Transaction.category_id, isouter=True)
            .where(Transaction.type == TransactionType.EXPENSE)
            .group_by(Transaction.category_id, Category.name)
            .order_by(func.sum(Transaction.amount).desc())
        )
        stmt = self._apply_period(stmt, date_from, date_to)

        return [
            (row[0], row[1], Decimal(str(row[2] or 0)))
            for row in self.db.execute(stmt).all()
        ]
