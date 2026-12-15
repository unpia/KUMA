"""Репозиторий категорий."""

from sqlalchemy import func, select

from app.models.budget import Budget
from app.models.category import Category
from app.models.enums import CategoryType
from app.models.transaction import Transaction
from app.repositories.base import BaseRepository


class CategoryRepository(BaseRepository[Category]):
    """SQL-запросы по таблице categories."""

    model = Category

    def list(
        self,
        *,
        category_type: CategoryType | None = None,
        parent_id: int | None = None,
        only_active: bool = False,
    ) -> list[Category]:
        stmt = select(Category)
        if category_type is not None:
            stmt = stmt.where(Category.type == category_type)
        if parent_id is not None:
            stmt = stmt.where(Category.parent_id == parent_id)
        if only_active:
            stmt = stmt.where(Category.is_active.is_(True))
        stmt = stmt.order_by(Category.name, Category.id)
        return list(self.db.execute(stmt).scalars().all())

    def get_by_name_and_type(self, name: str, category_type: CategoryType) -> Category | None:
        """Найти категорию по названию (без учёта регистра) и типу.

        Сравнение выполняется в Python: SQLite `lower()` не понижает регистр
        кириллицы, поэтому SQL-функция здесь неприменима.
        """
        stmt = select(Category).where(Category.type == category_type)
        target = name.strip().lower()
        for category in self.db.execute(stmt).scalars().all():
            if category.name.strip().lower() == target:
                return category
        return None

    def has_children(self, category_id: int) -> bool:
        stmt = select(func.count()).select_from(Category).where(
            Category.parent_id == category_id
        )
        return (self.db.execute(stmt).scalar_one() or 0) > 0

    def has_transactions(self, category_id: int) -> bool:
        stmt = select(func.count()).select_from(Transaction).where(
            Transaction.category_id == category_id
        )
        return (self.db.execute(stmt).scalar_one() or 0) > 0

    def has_budgets(self, category_id: int) -> bool:
        stmt = select(func.count()).select_from(Budget).where(
            Budget.category_id == category_id
        )
        return (self.db.execute(stmt).scalar_one() or 0) > 0
