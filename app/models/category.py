"""Модель категории (доходы/расходы, с поддержкой подкатегорий)."""

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Enum as SAEnum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin
from app.models.enums import CategoryType

if TYPE_CHECKING:
    from app.models.budget import Budget
    from app.models.recurring_template import RecurringTemplate
    from app.models.transaction import Transaction


def _enum_values(enum_cls: type) -> list[str]:
    return [member.value for member in enum_cls]


class Category(TimestampMixin, Base):
    """Категория операций (например, «Продукты», «Зарплата»)."""

    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    type: Mapped[CategoryType] = mapped_column(
        SAEnum(CategoryType, name="category_type", values_callable=_enum_values),
        nullable=False,
    )
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    parent: Mapped["Category | None"] = relationship(
        back_populates="children",
        remote_side="Category.id",
    )
    children: Mapped[list["Category"]] = relationship(
        back_populates="parent",
        cascade="all",
    )
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="category")
    budgets: Mapped[list["Budget"]] = relationship(
        back_populates="category",
        cascade="all, delete-orphan",
    )
    recurring_templates: Mapped[list["RecurringTemplate"]] = relationship(
        back_populates="category",
    )

    def __repr__(self) -> str:  # pragma: no cover - отладочное представление
        return f"<Category id={self.id} name={self.name!r} type={self.type}>"
