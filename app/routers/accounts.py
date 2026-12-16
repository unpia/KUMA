"""REST-эндпоинты счетов. Бизнес-логика вынесена в AccountService."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.account import AccountCreate, AccountResponse, AccountUpdate
from app.schemas.common import ErrorResponse
from app.services.account import AccountService

router = APIRouter(prefix="/accounts", tags=["Счета"])


def get_service(db: Session = Depends(get_db)) -> AccountService:
    """Фабрика сервиса счетов для одного запроса."""
    return AccountService(db)


@router.get(
    "",
    response_model=list[AccountResponse],
    summary="Список счетов",
)
def list_accounts(
    only_active: bool = Query(default=False, description="Вернуть только активные счета"),
    service: AccountService = Depends(get_service),
) -> list[AccountResponse]:
    return service.list_accounts(only_active=only_active)


@router.post(
    "",
    response_model=AccountResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"model": ErrorResponse}},
    summary="Создать счёт",
)
def create_account(
    payload: AccountCreate,
    service: AccountService = Depends(get_service),
) -> AccountResponse:
    return service.create_account(payload)


@router.get(
    "/{account_id}",
    response_model=AccountResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Получить счёт по id",
)
def get_account(
    account_id: int,
    service: AccountService = Depends(get_service),
) -> AccountResponse:
    return service.get_account(account_id)


@router.patch(
    "/{account_id}",
    response_model=AccountResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Обновить счёт (частично)",
)
@router.put(
    "/{account_id}",
    response_model=AccountResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Обновить счёт",
)
def update_account(
    account_id: int,
    payload: AccountUpdate,
    service: AccountService = Depends(get_service),
) -> AccountResponse:
    return service.update_account(account_id, payload)


@router.delete(
    "/{account_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Удалить счёт",
)
def delete_account(
    account_id: int,
    service: AccountService = Depends(get_service),
) -> Response:
    service.delete_account(account_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
