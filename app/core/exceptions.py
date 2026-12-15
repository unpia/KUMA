"""Доменные исключения и централизованные обработчики ошибок.

Все ошибки возвращаются клиенту в виде JSON без трассировки стека.
"""

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("app.errors")


class AppError(Exception):
    """Базовое доменное исключение приложения."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    code: str = "internal_error"
    default_message: str = "Внутренняя ошибка сервера"

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        details: Any = None,
    ) -> None:
        self.message = message or self.default_message
        if code is not None:
            self.code = code
        self.details = details
        super().__init__(self.message)


class NotFoundError(AppError):
    """Ресурс не найден (404)."""

    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"
    default_message = "Ресурс не найден"


class ConflictError(AppError):
    """Конфликт состояния, например недостаточно средств или дубликат (409)."""

    status_code = status.HTTP_409_CONFLICT
    code = "conflict"
    default_message = "Конфликт данных"


class BusinessRuleError(AppError):
    """Нарушение бизнес-правила (400)."""

    status_code = status.HTTP_400_BAD_REQUEST
    code = "business_rule_violation"
    default_message = "Нарушено бизнес-правило"


def _error_payload(code: str, message: str, details: Any = None) -> dict[str, Any]:
    """Сформировать единый формат ответа об ошибке."""
    error: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return {"error": error}


def register_exception_handlers(app: FastAPI) -> None:
    """Зарегистрировать обработчики исключений на экземпляре FastAPI."""

    @app.exception_handler(AppError)
    async def _handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=jsonable_encoder(_error_payload(exc.code, exc.message, exc.details)),
        )

    @app.exception_handler(RequestValidationError)
    async def _handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=jsonable_encoder(
                _error_payload(
                    "validation_error",
                    "Ошибка валидации данных",
                    [
                        {
                            "field": ".".join(str(p) for p in err.get("loc", []) if p != "body"),
                            "message": err.get("msg"),
                            "type": err.get("type"),
                        }
                        for err in exc.errors()
                    ],
                )
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _handle_http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = "http_error"
        if exc.status_code == status.HTTP_404_NOT_FOUND:
            code = "not_found"
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(code, str(exc.detail)),
        )

    @app.exception_handler(Exception)
    async def _handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        # Логируем подробности на сервере, но клиенту отдаём безопасный JSON без стека.
        logger.exception("Необработанная ошибка при %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload("internal_error", "Внутренняя ошибка сервера"),
        )
