"""HTML -> первинні записи."""

from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup, Tag

CONTAINER_SELECTOR = "main#measurements"
CARD_SELECTOR = "article.measurement"
RAW_COLUMNS = [
    "source_file",
    "card_index",
    "record_id",
    "observed_at",
    "group",
    "x",
    "y",
]


def _field_text(card: Tag, selector: str) -> str:
    element = card.select_one(selector)
    return element.get_text(" ", strip=True) if element is not None else ""


def parse_page(html: str, source_file: str) -> list[dict[str, Any]]:
    """Повертає первинні записи з карток у main#measurements.

    Елементи поза контейнером ігноруються. Відсутнє поле -> порожній рядок.
    Якщо контейнера або карток немає, піднімає ValueError.
    """
    soup = BeautifulSoup(html, "html.parser")
    container = soup.select_one(CONTAINER_SELECTOR)
    if container is None:
        raise ValueError(f"{source_file}: немає контейнера {CONTAINER_SELECTOR}")
    cards = container.select(CARD_SELECTOR)
    if not cards:
        raise ValueError(f"{source_file}: у контейнері немає карток")
    records = []
    for index, card in enumerate(cards, start=1):
        time_element = card.select_one("time")
        observed = time_element.get("datetime", "") if time_element else ""
        records.append(
            {
                "source_file": source_file,
                "card_index": index,
                "record_id": str(card.get("data-id", "")).strip(),
                "observed_at": str(observed).strip(),
                "group": _field_text(card, ".group"),
                "x": _field_text(card, ".x"),
                "y": _field_text(card, ".y"),
            }
        )
    return records
