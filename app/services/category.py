"""Бизнес-логика по категориям."""

from sqlalchemy.orm import Session

from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.models.category import Category
from app.models.enums import CategoryType
from app.repositories.category import CategoryRepository
from app.schemas.category import CategoryCreate, CategoryUpdate


class CategoryService:
    """Операции над категориями с проверкой бизнес-правил."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = CategoryRepository(db)

    def list_categories(
        self,
        *,
        category_type: CategoryType | None = None,
        parent_id: int | None = None,
        only_active: bool = False,
    ) -> list[Category]:
        return self.repo.list(
            category_type=category_type,
            parent_id=parent_id,
            only_active=only_active,
        )

    def get_category(self, category_id: int) -> Category:
        category = self.repo.get(category_id)
        if category is None:
            raise NotFoundError("Категория не найдена", code="category_not_found")
        return category

    def create_category(self, data: CategoryCreate) -> Category:
        name = data.name.strip()
        if self.repo.get_by_name_and_type(name, data.type) is not None:
            raise ConflictError(
                "Категория с таким названием и типом уже существует",
                code="category_duplicate",
            )

        if data.parent_id is not None:
            parent = self.repo.get(data.parent_id)
            if parent is None:
                raise NotFoundError("Родительская категория не найдена", code="parent_not_found")
            if parent.type != data.type:
                raise BusinessRuleError(
                    "Тип категории не совпадает с типом родительской категории",
                    code="parent_type_mismatch",
                )

        category = Category(
            name=name,
            type=data.type,
            parent_id=data.parent_id,
            is_active=data.is_active,
        )
        self.repo.add(category)
        self.repo.commit()
        return category

    def update_category(self, category_id: int, data: CategoryUpdate) -> Category:
        category = self.get_category(category_id)
        changes = data.model_dump(exclude_unset=True)

        new_name = changes.get("name")
        new_type = changes.get("type")
        if new_name is not None:
            new_name = new_name.strip()

        # Проверка дубликата при смене названия и/или типа.
        target_name = new_name if new_name is not None else category.name
        target_type = new_type if new_type is not None else category.type
        duplicate = self.repo.get_by_name_and_type(target_name, target_type)
        if duplicate is not None and duplicate.id != category.id:
            raise ConflictError(
                "Категория с таким названием и типом уже существует",
                code="category_duplicate",
            )

        # Проверка родительской категории.
        new_parent_id = changes.get("parent_id")
        if new_parent_id is not None:
            if new_parent_id == category.id:
                raise BusinessRuleError(
                    "Категория не может быть родителем сама себе",
                    code="parent_self_reference",
                )
            parent = self.repo.get(new_parent_id)
            if parent is None:
                raise NotFoundError("Родительская категория не найдена", code="parent_not_found")
            if parent.type != target_type:
                raise BusinessRuleError(
                    "Тип категории не совпадает с типом родительской категории",
                    code="parent_type_mismatch",
                )

        if new_name is not None:
            category.name = new_name
        if new_type is not None:
            category.type = new_type
        if "parent_id" in changes:
            category.parent_id = new_parent_id
        if "is_active" in changes and changes["is_active"] is not None:
            category.is_active = changes["is_active"]

        self.repo.commit()
        return category

    def delete_category(self, category_id: int) -> None:
        category = self.get_category(category_id)
        if self.repo.has_transactions(category_id):
            raise ConflictError(
                "Нельзя удалить категорию: по ней есть транзакции",
                code="category_has_transactions",
            )
        if self.repo.has_budgets(category_id):
            raise ConflictError(
                "Нельзя удалить категорию: для неё задан бюджет",
                code="category_has_budgets",
            )
        if self.repo.has_children(category_id):
            raise ConflictError(
                "Нельзя удалить категорию: у неё есть подкатегории",
                code="category_has_children",
            )
        self.repo.delete(category)
        self.repo.commit()
