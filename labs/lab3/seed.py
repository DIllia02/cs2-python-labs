
import sqlite3
from contextlib import closing
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from labs.lab3.database import get_connection, initialize_database
from labs.lab3.schemas import RecordCreate

SEED_PATH = Path(__file__).resolve().parent / "data" / "seed.json"


class SeedCategory(BaseModel):

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    id: int = Field(gt=0)
    name: str = Field(min_length=2, max_length=40)


class SeedData(BaseModel):

    model_config = ConfigDict(extra="forbid")

    categories: list[SeedCategory] = Field(min_length=3, max_length=3)
    records: list[RecordCreate] = Field(min_length=8, max_length=8)


def load_seed_data() -> SeedData:
    return SeedData.model_validate_json(SEED_PATH.read_text(encoding="utf-8"))


def seed() -> None:
    initialize_database()
    try:
        data = load_seed_data()
    except (OSError, ValidationError) as exc:
        print(f"Некоректні початкові дані, базу не змінено:\n{exc}")
        return

    with closing(get_connection()) as connection:
        (total,) = connection.execute(
            "SELECT (SELECT COUNT(*) FROM categories) + (SELECT COUNT(*) FROM records)"
        ).fetchone()
        if total:
            print("База вже містить дані — повторне заповнення пропущено.")
            return

        try:
            with connection:
                connection.executemany(
                    "INSERT INTO categories (id, name) VALUES (?, ?)",
                    [(category.id, category.name) for category in data.categories],
                )
                connection.executemany(
                    "INSERT INTO records (code, title, category_id, value, status) "
                    "VALUES (?, ?, ?, ?, ?)",
                    [
                        (r.code, r.title, r.category_id, r.value, r.status)
                        for r in data.records
                    ],
                )
        except sqlite3.IntegrityError as exc:
            print(f"Початкові дані порушують обмеження бази, зміни скасовано: {exc}")
            return

    print(f"Додано категорій: {len(data.categories)}, записів: {len(data.records)}.")


if __name__ == "__main__":
    seed()
