"""Сборка REST API: подключение всех роутеров версии /api/v1."""

from fastapi import APIRouter

from app.routers import accounts, categories

api_router = APIRouter()
api_router.include_router(accounts.router)
api_router.include_router(categories.router)

__all__ = ["api_router"]
