"""Бизнес-логика по шаблонам регулярных операций и их применению."""

from datetime import datetime, time

from sqlalchemy.orm import Session

from app.core.exceptions import BusinessRuleError, NotFoundError
from app.models.enums import TransactionType
from app.models.recurring_template import RecurringTemplate
from app.models.transaction import Transaction
from app.repositories.account import AccountRepository
from app.repositories.category import CategoryRepository
from app.repositories.template import RecurringTemplateRepository
from app.schemas.template import RecurringTemplateCreate, RecurringTemplateUpdate
from app.schemas.transaction import TransactionCreate
from app.schemas.transfer import TransferCreate
from app.services.money import to_money
from app.services.transaction import TransactionService
from app.services.transfer import TransferService

# Поля, которые можно обновлять напрямую (без приведения типов).
_DIRECT_FIELDS = (
    "name",
    "account_id",
    "target_account_id",
    "category_id",
    "type",
    "description",
    "interval",
    "next_run_date",
    "is_active",
)


class RecurringTemplateService:
    """CRUD шаблонов и создание реальной операции по шаблону (apply)."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = RecurringTemplateRepository(db)
        self.account_repo = AccountRepository(db)
        self.category_repo = CategoryRepository(db)

    # --- Вспомогательные методы -------------------------------------------------

    def _ensure_account(self, account_id: int) -> None:
        if self.account_repo.get(account_id) is None:
            raise NotFoundError("Счёт не найден", code="account_not_found")

    def _validate(
        self,
        *,
        account_id: int,
        target_account_id: int | None,
        category_id: int | None,
        tx_type: TransactionType,
    ) -> None:
        """Проверить корректность ссылок шаблона."""
        self._ensure_account(account_id)
        if target_account_id is not None:
            self._ensure_account(target_account_id)
        if tx_type == TransactionType.TRANSFER and target_account_id is None:
            raise BusinessRuleError(
                "Для шаблона-перевода укажите счёт-получатель",
                code="transfer_no_target",
            )
        if category_id is not None:
            category = self.category_repo.get(category_id)
            if category is None:
                raise NotFoundError("Категория не найдена", code="category_not_found")
            if tx_type != TransactionType.TRANSFER and category.type.value != tx_type.value:
                raise BusinessRuleError(
                    "Тип категории не соответствует типу операции",
                    code="category_type_mismatch",
                )

    # --- Чтение -----------------------------------------------------------------

    def list_templates(
        self,
        *,
        only_active: bool = False,
        account_id: int | None = None,
    ) -> list[RecurringTemplate]:
        return self.repo.list(only_active=only_active, account_id=account_id)

    def get_template(self, template_id: int) -> RecurringTemplate:
        template = self.repo.get(template_id)
        if template is None:
            raise NotFoundError("Шаблон не найден", code="template_not_found")
        return template

    # --- Изменение --------------------------------------------------------------

    def create_template(self, data: RecurringTemplateCreate) -> RecurringTemplate:
        self._validate(
            account_id=data.account_id,
            target_account_id=data.target_account_id,
            category_id=data.category_id,
            tx_type=data.type,
        )
        template = RecurringTemplate(
            name=data.name.strip(),
            account_id=data.account_id,
            target_account_id=data.target_account_id,
            category_id=data.category_id,
            type=data.type,
            amount=to_money(data.amount),
            description=data.description,
            interval=data.interval,
            next_run_date=data.next_run_date,
            is_active=data.is_active,
        )
        self.repo.add(template)
        self.repo.commit()
        return template

    def update_template(
        self, template_id: int, data: RecurringTemplateUpdate
    ) -> RecurringTemplate:
        template = self.get_template(template_id)
        changes = data.model_dump(exclude_unset=True)

        new_type = changes.get("type") or template.type
        new_account_id = changes.get("account_id") or template.account_id
        new_target_id = changes.get("target_account_id", template.target_account_id)
        new_category_id = changes.get("category_id", template.category_id)

        self._validate(
            account_id=new_account_id,
            target_account_id=new_target_id,
            category_id=new_category_id,
            tx_type=new_type,
        )

        for field in _DIRECT_FIELDS:
            if field in changes:
                setattr(template, field, changes[field])
        if changes.get("amount") is not None:
            template.amount = to_money(changes["amount"])

        self.repo.commit()
        return template

    def delete_template(self, template_id: int) -> None:
        template = self.get_template(template_id)
        self.repo.delete(template)
        self.repo.commit()

    # --- Применение шаблона ------------------------------------------------------

    def apply_template(self, template_id: int) -> Transaction:
        """Создать реальную операцию по шаблону.

        Использует обычные проверки: неотрицательный баланс счёта и лимиты
        бюджета (80%/100%, блокировка при `is_strict`). Для переводов — атомарно.
        """
        template = self.get_template(template_id)
        occurred_at = datetime.combine(template.next_run_date, time.min)

        if template.type == TransactionType.TRANSFER:
            if template.target_account_id is None:
                raise BusinessRuleError(
                    "Для шаблона-перевода укажите счёт-получатель",
                    code="transfer_no_target",
                )
            transfer = TransferCreate(
                from_account_id=template.account_id,
                to_account_id=template.target_account_id,
                amount=template.amount,
                description=template.description,
                occurred_at=occurred_at,
            )
            return TransferService(self.db).create_transfer(transfer)

        transaction = TransactionCreate(
            account_id=template.account_id,
            category_id=template.category_id,
            type=template.type,
            amount=template.amount,
            description=template.description,
            occurred_at=occurred_at,
        )
        return TransactionService(self.db).create_transaction(transaction)
