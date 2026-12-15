"""Модель месячного бюджета (лимита) по категории."""

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Integer,
    Numeric,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.category import Category


class Budget(TimestampMixin, Base):
    """Месячный лимит расходов по категории."""

    __tablename__ = "budgets"
    __table_args__ = (
        UniqueConstraint("category_id", "year", "month", name="uq_budget_category_period"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    limit_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    # Если True — превышение лимита блокирует операцию (409),
    # иначе только помечается статусом exceeded.
    is_strict: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    category: Mapped["Category"] = relationship(back_populates="budgets")

    def __repr__(self) -> str:  # pragma: no cover - отладочное представление
        return (
            f"<Budget id={self.id} category_id={self.category_id} "
            f"{self.month:02d}.{self.year} limit={self.limit_amount}>"
        )
