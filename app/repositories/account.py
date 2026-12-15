"""Репозиторий счетов."""

from sqlalchemy import func, or_, select

from app.models.account import Account
from app.models.transaction import Transaction
from app.repositories.base import BaseRepository


class AccountRepository(BaseRepository[Account]):
    """SQL-запросы по таблице accounts."""

    model = Account

    def list(self, *, only_active: bool = False) -> list[Account]:
        stmt = select(Account)
        if only_active:
            stmt = stmt.where(Account.is_active.is_(True))
        stmt = stmt.order_by(Account.name, Account.id)
        return list(self.db.execute(stmt).scalars().all())

    def get_by_name(self, name: str) -> Account | None:
        """Найти счёт по названию без учёта регистра (сравнение в Python).

        SQLite `lower()` не понижает регистр кириллицы, поэтому используем Python.
        """
        target = name.strip().lower()
        for account in self.db.execute(select(Account)).scalars().all():
            if account.name.strip().lower() == target:
                return account
        return None

    def has_transactions(self, account_id: int) -> bool:
        """Есть ли по счёту операции (как источник или получатель перевода)."""
        stmt = select(func.count()).select_from(Transaction).where(
            or_(
                Transaction.account_id == account_id,
                Transaction.target_account_id == account_id,
            )
        )
        return (self.db.execute(stmt).scalar_one() or 0) > 0
