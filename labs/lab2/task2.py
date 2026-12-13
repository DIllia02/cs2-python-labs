
from __future__ import annotations

import csv
import json
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


HEADER_WEIGHTS: dict[str, int] = {
    "Strict-Transport-Security": 30,
    "Content-Security-Policy": 30,
    "X-Frame-Options": 20,
    "X-Content-Type-Options": 20,
}
LEAK_HEADERS = ("Server", "X-Powered-By")
LEAK_PENALTY = 5
HSTS_MIN_MAX_AGE = 15_552_000  # ~6 місяців, лише для --strict

GRADES = [(90, "A+"), (80, "A"), (70, "B"), (60, "C"), (50, "D")]
PASS_SCORE = 80
WARN_SCORE = 50

EXIT_OK = 0
EXIT_STRICT_FAIL = 1
EXIT_INPUT_ERROR = 2

VERSION_RE = re.compile(r"[A-Za-z][\w.-]*/\d+(?:\.\d+)*|\b\d+\.\d+(?:\.\d+)*\b")
MAX_AGE_RE = re.compile(r"max-age=(\d+)", re.IGNORECASE)


@dataclass
class ResourceAudit:
    """Результат аудиту одного ресурсу."""

    resource: str
    score: int
    grade: str
    status: str
    missing: list[str] = field(default_factory=list)
    leaks: dict[str, str] = field(default_factory=dict)


# --- Перевірки значень для режиму --strict -----------------------------------


def _hsts_ok(value: str) -> bool:
    m = MAX_AGE_RE.search(value)
    return bool(m) and int(m.group(1)) >= HSTS_MIN_MAX_AGE


def _csp_ok(value: str) -> bool:
    lowered = value.lower()
    return "unsafe-inline" not in lowered and "unsafe-eval" not in lowered


def _xfo_ok(value: str) -> bool:
    return value.strip().upper() in {"DENY", "SAMEORIGIN"}


def _xcto_ok(value: str) -> bool:
    return value.strip().lower() == "nosniff"


STRICT_VALIDATORS: dict[str, Callable[[str], bool]] = {
    "Strict-Transport-Security": _hsts_ok,
    "Content-Security-Policy": _csp_ok,
    "X-Frame-Options": _xfo_ok,
    "X-Content-Type-Options": _xcto_ok,
}


# --- Завантаження даних ------------------------------------------------------


def load_headers(path: Path) -> list[tuple[str, dict[str, str]]]:
    """Читає JSON і повертає список (url, заголовки у нижньому регістрі)."""
    try:
        raw: Any = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc

    if not isinstance(raw, list):
        raise ValueError("Top-level JSON value must be a list of resources")

    result: list[tuple[str, dict[str, str]]] = []
    for index, item in enumerate(raw):
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("url"), str)
            or not isinstance(item.get("headers"), dict)
        ):
            logger.warning("Skipping malformed record #%d", index)
            continue
        # Імена HTTP-заголовків нечутливі до регістру.
        normalized = {str(k).lower(): str(v) for k, v in item["headers"].items()}
        result.append((item["url"], normalized))
    return result


# --- Логіка аудиту -----------------------------------------------------------


def grade_for(score: int) -> str:
    for threshold, letter in GRADES:
        if score >= threshold:
            return letter
    return "F"


def status_for(score: int) -> str:
    if score >= PASS_SCORE:
        return "PASS"
    if score >= WARN_SCORE:
        return "WARN"
    return "FAIL"


def find_leaks(headers: dict[str, str]) -> dict[str, str]:
    leaks: dict[str, str] = {}
    for name in LEAK_HEADERS:
        value = headers.get(name.lower())
        if value and VERSION_RE.search(value):
            leaks[name] = value
    return leaks


def audit_resource(
    url: str, headers: dict[str, str], strict: bool = False
) -> ResourceAudit:
    missing: list[str] = []
    for name in HEADER_WEIGHTS:
        value = headers.get(name.lower())
        if value is None:
            missing.append(name)
        elif strict and not STRICT_VALIDATORS[name](value):
            missing.append(f"{name} (weak value)")

    leaks = find_leaks(headers)
    penalty = sum(
        HEADER_WEIGHTS[m.split(" (")[0]] for m in missing
    ) + LEAK_PENALTY * len(leaks)
    score = max(100 - penalty, 0)
    return ResourceAudit(
        resource=url,
        score=score,
        grade=grade_for(score),
        status=status_for(score),
        missing=missing,
        leaks=leaks,
    )


# --- Виведення та збереження -------------------------------------------------


def print_table(results: list[ResourceAudit]) -> None:
    print(f"{'Target Resource':<36}{'Score':<16}{'Status':<8}Missing Security Headers")
    print("-" * 100)
    for r in results:
        score = f"{r.score}/100 ({r.grade})"
        missing = ", ".join(r.missing) or "None"
        print(f"{r.resource:<36}{score:<16}{r.status:<8}{missing}")

    leaking = [r for r in results if r.leaks]
    if leaking:
        print("\n=== Server Software Leak Alerts ===")
        for r in leaking:
            for header, value in r.leaks.items():
                print(f"[LEAK] {r.resource} leaks version in '{header}': {value}")


def write_csv(path: Path, results: list[ResourceAudit]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = ["resource", "score", "grade", "status", "missing", "leaks"]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for r in results:
            writer.writerow(
                {
                    "resource": r.resource,
                    "score": r.score,
                    "grade": r.grade,
                    "status": r.status,
                    "missing": "; ".join(r.missing),
                    "leaks": "; ".join(f"{k}: {v}" for k, v in r.leaks.items()),
                }
            )


def setup_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s [%(levelname)s] %(message)s",
    )


def run_audit(
    headers_file: Path, output_csv: Path, strict: bool, log_level: str
) -> int:
    """Головна функція утиліти. Повертає код завершення."""
    setup_logging(log_level)
    logger.info("Auditing HTTP response headers from %s...", headers_file)

    try:
        records = load_headers(headers_file)
    except FileNotFoundError:
        logger.error("Input file not found: %s", headers_file)
        return EXIT_INPUT_ERROR
    except (ValueError, OSError) as exc:
        logger.error("Cannot read input: %s", exc)
        return EXIT_INPUT_ERROR

    results: list[ResourceAudit] = []
    for url, headers in records:
        audit = audit_resource(url, headers, strict)
        for header in audit.missing:
            logger.warning("%s: missing security header %s", url, header)
        results.append(audit)

    print_table(results)

    try:
        write_csv(output_csv, results)
    except OSError as exc:
        logger.error("Cannot write report %s: %s", output_csv, exc)
        return EXIT_INPUT_ERROR
    logger.info("Header audit report generated at %s", output_csv)

    if strict and any(r.status == "FAIL" for r in results):
        return EXIT_STRICT_FAIL
    return EXIT_OK

