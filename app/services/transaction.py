"""Бизнес-логика по операциям (доход/расход) с пересчётом баланса счёта."""

from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.models.account import Account
from app.models.category import Category
from app.models.enums import TransactionType
from app.models.transaction import Transaction
from app.repositories.account import AccountRepository
from app.repositories.category import CategoryRepository
from app.repositories.transaction import TransactionRepository
from app.schemas.transaction import TransactionCreate, TransactionUpdate
from app.services.money import to_money

# Пара (счёт, изменение баланса).
Effect = tuple[Account, Decimal]


class TransactionService:
    """Операции над доходами/расходами с контролем неотрицательного баланса."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = TransactionRepository(db)
        self.account_repo = AccountRepository(db)
        self.category_repo = CategoryRepository(db)

    # --- Вспомогательные методы -------------------------------------------------

    def _get_account(self, account_id: int) -> Account:
        account = self.account_repo.get(account_id)
        if account is None:
            raise NotFoundError("Счёт не найден", code="account_not_found")
        return account

    def _validate_category(self, category_id: int, tx_type: TransactionType) -> Category:
        category = self.category_repo.get(category_id)
        if category is None:
            raise NotFoundError("Категория не найдена", code="category_not_found")
        if category.type.value != tx_type.value:
            raise BusinessRuleError(
                "Тип категории не соответствует типу операции",
                code="category_type_mismatch",
            )
        return category

    @staticmethod
    def _effects(
        tx_type: TransactionType,
        amount: Decimal,
        account: Account,
        target_account: Account | None = None,
    ) -> list[Effect]:
        """Влияние операции на балансы счетов (положительное — приход)."""
        if tx_type == TransactionType.INCOME:
            return [(account, to_money(amount))]
        if tx_type == TransactionType.EXPENSE:
            return [(account, -to_money(amount))]
        # Перевод: списание с источника, зачисление получателю.
        if target_account is None:
            raise BusinessRuleError("Для перевода не указан счёт-получатель", code="transfer_no_target")
        return [(account, -to_money(amount)), (target_account, to_money(amount))]

    @staticmethod
    def _aggregate(effects: list[Effect]) -> dict[int, Effect]:
        """Свернуть изменения по конкретному счёту (ключ — id счёта)."""
        result: dict[int, Effect] = {}
        for account, delta in effects:
            if account.id in result:
                acc, total = result[account.id]
                result[account.id] = (acc, total + delta)
            else:
                result[account.id] = (account, delta)
        return result

    def _apply_net(self, net: dict[int, Effect]) -> None:
        """Проверить и применить суммарное изменение балансов (атомарно в памяти)."""
        for account, delta in net.values():
            resulting = to_money(account.balance + delta)
            if resulting < 0:
                raise ConflictError(
                    f"Недостаточно средств на счёте «{account.name}»",
                    code="insufficient_funds",
                    details={"account_id": account.id, "balance": str(resulting)},
                )
        for account, delta in net.values():
            account.balance = to_money(account.balance + delta)

    # --- Чтение -----------------------------------------------------------------

    def list_transactions(
        self,
        *,
        account_id: int | None = None,
        category_id: int | None = None,
        transaction_type: TransactionType | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[Transaction]:
        return self.repo.list(
            account_id=account_id,
            category_id=category_id,
            transaction_type=transaction_type,
            date_from=date_from,
            date_to=date_to,
        )

    def get_transaction(self, transaction_id: int) -> Transaction:
        transaction = self.repo.get(transaction_id)
        if transaction is None:
            raise NotFoundError("Операция не найдена", code="transaction_not_found")
        return transaction

    # --- Изменение --------------------------------------------------------------

    def create_transaction(self, data: TransactionCreate) -> Transaction:
        account = self._get_account(data.account_id)
        if data.category_id is not None:
            self._validate_category(data.category_id, data.type)

        effects = self._effects(data.type, data.amount, account)
        self._apply_net(self._aggregate(effects))

        kwargs: dict = {
            "account_id": account.id,
            "category_id": data.category_id,
            "type": data.type,
            "amount": to_money(data.amount),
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

    def update_transaction(self, transaction_id: int, data: TransactionUpdate) -> Transaction:
        transaction = self.get_transaction(transaction_id)
        if transaction.type == TransactionType.TRANSFER:
            raise BusinessRuleError(
                "Перевод нельзя редактировать через эндпоинт операций",
                code="transfer_not_editable",
            )

        changes = data.model_dump(exclude_unset=True)

        new_type = changes.get("type") or transaction.type
        new_amount = to_money(changes.get("amount") or transaction.amount)
        new_account_id = changes.get("account_id") or transaction.account_id
        new_account = self._get_account(new_account_id)

        if "category_id" in changes:
            new_category_id = changes["category_id"]
        else:
            new_category_id = transaction.category_id
        if new_category_id is not None:
            self._validate_category(new_category_id, new_type)

        # Откат старого влияния и применение нового — одним суммарным изменением.
        old_effects = self._effects(transaction.type, transaction.amount, transaction.account)
        new_effects = self._effects(new_type, new_amount, new_account)
        net = self._aggregate(
            [(acc, -delta) for acc, delta in old_effects] + new_effects
        )
        self._apply_net(net)

        transaction.type = new_type
        transaction.account_id = new_account.id
        transaction.category_id = new_category_id
        transaction.amount = new_amount
        if "description" in changes:
            transaction.description = changes["description"]
        if changes.get("occurred_at") is not None:
            transaction.occurred_at = changes["occurred_at"]

        try:
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        return transaction

    def delete_transaction(self, transaction_id: int) -> None:
        transaction = self.get_transaction(transaction_id)

        effects = self._effects(
            transaction.type,
            transaction.amount,
            transaction.account,
            transaction.target_account,
        )
        # Удаление = обратное влияние на балансы.
        net = self._aggregate([(acc, -delta) for acc, delta in effects])
        self._apply_net(net)

        try:
            self.repo.delete(transaction)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
