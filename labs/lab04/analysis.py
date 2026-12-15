"""Перевірка відповіді NVD та правило варіанта."""

from __future__ import annotations

import copy
import math
from typing import Any

ALLOWED_VALUES: dict[str, set[str]] = {
    "attackVector": {"NETWORK", "ADJACENT_NETWORK", "LOCAL", "PHYSICAL"},
    "attackComplexity": {"LOW", "HIGH"},
    "privilegesRequired": {"NONE", "LOW", "HIGH"},
    "userInteraction": {"NONE", "REQUIRED"},
    "scope": {"UNCHANGED", "CHANGED"},
    "confidentialityImpact": {"NONE", "LOW", "HIGH"},
    "integrityImpact": {"NONE", "LOW", "HIGH"},
    "availabilityImpact": {"NONE", "LOW", "HIGH"},
}

# variant -> (threshold, field, expected)
VARIANT_RULES: dict[int, tuple[float, str, str]] = {
    1: (7.0, "attackVector", "NETWORK"),
    2: (8.0, "attackComplexity", "LOW"),
    3: (7.0, "privilegesRequired", "NONE"),
    4: (8.0, "userInteraction", "NONE"),
    5: (7.0, "confidentialityImpact", "HIGH"),
    6: (7.0, "integrityImpact", "HIGH"),
    7: (7.0, "availabilityImpact", "HIGH"),
    8: (9.0, "scope", "CHANGED"),
    9: (5.0, "attackVector", "LOCAL"),
    10: (6.0, "privilegesRequired", "LOW"),
    11: (6.0, "userInteraction", "REQUIRED"),
    12: (6.0, "confidentialityImpact", "LOW"),
    13: (6.0, "integrityImpact", "LOW"),
    14: (6.0, "availabilityImpact", "LOW"),
    15: (8.0, "attackComplexity", "HIGH"),
}


def _data_error(message: str) -> ValueError:
    """Створює ValueError для порушення контракту даних."""
    return ValueError(message)


def _optional_str(container: dict[str, Any], key: str) -> str | None:
    """Відсутній ключ -> None; наявний має бути непорожнім рядком."""
    if key not in container:
        return None
    value = container[key]
    if not isinstance(value, str) or not value.strip():
        raise _data_error(f"Поле {key} має бути непорожнім рядком")
    return value


def _english_description(cve: dict[str, Any]) -> str | None:
    if "descriptions" not in cve:
        return None
    descriptions = cve["descriptions"]
    if not isinstance(descriptions, list):
        raise _data_error("descriptions має бути списком")
    chosen = None
    for item in descriptions:
        if not isinstance(item, dict):
            raise _data_error("Елемент descriptions має бути об'єктом")
        lang, value = item.get("lang"), item.get("value")
        if not isinstance(lang, str) or not isinstance(value, str):
            raise _data_error("lang і value в descriptions мають бути рядками")
        if chosen is None and lang == "en" and value.strip():
            chosen = value
    return chosen


def _valid_score(value: Any) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(value)
        and 0 <= value <= 10
    )


def _select_metric(cve: dict[str, Any]) -> dict[str, Any] | None:
    if "metrics" not in cve:
        return None
    metrics = cve["metrics"]
    if not isinstance(metrics, dict):
        raise _data_error("metrics має бути об'єктом")
    if "cvssMetricV31" not in metrics:
        return None
    items = metrics["cvssMetricV31"]
    if not isinstance(items, list):
        raise _data_error("cvssMetricV31 має бути списком")
    if not items:
        return None
    if not all(isinstance(item, dict) for item in items):
        raise _data_error("Елементи cvssMetricV31 мають бути об'єктами")
    for item in items:
        if item.get("type") == "Primary":
            return item
    return items[0]


def extract_record(payload: Any, cve_id: str) -> dict[str, Any] | None:
    """Перевіряє відповідь NVD і повертає внутрішній запис або None.

    Запис - словник із ключами: ``vuln_status`` (str | None),
    ``description`` (str | None), ``cvss_version`` (str | None),
    ``score`` (float | None), ``score_source`` (str | None),
    ``vector`` (str | None), ``cvss_data`` (глибока копія cvssData
    вибраної оцінки або None). Для Rejected, відсутнього статусу та
    відсутньої оцінки поля оцінки дорівнюють None.
    Порушення контракту -> ValueError.
    """
    if not isinstance(payload, dict):
        raise _data_error("Відповідь має бути JSON-об'єктом")
    vulns = payload.get("vulnerabilities")
    if not isinstance(vulns, list):
        raise _data_error("vulnerabilities має бути списком")
    if len(vulns) > 1:
        raise _data_error("Для точного cveId очікується не більше одного запису")
    if not vulns:
        return None
    item = vulns[0]
    if not isinstance(item, dict) or not isinstance(item.get("cve"), dict):
        raise _data_error("Елемент vulnerabilities має містити об'єкт cve")
    cve = item["cve"]
    if cve.get("id") != cve_id:
        raise _data_error("cve.id не збігається із запитаним ідентифікатором")

    record: dict[str, Any] = {
        "vuln_status": _optional_str(cve, "vulnStatus"),
        "description": _english_description(cve),
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "cvss_data": None,
    }
    if record["vuln_status"] in (None, "Rejected"):
        return record

    metric = _select_metric(cve)
    if metric is None:
        return record
    data = metric.get("cvssData")
    if not isinstance(data, dict):
        raise _data_error("cvssData має бути об'єктом")
    if "baseScore" not in data:
        return record  # оцінки немає - брак даних
    if not _valid_score(data["baseScore"]):
        raise _data_error("baseScore має бути скінченним числом від 0 до 10")
    version = _optional_str(data, "version")
    if version is not None and version != "3.1":
        raise _data_error("cvssData.version має дорівнювати 3.1")
    record["cvss_version"] = version
    record["vector"] = _optional_str(data, "vectorString")
    record["score_source"] = _optional_str(metric, "source")
    record["score"] = float(data["baseScore"])
    record["cvss_data"] = copy.deepcopy(data)
    return record


def build_report(
    record: dict[str, Any] | None, cve_id: str, variant: int
) -> dict[str, Any]:
    """Застосовує правило варіанта й повертає словник звіту."""
    if isinstance(variant, bool) or variant not in VARIANT_RULES:
        raise _data_error("Номер варіанта має бути цілим від 1 до 15")
    threshold, field, expected = VARIANT_RULES[variant]
    report: dict[str, Any] = {
        "cve_id": cve_id,
        "variant": variant,
        "description": None,
        "vuln_status": None,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "rule": {"threshold": threshold, "field": field, "expected": expected},
        "observed": None,
        "decision": "not_found",
    }
    if record is None:
        return report

    report["description"] = record["description"]
    report["vuln_status"] = record["vuln_status"]
    if record["vuln_status"] == "Rejected":
        report["decision"] = "rejected"
        return report
    if record["vuln_status"] is None:
        report["decision"] = "insufficient_data"
        return report

    data = record["cvss_data"]
    if record["score"] is None or data is None:
        report["decision"] = "insufficient_data"
        return report

    report["cvss_version"] = record["cvss_version"]
    report["score"] = record["score"]
    report["score_source"] = record["score_source"]
    report["vector"] = record["vector"]
    if field not in data:
        report["decision"] = "insufficient_data"
        return report
    observed = data[field]
    if not isinstance(observed, str) or observed not in ALLOWED_VALUES[field]:
        raise _data_error(f"Недопустиме значення поля {field}")
    report["observed"] = observed
    matches = record["score"] >= threshold and observed == expected
    report["decision"] = "review" if matches else "other"
    return report
