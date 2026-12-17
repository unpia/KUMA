"""REST-эндпоинты переводов. Бизнес-логика вынесена в TransferService."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.common import ErrorResponse
from app.schemas.transfer import TransferCreate, TransferResponse
from app.services.transfer import TransferService

router = APIRouter(prefix="/transfers", tags=["Переводы"])


def get_service(db: Session = Depends(get_db)) -> TransferService:
    """Фабрика сервиса переводов для одного запроса."""
    return TransferService(db)


@router.post(
    "",
    response_model=TransferResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Перевести средства между счетами (атомарно)",
)
def create_transfer(
    payload: TransferCreate,
    service: TransferService = Depends(get_service),
) -> TransferResponse:
    transaction = service.create_transfer(payload)
    return TransferResponse(
        id=transaction.id,
        from_account_id=transaction.account_id,
        to_account_id=transaction.target_account_id,
        amount=transaction.amount,
        description=transaction.description,
        occurred_at=transaction.occurred_at,
        created_at=transaction.created_at,
        updated_at=transaction.updated_at,
    )
