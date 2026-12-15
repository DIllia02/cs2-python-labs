import copy
import json
from pathlib import Path

import pytest

from labs.lab04 import analysis

CVE = "CVE-2099-10001"
SAMPLE = Path(__file__).resolve().parents[1] / "data" / "nvd_sample.json"


def metric(score=9.8, vector="LOCAL", source="nvd@nist.gov", kind="Primary"):
    return {
        "source": source,
        "type": kind,
        "cvssData": {
            "version": "3.1",
            "vectorString": "CVSS:3.1/AV:L/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
            "attackVector": vector,
            "baseScore": score,
        },
    }


def make_payload(metrics=None, status="Analyzed"):
    cve = {
        "id": CVE,
        "descriptions": [{"lang": "en", "value": "Synthetic."}],
    }
    if status is not None:
        cve["vulnStatus"] = status
    if metrics is not None:
        cve["metrics"] = {"cvssMetricV31": metrics}
    return {"vulnerabilities": [{"cve": cve}]}


def report(payload, variant=9):
    return analysis.build_report(analysis.extract_record(payload, CVE), CVE, variant)


@pytest.fixture
def sample():
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "score, vector, expected",
    [
        (4.9, "LOCAL", "other"),
        (5.0, "LOCAL", "review"),
        (5.1, "LOCAL", "review"),
        (9.8, "NETWORK", "other"),
    ],
)
def test_variant_9_rule(score, vector, expected):
    assert report(make_payload([metric(score, vector)]))["decision"] == expected


def test_report_fields_for_review():
    result = report(make_payload([metric(6.0)]))
    assert result["score"] == 6.0
    assert result["observed"] == "LOCAL"
    assert result["score_source"] == "nvd@nist.gov"
    assert result["cvss_version"] == "3.1"
    assert result["rule"] == {
        "threshold": 5.0,
        "field": "attackVector",
        "expected": "LOCAL",
    }


def test_not_found():
    result = report({"vulnerabilities": []})
    assert result["decision"] == "not_found"
    assert result["score"] is None and result["description"] is None
    assert result["rule"]["field"] == "attackVector"
    assert result["cve_id"] == CVE and result["variant"] == 9


def test_rejected_ignores_high_score():
    result = report(make_payload([metric(9.9)], status="Rejected"))
    assert result["decision"] == "rejected"
    assert result["vuln_status"] == "Rejected"
    assert result["score"] is None and result["observed"] is None
    assert result["description"] == "Synthetic."


def test_missing_status_is_insufficient():
    result = report(make_payload([metric()], status=None))
    assert result["decision"] == "insufficient_data"
    assert result["vuln_status"] is None and result["score"] is None


@pytest.mark.parametrize("metrics", [None, []])
def test_missing_score_is_insufficient(metrics):
    result = report(make_payload(metrics))
    assert result["decision"] == "insufficient_data"
    assert result["score"] is None


def test_missing_required_field_is_insufficient():
    item = metric()
    del item["cvssData"]["attackVector"]
    result = report(make_payload([item]))
    assert result["decision"] == "insufficient_data"
    assert result["score"] == 9.8 and result["observed"] is None


def test_primary_has_priority_over_secondary():
    payload = make_payload(
        [
            metric(1.0, "NETWORK", "other", "Secondary"),
            metric(6.0, "LOCAL", "p", "Primary"),
        ]
    )
    result = report(payload)
    assert result["score"] == 6.0
    assert result["score_source"] == "p"
    assert result["decision"] == "review"


def test_first_metric_without_primary():
    payload = make_payload(
        [
            metric(2.0, "NETWORK", "a", "Secondary"),
            metric(9.0, "LOCAL", "b", "Secondary"),
        ]
    )
    result = report(payload)
    assert result["score"] == 2.0 and result["score_source"] == "a"


def bad_score(value):
    return make_payload([metric(score=value)])


@pytest.mark.parametrize(
    "payload",
    [
        bad_score("9.8"),
        bad_score(True),
        bad_score(float("nan")),
        bad_score(float("inf")),
        bad_score(11),
        bad_score(-0.1),
        bad_score(None),
        make_payload([metric(vector=None)]),
        make_payload([metric(vector="BOGUS")]),
        {"vulnerabilities": "x"},
        [],
    ],
)
def test_invalid_data_raises(payload):
    with pytest.raises(ValueError):
        report(payload)


def test_invalid_structure_raises():
    payload = make_payload()
    payload["vulnerabilities"][0]["cve"]["metrics"] = None
    with pytest.raises(ValueError):
        analysis.extract_record(payload, CVE)
    payload["vulnerabilities"][0]["cve"]["metrics"] = {"cvssMetricV31": None}
    with pytest.raises(ValueError):
        analysis.extract_record(payload, CVE)


def test_id_mismatch_and_two_items_raise():
    with pytest.raises(ValueError):
        analysis.extract_record(make_payload(), "CVE-2099-99999")
    payload = make_payload()
    payload["vulnerabilities"].append(copy.deepcopy(payload["vulnerabilities"][0]))
    with pytest.raises(ValueError):
        analysis.extract_record(payload, CVE)


def test_wrong_version_raises():
    item = metric()
    item["cvssData"]["version"] = "3.0"
    with pytest.raises(ValueError):
        report(make_payload([item]))


def test_payload_not_mutated(sample):
    before = copy.deepcopy(sample)
    report(sample)
    assert sample == before


@pytest.mark.parametrize(
    "variant, expected",
    [(1, "review"), (7, "review"), (8, "other"), (9, "other"), (15, "other")],
)
def test_sample_decisions(sample, variant, expected):
    assert report(sample, variant)["decision"] == expected


def test_invalid_variant_raises():
    with pytest.raises(ValueError):
        analysis.build_report(None, CVE, 16)
