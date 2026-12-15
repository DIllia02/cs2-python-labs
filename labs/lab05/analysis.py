"""Очищення, зведення та обчислення."""

from __future__ import annotations

import math
import re
from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import pearsonr

from labs.lab05.parsing import RAW_COLUMNS

MISSING_Y = {"", "—"}
GROUPS = {"group-1", "group-2", "group-3", "group-4"}
NUMBER_RE = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
CLEAN_COLUMNS = RAW_COLUMNS
SUMMARY_COLUMNS = [
    "group",
    "rows",
    "known_y",
    "missing_y",
    "mean_y",
    "median_y",
    "above_count",
]


class ComputationError(Exception):
    """Помилка обчислення (NaN, нескінченність, неузгоджені показники)."""


def parse_number(text: str) -> float:
    """Перетворює текст на скінченне невід'ємне число (кома або крапка)."""
    value_text = text.strip().replace(",", ".")
    if not NUMBER_RE.fullmatch(value_text):
        raise ValueError("некоректний числовий текст")
    value = float(value_text)
    if not math.isfinite(value):
        raise ValueError("число не є скінченним")
    if value < 0:
        raise ValueError("від'ємне число")
    return value


def _valid_date(text: str) -> bool:
    if not DATE_RE.fullmatch(text):
        return False
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def _check_row(row: dict[str, Any]) -> tuple[str | None, float, float]:
    """Повертає (причина відхилення | None, x, y); y=NaN для пропуску."""
    nan = float("nan")
    if not str(row["record_id"]).strip():
        return "порожній record_id", nan, nan
    if not _valid_date(str(row["observed_at"]).strip()):
        return "некоректна дата observed_at", nan, nan
    if str(row["group"]).strip() not in GROUPS:
        return "невідома група", nan, nan
    try:
        x = parse_number(str(row["x"]))
    except ValueError as exc:
        return f"x: {exc}", nan, nan
    y_text = str(row["y"]).strip()
    if y_text in MISSING_Y:
        return None, x, nan
    try:
        y = parse_number(y_text)
    except ValueError as exc:
        return f"y: {exc}", nan, nan
    return None, x, y


def clean_records(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, int]:
    """Очищує первинну таблицю.

    Повертає (clean, rejected, duplicate_count). Дублікати за record_id
    видаляються лише серед придатних рядків; лишається перша поява.
    """
    valid: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for row in raw.to_dict("records"):
        reason, x, y = _check_row(row)
        if reason is not None:
            rejected.append({**row, "reason": reason})
            continue
        valid.append(
            {
                "source_file": row["source_file"],
                "card_index": row["card_index"],
                "record_id": str(row["record_id"]).strip(),
                "observed_at": str(row["observed_at"]).strip(),
                "group": str(row["group"]).strip(),
                "x": x,
                "y": y,
            }
        )
    valid_df = pd.DataFrame(valid, columns=CLEAN_COLUMNS)
    clean = valid_df.drop_duplicates(subset="record_id", keep="first").reset_index(
        drop=True
    )
    clean["observed_at"] = pd.to_datetime(clean["observed_at"], format="%Y-%m-%d")
    clean["x"] = clean["x"].astype(float)
    clean["y"] = clean["y"].astype(float)
    duplicate_count = len(valid_df) - len(clean)
    rejected_df = pd.DataFrame(rejected, columns=[*RAW_COLUMNS, "reason"])
    return clean, rejected_df, duplicate_count


def build_quality(
    raw_count: int, rejected_count: int, duplicate_count: int, clean: pd.DataFrame
) -> dict[str, int]:
    """Показники якості з перевіркою балансу рядків."""
    clean_count = len(clean)
    if raw_count != rejected_count + duplicate_count + clean_count:
        raise ComputationError("raw_count не дорівнює сумі втрат і чистих рядків")
    return {
        "raw_count": int(raw_count),
        "rejected_count": int(rejected_count),
        "duplicate_count": int(duplicate_count),
        "clean_count": int(clean_count),
        "missing_y_count": int(clean["y"].isna().sum()),
    }


def group_summary(clean: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Зведення за групами (відсортоване за group)."""
    rows = []
    for group, part in clean.groupby("group", sort=True):
        known = part["y"].dropna()
        rows.append(
            {
                "group": group,
                "rows": len(part),
                "known_y": int(known.size),
                "missing_y": int(len(part) - known.size),
                "mean_y": float(known.mean()) if known.size else None,
                "median_y": float(known.median()) if known.size else None,
                "above_count": int((known >= threshold).sum()),
            }
        )
    return pd.DataFrame(rows, columns=SUMMARY_COLUMNS)


def numpy_summary(clean: pd.DataFrame) -> dict[str, float | None]:
    """Середнє та стандартне відхилення (ddof=0) відомих y."""
    values = clean["y"].dropna().to_numpy(dtype=float)
    if values.size == 0:
        return {"mean_y": None, "std_y": None}
    if not np.all(np.isfinite(values)):
        raise ComputationError("відомі y містять нескінченність або NaN")
    mean = float(np.mean(values))
    std = float(np.std(values, ddof=0))
    if not (math.isfinite(mean) and math.isfinite(std)):
        raise ComputationError("середнє або стандартне відхилення не визначені")
    return {"mean_y": mean, "std_y": std}


def pearson_result(frame: pd.DataFrame) -> dict[str, Any]:
    """Кореляція Пірсона за повними парами (x, y)."""
    pairs = frame[["x", "y"]].dropna()
    count = len(pairs)
    if count < 3:
        return {"pairs": count, "r": None, "status": "insufficient_data"}
    xs = pairs["x"].to_numpy(dtype=float)
    ys = pairs["y"].to_numpy(dtype=float)
    if np.ptp(xs) == 0 or np.ptp(ys) == 0:
        return {"pairs": count, "r": None, "status": "constant_input"}
    r = float(pearsonr(xs, ys).statistic)
    if not math.isfinite(r):
        raise ComputationError("коефіцієнт кореляції не визначений")
    return {"pairs": count, "r": r, "status": "ok"}


def correlation_report(clean: pd.DataFrame) -> dict[str, Any]:
    """Кореляція для всього набору та для кожної групи."""
    return {
        "overall": pearson_result(clean),
        "by_group": {
            group: pearson_result(part)
            for group, part in clean.groupby("group", sort=True)
        },
    }
