"""REST-эндпоинты операций. Бизнес-логика вынесена в TransactionService."""

from datetime import date

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.enums import TransactionType
from app.schemas.common import ErrorResponse
from app.schemas.transaction import (
    TransactionCreate,
    TransactionResponse,
    TransactionUpdate,
)
from app.services.transaction import TransactionService

router = APIRouter(prefix="/transactions", tags=["Операции"])


def get_service(db: Session = Depends(get_db)) -> TransactionService:
    """Фабрика сервиса операций для одного запроса."""
    return TransactionService(db)


@router.get(
    "",
    response_model=list[TransactionResponse],
    summary="Список операций с фильтрацией",
)
def list_transactions(
    account_id: int | None = Query(default=None, description="Фильтр по счёту"),
    category_id: int | None = Query(default=None, description="Фильтр по категории"),
    type: TransactionType | None = Query(default=None, description="Фильтр по типу"),
    date_from: date | None = Query(default=None, description="Начало периода (включительно)"),
    date_to: date | None = Query(default=None, description="Конец периода (включительно)"),
    service: TransactionService = Depends(get_service),
) -> list[TransactionResponse]:
    return service.list_transactions(
        account_id=account_id,
        category_id=category_id,
        transaction_type=type,
        date_from=date_from,
        date_to=date_to,
    )


@router.get(
    "/export",
    response_class=Response,
    responses={200: {"content": {"text/csv": {}}, "description": "CSV-файл (UTF-8 с BOM)"}},
    summary="Экспорт операций в CSV (с теми же фильтрами, что у списка)",
)
def export_transactions(
    account_id: int | None = Query(default=None, description="Фильтр по счёту"),
    category_id: int | None = Query(default=None, description="Фильтр по категории"),
    type: TransactionType | None = Query(default=None, description="Фильтр по типу"),
    date_from: date | None = Query(default=None, description="Начало периода (включительно)"),
    date_to: date | None = Query(default=None, description="Конец периода (включительно)"),
    service: TransactionService = Depends(get_service),
) -> Response:
    csv_text = service.export_csv(
        account_id=account_id,
        category_id=category_id,
        transaction_type=type,
        date_from=date_from,
        date_to=date_to,
    )
    # UTF-8 BOM в начале файла, чтобы Excel на Windows корректно открыл кириллицу.
    content = ("\ufeff" + csv_text).encode("utf-8")
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="transactions.csv"'},
    )


@router.post(
    "",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Создать операцию (доход или расход)",
)
def create_transaction(
    payload: TransactionCreate,
    service: TransactionService = Depends(get_service),
) -> TransactionResponse:
    return service.create_transaction(payload)


@router.get(
    "/{transaction_id}",
    response_model=TransactionResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Получить операцию по id",
)
def get_transaction(
    transaction_id: int,
    service: TransactionService = Depends(get_service),
) -> TransactionResponse:
    return service.get_transaction(transaction_id)


@router.patch(
    "/{transaction_id}",
    response_model=TransactionResponse,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Обновить операцию (частично)",
)
@router.put(
    "/{transaction_id}",
    response_model=TransactionResponse,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Обновить операцию",
)
def update_transaction(
    transaction_id: int,
    payload: TransactionUpdate,
    service: TransactionService = Depends(get_service),
) -> TransactionResponse:
    return service.update_transaction(transaction_id, payload)


@router.delete(
    "/{transaction_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Удалить операцию (с откатом баланса)",
)
def delete_transaction(
    transaction_id: int,
    service: TransactionService = Depends(get_service),
) -> Response:
    service.delete_transaction(transaction_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
