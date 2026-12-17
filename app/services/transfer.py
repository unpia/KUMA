"""Бизнес-логика по переводам между счетами (атомарно, в одной транзакции БД)."""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.account import Account
from app.models.enums import TransactionType
from app.models.transaction import Transaction
from app.repositories.account import AccountRepository
from app.repositories.transaction import TransactionRepository
from app.schemas.transfer import TransferCreate
from app.services.money import to_money


class TransferService:
    """Атомарный перевод суммы между двумя счетами."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = TransactionRepository(db)
        self.account_repo = AccountRepository(db)

    def _get_account(self, account_id: int) -> Account:
        account = self.account_repo.get(account_id)
        if account is None:
            raise NotFoundError("Счёт не найден", code="account_not_found")
        return account

    def create_transfer(self, data: TransferCreate) -> Transaction:
        if data.from_account_id == data.to_account_id:
            raise ConflictError(
                "Счёт-источник и счёт-получатель совпадают",
                code="same_account_transfer",
            )

        source = self._get_account(data.from_account_id)
        target = self._get_account(data.to_account_id)
        amount = to_money(data.amount)

        if to_money(source.balance) < amount:
            raise ConflictError(
                "Недостаточно средств для перевода",
                code="insufficient_funds",
                details={"account_id": source.id, "balance": str(source.balance)},
            )

        # Списываем и зачисляем в памяти, затем фиксируем одну транзакцию БД.
        source.balance = to_money(source.balance - amount)
        target.balance = to_money(target.balance + amount)

        kwargs: dict = {
            "account_id": source.id,
            "target_account_id": target.id,
            "type": TransactionType.TRANSFER,
            "amount": amount,
            "description": data.description,
        }
        if data.occurred_at is not None:
            kwargs["occurred_at"] = data.occurred_at

        transaction = Transaction(**kwargs)
        try:
            self.repo.add(transaction)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        return transaction
