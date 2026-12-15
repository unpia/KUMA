"""Бизнес-логика по счетам."""

from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.account import Account
from app.repositories.account import AccountRepository
from app.schemas.account import AccountCreate, AccountUpdate

_MONEY_QUANT = Decimal("0.01")


def _to_money(value: float | Decimal | int) -> Decimal:
    """Привести число к денежному виду (2 знака)."""
    return Decimal(str(value)).quantize(_MONEY_QUANT, rounding=ROUND_HALF_UP)


class AccountService:
    """Операции над счетами с проверкой бизнес-правил."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = AccountRepository(db)

    def list_accounts(self, *, only_active: bool = False) -> list[Account]:
        return self.repo.list(only_active=only_active)

    def get_account(self, account_id: int) -> Account:
        account = self.repo.get(account_id)
        if account is None:
            raise NotFoundError("Счёт не найден", code="account_not_found")
        return account

    def create_account(self, data: AccountCreate) -> Account:
        account = Account(
            name=data.name.strip(),
            type=data.type,
            currency=data.currency.upper(),
            balance=_to_money(data.initial_balance),
            is_active=data.is_active,
        )
        self.repo.add(account)
        self.repo.commit()
        return account

    def update_account(self, account_id: int, data: AccountUpdate) -> Account:
        account = self.get_account(account_id)
        changes = data.model_dump(exclude_unset=True)

        if "name" in changes and changes["name"] is not None:
            account.name = changes["name"].strip()
        if "type" in changes and changes["type"] is not None:
            account.type = changes["type"]
        if "currency" in changes and changes["currency"] is not None:
            account.currency = changes["currency"].upper()
        if "is_active" in changes and changes["is_active"] is not None:
            account.is_active = changes["is_active"]

        self.repo.commit()
        return account

    def delete_account(self, account_id: int) -> None:
        account = self.get_account(account_id)
        if self.repo.has_transactions(account_id):
            raise ConflictError(
                "Нельзя удалить счёт: по нему есть транзакции",
                code="account_has_transactions",
            )
        self.repo.delete(account)
        self.repo.commit()
