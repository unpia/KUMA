"""REST-эндпоинты бюджетов. Бизнес-логика вынесена в BudgetService."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import BusinessRuleError
from app.schemas.budget import BudgetCreate, BudgetResponse, BudgetUpdate, parse_period
from app.schemas.common import ErrorResponse
from app.services.budget import BudgetService

router = APIRouter(prefix="/budgets", tags=["Бюджеты"])


def get_service(db: Session = Depends(get_db)) -> BudgetService:
    """Фабрика сервиса бюджетов для одного запроса."""
    return BudgetService(db)


@router.get(
    "",
    response_model=list[BudgetResponse],
    summary="Список бюджетов с фильтрацией по месяцу",
)
def list_budgets(
    month: str | None = Query(default=None, description="Месяц в формате YYYY-MM"),
    year: int | None = Query(default=None, description="Год (если month не задан)"),
    category_id: int | None = Query(default=None, description="Фильтр по категории"),
    service: BudgetService = Depends(get_service),
) -> list[BudgetResponse]:
    resolved_year = year
    resolved_month: int | None = None
    if month is not None:
        try:
            resolved_year, resolved_month = parse_period(month)
        except ValueError as exc:
            raise BusinessRuleError(str(exc), code="invalid_period") from exc
    return service.list_budgets(
        year=resolved_year,
        month=resolved_month,
        category_id=category_id,
    )


@router.post(
    "",
    response_model=BudgetResponse,
    status_code=status.HTTP_201_CREATED,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Создать бюджет (месячный лимит по категории расходов)",
)
def create_budget(
    payload: BudgetCreate,
    service: BudgetService = Depends(get_service),
) -> BudgetResponse:
    return service.create_budget(payload)


@router.get(
    "/{budget_id}",
    response_model=BudgetResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Получить бюджет по id",
)
def get_budget(
    budget_id: int,
    service: BudgetService = Depends(get_service),
) -> BudgetResponse:
    return service.get_budget_response(budget_id)


@router.patch(
    "/{budget_id}",
    response_model=BudgetResponse,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Обновить бюджет (частично)",
)
@router.put(
    "/{budget_id}",
    response_model=BudgetResponse,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Обновить бюджет",
)
def update_budget(
    budget_id: int,
    payload: BudgetUpdate,
    service: BudgetService = Depends(get_service),
) -> BudgetResponse:
    return service.update_budget(budget_id, payload)


@router.delete(
    "/{budget_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"model": ErrorResponse}},
    summary="Удалить бюджет",
)
def delete_budget(
    budget_id: int,
    service: BudgetService = Depends(get_service),
) -> Response:
    service.delete_budget(budget_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
