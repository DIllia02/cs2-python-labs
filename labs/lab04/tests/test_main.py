import json
from pathlib import Path
from unittest.mock import Mock

import pytest
import requests

from labs.lab04 import main as cli

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "nvd_sample.json"
CVE = "CVE-2099-10001"


@pytest.fixture
def no_network(monkeypatch):
    fail = Mock(side_effect=AssertionError("мережу не можна викликати"))
    monkeypatch.setattr(cli.api_client, "fetch_response", fail)
    return fail


def test_local_run_outputs_report(no_network, capsys):
    code = cli.main(["--cve", CVE, "--input", str(SAMPLE)])
    captured = capsys.readouterr()
    report = json.loads(captured.out)
    assert code == 0 and captured.err == ""
    assert report["decision"] == "other"
    assert report["variant"] == 9
    assert report["observed"] == "NETWORK"
    no_network.assert_not_called()


def test_variant_1_gives_review(no_network, monkeypatch, capsys):
    monkeypatch.setattr(cli, "VARIANT_NUMBER", 1)
    assert cli.main(["--cve", CVE, "--input", str(SAMPLE)]) == 0
    assert json.loads(capsys.readouterr().out)["decision"] == "review"


def test_invalid_json_file(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert cli.main(["--cve", CVE, "--input", str(bad)]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "JSON" in captured.err
    assert "Traceback" not in captured.err


def test_missing_file(tmp_path, capsys):
    assert cli.main(["--cve", CVE, "--input", str(tmp_path / "none.json")]) == 1
    assert capsys.readouterr().err != ""


@pytest.mark.parametrize(
    "value", ["cve-2021-44228", "CVE-2021-123", "CVE-21-1234", "CVE-2021-1234x"]
)
def test_invalid_cve_exits_2(value):
    with pytest.raises(SystemExit) as exc:
        cli.main(["--cve", value])
    assert exc.value.code == 2


def test_missing_cve_exits_2():
    with pytest.raises(SystemExit) as exc:
        cli.main([])
    assert exc.value.code == 2


@pytest.mark.parametrize("value", [0, 16, True, "9", 9.0])
def test_invalid_variant_returns_2(monkeypatch, capsys, value):
    monkeypatch.setattr(cli, "VARIANT_NUMBER", value)
    assert cli.main(["--cve", CVE, "--input", str(SAMPLE)]) == 2
    assert capsys.readouterr().out == ""


def test_remote_mode_uses_client(monkeypatch, capsys):
    payload = {"vulnerabilities": []}
    fake = Mock(return_value=payload)
    monkeypatch.setattr(cli.api_client, "fetch_response", fake)
    assert cli.main(["--cve", CVE]) == 0
    fake.assert_called_once_with(CVE)
    assert json.loads(capsys.readouterr().out)["decision"] == "not_found"


def test_http_404_is_error_not_not_found(monkeypatch, capsys):
    response = Mock(spec=requests.Response)
    response.status_code = 404
    error = requests.exceptions.HTTPError("secret body", response=response)
    monkeypatch.setattr(cli.api_client, "fetch_response", Mock(side_effect=error))
    assert cli.main(["--cve", CVE]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "404" in captured.err and "secret body" not in captured.err


@pytest.mark.parametrize(
    "error",
    [requests.exceptions.ReadTimeout("x"), requests.exceptions.ConnectionError("x")],
)
def test_network_errors_return_1(monkeypatch, capsys, error):
    monkeypatch.setattr(cli.api_client, "fetch_response", Mock(side_effect=error))
    assert cli.main(["--cve", CVE]) == 1
    assert capsys.readouterr().err != ""


def test_invalid_structure_returns_1(tmp_path, capsys):
    path = tmp_path / "x.json"
    path.write_text(json.dumps({"vulnerabilities": {}}), encoding="utf-8")
    assert cli.main(["--cve", CVE, "--input", str(path)]) == 1
    assert "перевірки" in capsys.readouterr().err
