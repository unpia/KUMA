"""Бизнес-логика по бюджетам (месячным лимитам) и расчёт статуса лимита."""

from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.models.budget import Budget
from app.models.category import Category
from app.models.enums import CategoryType
from app.repositories.budget import BudgetRepository
from app.repositories.category import CategoryRepository
from app.schemas.budget import (
    WARNING_TEXT,
    BudgetCreate,
    BudgetResponse,
    BudgetStatus,
    BudgetUpdate,
    BudgetUsage,
)
from app.services.money import to_money

_HUNDRED = Decimal("100")
_PERCENT_QUANT = Decimal("0.01")
# Порог предупреждения (включительно) и порог превышения (строго больше).
WARNING_THRESHOLD = Decimal("80")
EXCEEDED_THRESHOLD = Decimal("100")


def status_for(percent: Decimal) -> BudgetStatus:
    """Определить статус лимита по проценту использования.

    ok — менее 80%; warning — 80%..100% включительно; exceeded — более 100%.
    """
    if percent > EXCEEDED_THRESHOLD:
        return "exceeded"
    if percent >= WARNING_THRESHOLD:
        return "warning"
    return "ok"


class BudgetService:
    """Операции над бюджетами и расчёт расхода/статуса лимита."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = BudgetRepository(db)
        self.category_repo = CategoryRepository(db)

    # --- Вспомогательное --------------------------------------------------------

    def _get_expense_category(self, category_id: int) -> Category:
        """Проверить, что категория существует и имеет тип expense."""
        category = self.category_repo.get(category_id)
        if category is None:
            raise NotFoundError("Категория не найдена", code="category_not_found")
        if category.type != CategoryType.EXPENSE:
            raise BusinessRuleError(
                "Бюджет можно задать только для категории расходов (expense)",
                code="budget_category_not_expense",
            )
        return category

    def _build_usage(self, budget: Budget, spent: Decimal) -> BudgetUsage:
        """Собрать расчёт использования лимита для заданной потраченной суммы."""
        limit = to_money(budget.limit_amount)
        spent = to_money(spent)
        if limit > 0:
            percent = (spent / limit * _HUNDRED).quantize(_PERCENT_QUANT, rounding=ROUND_HALF_UP)
        else:
            percent = Decimal("0.00")
        status = status_for(percent)
        warning = WARNING_TEXT if status == "warning" else None
        return BudgetUsage(
            budget_id=budget.id,
            limit_amount=float(limit),
            spent=float(spent),
            usage_percent=float(percent),
            status=status,
            warning=warning,
        )

    def describe(self, budget: Budget) -> BudgetResponse:
        """Ответ по бюджету с расчётом текущего использования."""
        spent = self.repo.sum_spent(budget.category_id, budget.year, budget.month)
        usage = self._build_usage(budget, spent)
        return BudgetResponse(
            id=budget.id,
            category_id=budget.category_id,
            year=budget.year,
            month=budget.month,
            limit_amount=usage.limit_amount,
            is_strict=budget.is_strict,
            spent=usage.spent,
            usage_percent=usage.usage_percent,
            status=usage.status,
            warning=usage.warning,
            created_at=budget.created_at,
            updated_at=budget.updated_at,
        )

    # --- Проверка лимита при расходах -------------------------------------------

    def evaluate_expense(
        self,
        *,
        category_id: int,
        year: int,
        month: int,
        amount: Decimal,
        exclude_transaction_id: int | None = None,
        enforce_strict: bool = True,
    ) -> BudgetUsage | None:
        """Оценить влияние расхода на бюджет месяца.

        Возвращает расчёт использования (или None, если бюджета нет).
        При `is_strict=True` и превышении лимита (более 100%) бросает 409 Conflict.
        """
        budget = self.repo.get_by_category_and_period(category_id, year, month)
        if budget is None:
            return None
        spent = self.repo.sum_spent(
            category_id, year, month, exclude_transaction_id=exclude_transaction_id
        )
        new_spent = to_money(spent + to_money(amount))
        limit = to_money(budget.limit_amount)
        if enforce_strict and budget.is_strict and new_spent > limit:
            category = self.category_repo.get(category_id)
            name = category.name if category is not None else f"#{category_id}"
            raise ConflictError(
                f"Превышен строгий лимит бюджета по категории «{name}»",
                code="budget_limit_exceeded",
                details={
                    "budget_id": budget.id,
                    "limit_amount": float(limit),
                    "spent": float(new_spent),
                },
            )
        return self._build_usage(budget, new_spent)

    # --- Чтение -----------------------------------------------------------------

    def list_budgets(
        self,
        *,
        year: int | None = None,
        month: int | None = None,
        category_id: int | None = None,
    ) -> list[BudgetResponse]:
        return [
            self.describe(budget)
            for budget in self.repo.list(year=year, month=month, category_id=category_id)
        ]

    def get_budget(self, budget_id: int) -> Budget:
        budget = self.repo.get(budget_id)
        if budget is None:
            raise NotFoundError("Бюджет не найден", code="budget_not_found")
        return budget

    def get_budget_response(self, budget_id: int) -> BudgetResponse:
        return self.describe(self.get_budget(budget_id))

    # --- Изменение --------------------------------------------------------------

    def create_budget(self, data: BudgetCreate) -> BudgetResponse:
        category = self._get_expense_category(data.category_id)
        year, month = int(data.year), int(data.month)
        if self.repo.get_by_category_and_period(category.id, year, month) is not None:
            raise ConflictError(
                "Бюджет для этой категории и месяца уже существует",
                code="budget_duplicate",
            )
        budget = Budget(
            category_id=category.id,
            year=year,
            month=month,
            limit_amount=to_money(data.limit_amount),
            is_strict=data.is_strict,
        )
        self.repo.add(budget)
        self.repo.commit()
        return self.describe(budget)

    def update_budget(self, budget_id: int, data: BudgetUpdate) -> BudgetResponse:
        budget = self.get_budget(budget_id)
        changes = data.model_dump(exclude_unset=True)

        if changes.get("category_id") is not None:
            category = self._get_expense_category(changes["category_id"])
            duplicate = self.repo.get_by_category_and_period(
                category.id, budget.year, budget.month
            )
            if duplicate is not None and duplicate.id != budget.id:
                raise ConflictError(
                    "Бюджет для этой категории и месяца уже существует",
                    code="budget_duplicate",
                )
            budget.category_id = category.id
        if changes.get("limit_amount") is not None:
            budget.limit_amount = to_money(changes["limit_amount"])
        if changes.get("is_strict") is not None:
            budget.is_strict = changes["is_strict"]

        self.repo.commit()
        return self.describe(budget)

    def delete_budget(self, budget_id: int) -> None:
        budget = self.get_budget(budget_id)
        self.repo.delete(budget)
        self.repo.commit()
