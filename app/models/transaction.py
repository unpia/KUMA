"""Модель транзакции (доход, расход либо перевод между счетами)."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin
from app.models.enums import TransactionType

if TYPE_CHECKING:
    from app.models.account import Account
    from app.models.category import Category


def _enum_values(enum_cls: type) -> list[str]:
    return [member.value for member in enum_cls]


class Transaction(TimestampMixin, Base):
    """Финансовая операция по счёту."""

    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    # Счёт-получатель для переводов (иначе NULL).
    target_account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="RESTRICT"), nullable=True, index=True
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
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime, default=func.now(), nullable=False
    )

    account: Mapped["Account"] = relationship(
        back_populates="transactions",
        foreign_keys=[account_id],
    )
    target_account: Mapped["Account | None"] = relationship(
        back_populates="incoming_transfers",
        foreign_keys=[target_account_id],
    )
    category: Mapped["Category | None"] = relationship(back_populates="transactions")

    def __repr__(self) -> str:  # pragma: no cover - отладочное представление
        return f"<Transaction id={self.id} type={self.type} amount={self.amount}>"
