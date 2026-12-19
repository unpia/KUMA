"""Сборка REST API: подключение всех роутеров версии /api/v1."""

from fastapi import APIRouter

from app.routers import accounts, budgets, categories, transactions, transfers

api_router = APIRouter()
api_router.include_router(accounts.router)
api_router.include_router(categories.router)
api_router.include_router(transactions.router)
api_router.include_router(transfers.router)
api_router.include_router(budgets.router)

__all__ = ["api_router"]
