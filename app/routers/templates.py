"""REST-эндпоинты шаблонов регулярных операций."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.common import ErrorResponse
from app.schemas.template import (
    RecurringTemplateCreate,
    RecurringTemplateResponse,
    RecurringTemplateUpdate,
)
from app.schemas.transaction import TransactionResponse
from app.services.template import RecurringTemplateService

router = APIRouter(prefix="/templates", tags=["Шаблоны"])


def get_service(db: Session = Depends(get_db)) -> RecurringTemplateService:
    """Фабрика сервиса шаблонов для одного запроса."""
    return RecurringTemplateService(db)


@router.get(
    "",
    response_model=list[RecurringTemplateResponse],
    summary="Список шаблонов регулярных операций",
)
def list_templates(
    only_active: bool = Query(default=False, description="Только активные шаблоны"),
    account_id: int | None = Query(default=None, description="Фильтр по счёту"),
    service: RecurringTemplateService = Depends(get_service),
) -> list[RecurringTemplateResponse]:
    return service.list_templates(only_active=only_active, account_id=account_id)


@router.post(
    "",
    response_model=RecurringTemplateResponse,
    status_code=status.HTTP_201_CREATED,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Создать шаблон регулярной операции",
)
def create_template(
    payload: RecurringTemplateCreate,
    service: RecurringTemplateService = Depends(get_service),
) -> RecurringTemplateResponse:
    return service.create_template(payload)


@router.get(
    "/{template_id}",
    response_model=RecurringTemplateResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Получить шаблон по id",
)
def get_template(
    template_id: int,
    service: RecurringTemplateService = Depends(get_service),
) -> RecurringTemplateResponse:
    return service.get_template(template_id)


@router.patch(
    "/{template_id}",
    response_model=RecurringTemplateResponse,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Обновить шаблон (частично)",
)
@router.put(
    "/{template_id}",
    response_model=RecurringTemplateResponse,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Обновить шаблон",
)
def update_template(
    template_id: int,
    payload: RecurringTemplateUpdate,
    service: RecurringTemplateService = Depends(get_service),
) -> RecurringTemplateResponse:
    return service.update_template(template_id, payload)


@router.delete(
    "/{template_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"model": ErrorResponse}},
    summary="Удалить шаблон",
)
def delete_template(
    template_id: int,
    service: RecurringTemplateService = Depends(get_service),
) -> Response:
    service.delete_template(template_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{template_id}/apply",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Применить шаблон: создать реальную операцию",
)
def apply_template(
    template_id: int,
    service: RecurringTemplateService = Depends(get_service),
) -> TransactionResponse:
    return service.apply_template(template_id)
