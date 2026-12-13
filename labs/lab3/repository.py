"""Шар доступу до даних: лише параметризовані SQL-запити, без FastAPI."""

import sqlite3
from contextlib import closing
from typing import Any

from labs.lab3.database import get_connection


class NotFoundError(Exception):
    """Запис або категорію не знайдено."""


class ConflictError(Exception):
    """Порушено унікальність або категорія містить записи."""


RECORD_SELECT = """
    SELECT r.id, r.code, r.title, r.category_id, r.value, r.status,
           c.name AS category_name
    FROM records AS r
    JOIN categories AS c ON c.id = r.category_id
"""

INSERT_RECORD = (
    "INSERT INTO records (code, title, category_id, value, status) "
    "VALUES (:code, :title, :category_id, :value, :status)"
)


def _connect() -> sqlite3.Connection:
    """Відкрити з'єднання, рядки якого доступні за назвами колонок."""
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    return connection


def _ensure_category(connection: sqlite3.Connection, category_id: int) -> None:
    """Кинути NotFoundError, якщо категорії не існує."""
    row = connection.execute(
        "SELECT 1 FROM categories WHERE id = ?", (category_id,)
    ).fetchone()
    if row is None:
        raise NotFoundError(f"Категорію {category_id} не знайдено")


def _fetch_record(connection: sqlite3.Connection, record_id: int) -> dict[str, Any]:
    """Отримати запис разом із назвою категорії або кинути NotFoundError."""
    row = connection.execute(RECORD_SELECT + " WHERE r.id = ?", (record_id,)).fetchone()
    if row is None:
        raise NotFoundError(f"Запис {record_id} не знайдено")
    return dict(row)


# ---------- Категорії ----------


def list_categories() -> list[dict[str, Any]]:
    """Повернути всі категорії за зростанням id."""
    with closing(_connect()) as connection:
        rows = connection.execute(
            "SELECT id, name FROM categories ORDER BY id"
        ).fetchall()
        return [dict(row) for row in rows]


def create_category(name: str) -> dict[str, Any]:
    """Створити категорію; дублікат назви — ConflictError."""
    with closing(_connect()) as connection:
        try:
            with connection:
                cursor = connection.execute(
                    "INSERT INTO categories (name) VALUES (?)", (name,)
                )
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"Категорія '{name}' вже існує") from exc
        return {"id": cursor.lastrowid, "name": name}


def delete_category(category_id: int) -> None:
    """Видалити порожню категорію."""
    with closing(_connect()) as connection:
        try:
            with connection:
                cursor = connection.execute(
                    "DELETE FROM categories WHERE id = ?", (category_id,)
                )
                if cursor.rowcount == 0:
                    raise NotFoundError(f"Категорію {category_id} не знайдено")
        except sqlite3.IntegrityError as exc:  # ON DELETE RESTRICT
            raise ConflictError(
                "Категорія містить записи, видалення заборонено"
            ) from exc


# ---------- Записи ----------


def get_record(record_id: int) -> dict[str, Any]:
    """Повернути один запис за id."""
    with closing(_connect()) as connection:
        return _fetch_record(connection, record_id)


def list_records(
    category_id: int | None = None,
    status: str | None = None,
    min_value: float | None = None,
    q: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """Повернути записи з фільтрами (через AND) і поділом на сторінки."""
    conditions: list[str] = []
    params: list[Any] = []
    if category_id is not None:
        conditions.append("r.category_id = ?")
        params.append(category_id)
    if status is not None:
        conditions.append("r.status = ?")
        params.append(status)
    if min_value is not None:
        conditions.append("r.value >= ?")
        params.append(min_value)
    if q is not None:
        conditions.append("instr(r.title, ?) > 0")
        params.append(q)

    sql = RECORD_SELECT
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY r.id LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    with closing(_connect()) as connection:
        return [dict(row) for row in connection.execute(sql, params).fetchall()]


def create_record(data: dict[str, Any]) -> dict[str, Any]:
    """Додати запис; немає категорії — NotFoundError, дублікат — ConflictError."""
    with closing(_connect()) as connection:
        try:
            with connection:
                _ensure_category(connection, data["category_id"])
                cursor = connection.execute(INSERT_RECORD, data)
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"Запис із code '{data['code']}' вже існує") from exc
        return _fetch_record(connection, cursor.lastrowid)


def replace_record(record_id: int, data: dict[str, Any]) -> dict[str, Any]:
    """Повністю замінити змінювані поля запису; id не змінюється."""
    with closing(_connect()) as connection:
        try:
            with connection:
                _fetch_record(connection, record_id)
                _ensure_category(connection, data["category_id"])
                connection.execute(
                    "UPDATE records SET code = :code, title = :title, "
                    "category_id = :category_id, value = :value, status = :status "
                    "WHERE id = :id",
                    {**data, "id": record_id},
                )
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"Запис із code '{data['code']}' вже існує") from exc
        return _fetch_record(connection, record_id)


def delete_record(record_id: int) -> None:
    """Видалити запис за id."""
    with closing(_connect()) as connection, connection:
        cursor = connection.execute("DELETE FROM records WHERE id = ?", (record_id,))
        if cursor.rowcount == 0:
            raise NotFoundError(f"Запис {record_id} не знайдено")


def create_records_bulk(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Атомарно додати пакет записів: зберігаються всі або жоден."""
    with closing(_connect()) as connection:
        try:
            with connection:
                for category_id in sorted({item["category_id"] for item in items}):
                    _ensure_category(connection, category_id)
                ids = [
                    connection.execute(INSERT_RECORD, item).lastrowid for item in items
                ]
        except sqlite3.IntegrityError as exc:
            raise ConflictError("Дублікат code у базі або всередині пакета") from exc
        return [_fetch_record(connection, record_id) for record_id in ids]
