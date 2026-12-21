"""REST-эндпоинты аналитики. Бизнес-логика вынесена в AnalyticsService."""

import calendar
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import BusinessRuleError
from app.schemas.analytics import AnalyticsSummary
from app.schemas.budget import parse_period
from app.schemas.common import ErrorResponse
from app.services.analytics import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["Аналитика"])


def get_service(db: Session = Depends(get_db)) -> AnalyticsService:
    """Фабрика сервиса аналитики для одного запроса."""
    return AnalyticsService(db)


@router.get(
    "/summary",
    response_model=AnalyticsSummary,
    responses={400: {"model": ErrorResponse}},
    summary="Сводка за период: доходы, расходы, чистый итог и разбивка по категориям",
)
def get_summary(
    date_from: date | None = Query(default=None, description="Начало периода (включительно)"),
    date_to: date | None = Query(default=None, description="Конец периода (включительно)"),
    month: str | None = Query(default=None, description="Период одним месяцем в формате YYYY-MM"),
    service: AnalyticsService = Depends(get_service),
) -> AnalyticsSummary:
    # Месяц имеет приоритет и разворачивается в границы [1-е число, последний день].
    if month is not None:
        try:
            year, mon = parse_period(month)
        except ValueError as exc:
            raise BusinessRuleError(str(exc), code="invalid_period") from exc
        date_from = date(year, mon, 1)
        date_to = date(year, mon, calendar.monthrange(year, mon)[1])

    return service.summary(date_from=date_from, date_to=date_to)
