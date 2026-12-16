"""REST-эндпоинты категорий. Бизнес-логика вынесена в CategoryService."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.enums import CategoryType
from app.schemas.category import CategoryCreate, CategoryResponse, CategoryUpdate
from app.schemas.common import ErrorResponse
from app.services.category import CategoryService

router = APIRouter(prefix="/categories", tags=["Категории"])


def get_service(db: Session = Depends(get_db)) -> CategoryService:
    """Фабрика сервиса категорий для одного запроса."""
    return CategoryService(db)


@router.get(
    "",
    response_model=list[CategoryResponse],
    summary="Список категорий",
)
def list_categories(
    type: CategoryType | None = Query(default=None, description="Фильтр по типу категории"),
    parent_id: int | None = Query(default=None, description="Фильтр по родительской категории"),
    only_active: bool = Query(default=False, description="Вернуть только активные категории"),
    service: CategoryService = Depends(get_service),
) -> list[CategoryResponse]:
    return service.list_categories(
        category_type=type,
        parent_id=parent_id,
        only_active=only_active,
    )


@router.post(
    "",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Создать категорию",
)
def create_category(
    payload: CategoryCreate,
    service: CategoryService = Depends(get_service),
) -> CategoryResponse:
    return service.create_category(payload)


@router.get(
    "/{category_id}",
    response_model=CategoryResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Получить категорию по id",
)
def get_category(
    category_id: int,
    service: CategoryService = Depends(get_service),
) -> CategoryResponse:
    return service.get_category(category_id)


@router.patch(
    "/{category_id}",
    response_model=CategoryResponse,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Обновить категорию (частично)",
)
@router.put(
    "/{category_id}",
    response_model=CategoryResponse,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Обновить категорию",
)
def update_category(
    category_id: int,
    payload: CategoryUpdate,
    service: CategoryService = Depends(get_service),
) -> CategoryResponse:
    return service.update_category(category_id, payload)


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    summary="Удалить категорию",
)
def delete_category(
    category_id: int,
    service: CategoryService = Depends(get_service),
) -> Response:
    service.delete_category(category_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
