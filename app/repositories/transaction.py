"""Репозиторий операций (доходы, расходы, переводы)."""

from datetime import date, datetime, time

from sqlalchemy import or_, select

from app.models.enums import TransactionType
from app.models.transaction import Transaction
from app.repositories.base import BaseRepository


class TransactionRepository(BaseRepository[Transaction]):
    """SQL-запросы по таблице transactions."""

    model = Transaction

    def list(
        self,
        *,
        account_id: int | None = None,
        category_id: int | None = None,
        transaction_type: TransactionType | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[Transaction]:
        stmt = select(Transaction)
        if account_id is not None:
            # Учитываем счёт и как источник операции, и как получателя перевода.
            stmt = stmt.where(
                or_(
                    Transaction.account_id == account_id,
                    Transaction.target_account_id == account_id,
                )
            )
        if category_id is not None:
            stmt = stmt.where(Transaction.category_id == category_id)
        if transaction_type is not None:
            stmt = stmt.where(Transaction.type == transaction_type)
        if date_from is not None:
            stmt = stmt.where(Transaction.occurred_at >= datetime.combine(date_from, time.min))
        if date_to is not None:
            stmt = stmt.where(Transaction.occurred_at <= datetime.combine(date_to, time.max))
        stmt = stmt.order_by(Transaction.occurred_at.desc(), Transaction.id.desc())
        return list(self.db.execute(stmt).scalars().all())
