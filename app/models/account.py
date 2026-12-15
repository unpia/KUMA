"""Модель счёта."""

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Enum as SAEnum, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin
from app.models.enums import AccountType

if TYPE_CHECKING:
    from app.models.recurring_template import RecurringTemplate
    from app.models.transaction import Transaction


def _enum_values(enum_cls: type) -> list[str]:
    return [member.value for member in enum_cls]


class Account(TimestampMixin, Base):
    """Счёт пользователя (наличные, банк, карта, накопительный)."""

    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    type: Mapped[AccountType] = mapped_column(
        SAEnum(AccountType, name="account_type", values_callable=_enum_values),
        default=AccountType.CASH,
        nullable=False,
    )
    balance: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), nullable=False
    )
    currency: Mapped[str] = mapped_column(String(3), default="RUB", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="account",
        foreign_keys="Transaction.account_id",
        cascade="all, delete-orphan",
    )
    incoming_transfers: Mapped[list["Transaction"]] = relationship(
        back_populates="target_account",
        foreign_keys="Transaction.target_account_id",
    )
    recurring_templates: Mapped[list["RecurringTemplate"]] = relationship(
        back_populates="account",
        foreign_keys="RecurringTemplate.account_id",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:  # pragma: no cover - отладочное представление
        return f"<Account id={self.id} name={self.name!r} balance={self.balance}>"
