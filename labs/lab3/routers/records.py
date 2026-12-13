"""Маршрути для записів."""

from typing import Annotated, Any

from fastapi import APIRouter, Body, Path, Query, Response, status

from labs.lab3 import repository
from labs.lab3.routers import RESPONSE_404, RESPONSE_409, call_repository
from labs.lab3.schemas import RecordCreate, RecordRead, RecordReplace, Status

router = APIRouter(prefix="/records", tags=["records"])

RecordId = Annotated[int, Path(gt=0, description="Ідентифікатор запису")]


@router.get("", response_model=list[RecordRead], summary="Список записів із фільтрами")
def list_records(
    category_id: Annotated[
        int | None, Query(gt=0, description="Лише записи цієї категорії")
    ] = None,
    record_status: Annotated[
        Status | None, Query(alias="status", description="Лише записи з цим статусом")
    ] = None,
    min_value: Annotated[
        float | None,
        Query(ge=0, allow_inf_nan=False, description="value >= min_value, хвилини"),
    ] = None,
    q: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=120,
            description="Підрядок у title (з урахуванням регістру)",
        ),
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100, description="Максимум записів")] = 20,
    offset: Annotated[int, Query(ge=0, description="Скільки записів пропустити")] = 0,
) -> list[dict[str, Any]]:
    """Повернути записи за фільтрами, відсортовані за id."""
    return call_repository(
        repository.list_records, category_id, record_status, min_value, q, limit, offset
    )


@router.post(
    "/bulk",
    response_model=list[RecordRead],
    status_code=status.HTTP_201_CREATED,
    responses={**RESPONSE_404, **RESPONSE_409},
    summary="Пакетне створення записів (атомарно)",
)
def create_records_bulk(
    items: Annotated[
        list[RecordCreate],
        Body(min_length=1, max_length=100, description="Від 1 до 100 записів"),
    ],
) -> list[dict[str, Any]]:
    """Додати всі записи пакета в одній транзакції або жодного."""
    return call_repository(
        repository.create_records_bulk, [item.model_dump() for item in items]
    )


@router.get(
    "/{record_id}",
    response_model=RecordRead,
    responses=RESPONSE_404,
    summary="Отримати запис",
)
def get_record(record_id: RecordId) -> dict[str, Any]:
    """Повернути один запис за id."""
    return call_repository(repository.get_record, record_id)


@router.post(
    "",
    response_model=RecordRead,
    status_code=status.HTTP_201_CREATED,
    responses={**RESPONSE_404, **RESPONSE_409},
    summary="Створити запис",
)
def create_record(body: RecordCreate) -> dict[str, Any]:
    """Створити новий запис."""
    return call_repository(repository.create_record, body.model_dump())


@router.put(
    "/{record_id}",
    response_model=RecordRead,
    responses={**RESPONSE_404, **RESPONSE_409},
    summary="Повністю замінити запис",
)
def replace_record(record_id: RecordId, body: RecordReplace) -> dict[str, Any]:
    """Замінити всі змінювані поля запису."""
    return call_repository(repository.replace_record, record_id, body.model_dump())


@router.delete(
    "/{record_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=RESPONSE_404,
    summary="Видалити запис",
)
def delete_record(record_id: RecordId) -> Response:
    """Видалити запис за id."""
    call_repository(repository.delete_record, record_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
