"""CLI: перегляд запису CVE з NVD та формування JSON-звіту."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import requests

from labs.lab04 import analysis, api_client
from shared.student import VARIANT_NUMBER

CVE_PATTERN = re.compile(r"CVE-[0-9]{4}-[0-9]{4,}")


class DataError(Exception):
    """Помилка отримання чи читання даних із безпечним повідомленням."""


def cve_type(value: str) -> str:
    """Перевіряє повний збіг ідентифікатора з шаблоном CVE."""
    if not CVE_PATTERN.fullmatch(value):
        raise argparse.ArgumentTypeError("очікується формат CVE-РРРР-NNNN")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Перегляд запису CVE в NVD")
    parser.add_argument("--cve", required=True, type=cve_type)
    parser.add_argument("--input", help="Шлях до локальної відповіді NVD (JSON)")
    return parser


def load_response(path: Path) -> Any:
    """Читає UTF-8 JSON-файл із відповіддю NVD."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _read_local(path: Path) -> Any:
    try:
        return load_response(path)
    except json.JSONDecodeError:
        raise DataError("Файл не містить коректного JSON") from None
    except UnicodeDecodeError:
        raise DataError("Файл не є коректним UTF-8") from None
    except OSError:
        raise DataError("Не вдалося прочитати файл") from None


def _read_remote(cve_id: str) -> Any:
    try:
        return api_client.fetch_response(cve_id)
    except requests.exceptions.HTTPError as exc:
        status = getattr(exc.response, "status_code", "невідомий")
        raise DataError(f"NVD повернув HTTP-помилку, статус {status}") from None
    except api_client.UnexpectedStatusError as exc:
        raise DataError(f"NVD повернув неочікуваний статус {exc.status_code}") from None
    except requests.exceptions.Timeout:
        raise DataError("Перевищено час очікування відповіді NVD") from None
    except requests.exceptions.ConnectionError:
        raise DataError("Не вдалося встановити з'єднання з NVD") from None
    except json.JSONDecodeError:  # включає requests.exceptions.JSONDecodeError
        raise DataError("Відповідь NVD не є коректним JSON") from None
    except requests.exceptions.RequestException:
        raise DataError("Помилка під час запиту до NVD") from None


def _valid_variant(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 15


def main(argv: list[str] | None = None) -> int:
    """Точка входу; повертає код завершення 0, 1 або 2."""
    if not _valid_variant(VARIANT_NUMBER):
        print("Помилка: номер варіанта має бути цілим від 1 до 15", file=sys.stderr)
        return 2
    args = build_parser().parse_args(argv)
    try:
        if args.input is not None:
            payload = _read_local(Path(args.input))
        else:
            payload = _read_remote(args.cve)
    except DataError as exc:
        print(f"Помилка: {exc}", file=sys.stderr)
        return 1
    try:
        record = analysis.extract_record(payload, args.cve)
        report = analysis.build_report(record, args.cve, VARIANT_NUMBER)
    except ValueError as exc:
        print(f"Помилка перевірки даних: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
