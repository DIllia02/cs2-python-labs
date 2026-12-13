
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Status = Literal["new", "in_progress", "done"]


class StrictModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class CategoryCreate(StrictModel):
    name: str = Field(min_length=2, max_length=40, description="Назва категорії")


class CategoryRead(BaseModel):
    id: int
    name: str


class RecordCreate(StrictModel):
    code: str = Field(
        min_length=3, max_length=40, description="Унікальний код, напр. V09-01"
    )
    title: str = Field(min_length=3, max_length=120, description="Назва вимірювання")
    category_id: int = Field(gt=0, description="Ідентифікатор категорії")
    value: float = Field(
        ge=0,
        allow_inf_nan=False,
        description="Тривалість опрацювання, хвилини (>= 0)",
    )
    status: Status = Field(description="Стан перевірки вимірювання")


class RecordReplace(RecordCreate):
    """Тіло запиту PUT: усі змінювані поля обов'язкові."""


class RecordRead(BaseModel):
    """Запис у відповіді API разом із назвою категорії."""

    id: int
    code: str
    title: str
    category_id: int
    value: float
    status: Status
    category_name: str


class StudentRead(BaseModel):
    """Дані студента для GET /student."""

    student_name: str
    group_name: str
    variant_number: int


class ErrorResponse(BaseModel):
    """Опис помилки для документації Swagger."""

    detail: str
