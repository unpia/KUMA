"""Модель шаблона повторяющейся операции."""

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Date, Enum as SAEnum, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin
from app.models.enums import RecurringInterval, TransactionType

if TYPE_CHECKING:
    from app.models.account import Account
    from app.models.category import Category


def _enum_values(enum_cls: type) -> list[str]:
    return [member.value for member in enum_cls]


class RecurringTemplate(TimestampMixin, Base):
    """Шаблон регулярной операции (например, ежемесячная аренда)."""

    __tablename__ = "recurring_templates"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True
    )
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    type: Mapped[TransactionType] = mapped_column(
        SAEnum(TransactionType, name="transaction_type", values_callable=_enum_values),
        nullable=False,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    interval: Mapped[RecurringInterval] = mapped_column(
        SAEnum(RecurringInterval, name="recurring_interval", values_callable=_enum_values),
        default=RecurringInterval.MONTHLY,
        nullable=False,
    )
    next_run_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    account: Mapped["Account"] = relationship(
        back_populates="recurring_templates",
        foreign_keys=[account_id],
    )
    category: Mapped["Category | None"] = relationship(back_populates="recurring_templates")

    def __repr__(self) -> str:  # pragma: no cover - отладочное представление
        return f"<RecurringTemplate id={self.id} name={self.name!r} interval={self.interval}>"
