"""Перечисления (enum) предметной области."""

import enum


class AccountType(str, enum.Enum):
    """Тип счёта."""

    CASH = "cash"
    BANK = "bank"
    CARD = "card"
    SAVINGS = "savings"


class CategoryType(str, enum.Enum):
    """Тип категории."""

    INCOME = "income"
    EXPENSE = "expense"


class TransactionType(str, enum.Enum):
    """Тип транзакции."""

    INCOME = "income"
    EXPENSE = "expense"
    TRANSFER = "transfer"


class RecurringInterval(str, enum.Enum):
    """Периодичность повторяющейся операции."""

    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
