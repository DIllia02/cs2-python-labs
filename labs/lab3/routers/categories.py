"""Маршрути для категорій."""

from typing import Annotated, Any

from fastapi import APIRouter, Path, Response, status

from labs.lab3 import repository
from labs.lab3.routers import RESPONSE_404, RESPONSE_409, call_repository
from labs.lab3.schemas import CategoryCreate, CategoryRead

router = APIRouter(prefix="/categories", tags=["categories"])

CategoryId = Annotated[int, Path(gt=0, description="Ідентифікатор категорії")]


@router.get("", response_model=list[CategoryRead], summary="Список категорій")
def list_categories() -> list[dict[str, Any]]:
    """Повернути всі категорії за зростанням id."""
    return call_repository(repository.list_categories)


@router.post(
    "",
    response_model=CategoryRead,
    status_code=status.HTTP_201_CREATED,
    responses=RESPONSE_409,
    summary="Створити категорію",
)
def create_category(body: CategoryCreate) -> dict[str, Any]:
    """Створити нову категорію з унікальною назвою."""
    return call_repository(repository.create_category, body.name)


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={**RESPONSE_404, **RESPONSE_409},
    summary="Видалити порожню категорію",
)
def delete_category(category_id: CategoryId) -> Response:
    """Видалити категорію, якщо в ній немає записів."""
    call_repository(repository.delete_category, category_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
