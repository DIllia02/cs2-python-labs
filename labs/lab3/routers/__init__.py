"""Маршрути API та спільне перетворення помилок шару даних на HTTP."""

import logging
import sqlite3
from collections.abc import Callable
from typing import Any, TypeVar

from fastapi import HTTPException, status

from labs.lab3.repository import ConflictError, NotFoundError
from labs.lab3.schemas import ErrorResponse

logger = logging.getLogger(__name__)

T = TypeVar("T")

RESPONSE_404: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "Запис або категорію не знайдено"}
}
RESPONSE_409: dict[int | str, dict[str, Any]] = {
    409: {"model": ErrorResponse, "description": "Конфлікт з наявними даними"}
}


def call_repository(func: Callable[..., T], *args: Any) -> T:
    """Викликати функцію repository і перетворити її винятки на HTTP-помилки."""
    try:
        return func(*args)
    except NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ConflictError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except sqlite3.Error as exc:
        logger.exception("Помилка бази даних")
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Внутрішня помилка сервера",
        ) from exc
