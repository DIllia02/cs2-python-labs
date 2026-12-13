"""FastAPI-застосунок ЛР №3 (варіант 9)."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from labs.lab3 import config
from labs.lab3.database import initialize_database
from labs.lab3.routers import categories, records
from labs.lab3.schemas import StudentRead
from shared import student

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Під час старту створити відсутні таблиці (дані не змінюються)."""
    initialize_database()
    yield


app = FastAPI(
    title=config.SUBJECT,
    description=(
        "Сервіс обліку тривалості перевірки повідомлень про події безпеки. "
        "Категорія — джерело повідомлення (siem, helpdesk, monitoring), "
        f"value — тривалість опрацювання в одиницях «{config.UNIT}» (>= 0), "
        "status — стан перевірки вимірювання. "
        f"Поріг: {config.THRESHOLD} хв — вимірювання від цього значення "
        "потребують уваги."
    ),
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(categories.router)
app.include_router(records.router)


@app.get("/ping", tags=["service"], summary="Перевірка доступності API")
def ping() -> dict[str, str]:
    """Повернути статус роботи сервісу."""
    return {"status": "ok"}


@app.get(
    "/student",
    response_model=StudentRead,
    tags=["service"],
    summary="Дані студента",
)
def get_student() -> dict[str, str | int]:
    """Повернути ПІБ, групу та номер варіанта з shared/student.py."""
    return {
        "student_name": student.STUDENT_NAME,
        "group_name": student.GROUP_NAME,
        "variant_number": student.VARIANT_NUMBER,
    }
