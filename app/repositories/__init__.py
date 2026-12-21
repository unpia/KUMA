"""Слой доступа к данным (репозитории)."""

from app.repositories.account import AccountRepository
from app.repositories.analytics import AnalyticsRepository
from app.repositories.base import BaseRepository
from app.repositories.budget import BudgetRepository
from app.repositories.category import CategoryRepository
from app.repositories.template import RecurringTemplateRepository
from app.repositories.transaction import TransactionRepository

__all__ = [
    "BaseRepository",
    "AccountRepository",
    "AnalyticsRepository",
    "BudgetRepository",
    "CategoryRepository",
    "RecurringTemplateRepository",
    "TransactionRepository",
]
