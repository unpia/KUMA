"""Фабрика FastAPI-приложения: роутеры, обработчики ошибок, Swagger."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import settings
from app.core.database import init_db
from app.core.exceptions import register_exception_handlers
from app.routers import api_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    """При старте создаём таблицы БД, если их ещё нет."""
    init_db()
    yield


def create_app() -> FastAPI:
    """Собрать и настроить экземпляр приложения."""
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Backend платформы учёта расходов и бюджетов (Вариант 3). "
            "Слоистая архитектура: routers → services → repositories → models."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    register_exception_handlers(application)
    application.include_router(api_router, prefix=settings.api_v1_prefix)

    @application.get("/health", tags=["Система"], summary="Проверка доступности backend")
    def health() -> dict[str, str]:
        return {
            "status": "ok",
            "app": settings.app_name,
            "version": settings.app_version,
        }

    return application


app = create_app()
