"""Конвеєр: HTML -> очищення -> зведення -> кореляція -> файли."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from labs.lab05 import analysis
from labs.lab05.parsing import parse_page
from shared.student import VARIANT_NUMBER

PAGE_FILES = ("page_1.html", "page_2.html")
# Налаштування лише власного варіанта: погода, y = швидкість вітру, м/с.
VARIANT_SETTINGS = {9: {"threshold": 15}}


def read_page(input_dir: Path, name: str) -> str:
    """Читає один UTF-8 HTML-файл."""
    return (input_dir / name).read_text(encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Аналіз двох HTML-сторінок")
    parser.add_argument("--input-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    return parser


def _fail(message: str) -> int:
    print(f"Помилка: {message}", file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> int:
    """Повертає 0 за успіху та ненульовий код за помилки."""
    args = build_parser().parse_args(argv)
    settings = VARIANT_SETTINGS.get(VARIANT_NUMBER)
    if settings is None:
        print(
            f"Помилка: немає налаштувань для варіанта {VARIANT_NUMBER}", file=sys.stderr
        )
        return 2
    threshold = settings["threshold"]

    frames = []
    for name in PAGE_FILES:
        try:
            html = read_page(args.input_dir, name)
        except FileNotFoundError:
            return _fail(f"файл не знайдено: {args.input_dir / name}")
        except UnicodeDecodeError:
            return _fail(f"файл {args.input_dir / name} не є коректним UTF-8")
        except OSError:
            return _fail(f"не вдалося прочитати {args.input_dir / name}")
        try:
            frames.append(pd.DataFrame(parse_page(html, name)))
        except ValueError as exc:
            return _fail(f"неправильна структура сторінки: {exc}")
    raw = pd.concat(frames, ignore_index=True)

    clean, rejected, duplicate_count = analysis.clean_records(raw)
    if clean.empty:
        return _fail("після очищення немає придатних рядків")
    try:
        quality = analysis.build_quality(
            len(raw), len(rejected), duplicate_count, clean
        )
        summary_df = analysis.group_summary(clean, threshold)
        summary = {
            "variant": VARIANT_NUMBER,
            "threshold": threshold,
            "quality": quality,
            "numpy_summary": analysis.numpy_summary(clean),
            "correlation": analysis.correlation_report(clean),
        }
        summary_text = json.dumps(
            summary, ensure_ascii=False, indent=2, allow_nan=False
        )
    except (analysis.ComputationError, ValueError) as exc:
        return _fail(f"помилка обчислення: {exc}")

    out = args.output_dir
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        return _fail(f"каталог результатів не порожній або не є каталогом: {out}")
    try:
        out.mkdir(parents=True, exist_ok=True)
        clean_out = clean.copy()
        clean_out["observed_at"] = clean_out["observed_at"].dt.strftime("%Y-%m-%d")
        clean_out.to_csv(out / "clean.csv", index=False, encoding="utf-8")
        rejected.to_csv(out / "rejected.csv", index=False, encoding="utf-8")
        summary_df.to_csv(out / "group_summary.csv", index=False, encoding="utf-8")
        (out / "summary.json").write_text(summary_text + "\n", encoding="utf-8")
    except OSError:
        return _fail(f"запис не вдався, результат у {out} неповний")
    print(f"Готово. Результати збережено у {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
