from unittest.mock import Mock

import pytest
import requests

from labs.lab04 import api_client


def make_response(status=200, payload=None):
    response = Mock(spec=requests.Response)
    response.status_code = status
    response.json.return_value = payload if payload is not None else {}
    return response


def test_fetch_uses_expected_request(monkeypatch):
    payload = {"startIndex": 0, "totalResults": 0, "vulnerabilities": []}
    response = make_response(200, payload)
    fake_get = Mock(return_value=response)
    monkeypatch.setattr(api_client.requests, "get", fake_get)
    assert api_client.fetch_response("CVE-2099-10001") == payload
    fake_get.assert_called_once_with(
        "https://services.nvd.nist.gov/rest/json/cves/2.0",
        params={"cveId": "CVE-2099-10001"},
        headers={"Accept": "application/json"},
        timeout=(3.05, 10),
        allow_redirects=False,
    )
    response.raise_for_status.assert_called_once_with()


def test_headers_without_key():
    assert api_client.build_headers() == {"Accept": "application/json"}


@pytest.mark.parametrize("value", ["", "   "])
def test_blank_key_ignored(monkeypatch, value):
    monkeypatch.setenv("NVD_API_KEY", value)
    assert api_client.build_headers() == {"Accept": "application/json"}


def test_headers_with_fake_key(monkeypatch):
    monkeypatch.setenv("NVD_API_KEY", "  fake-key  ")
    assert api_client.build_headers() == {
        "Accept": "application/json",
        "apiKey": "fake-key",
    }


def test_key_sent_in_header_not_params(monkeypatch):
    monkeypatch.setenv("NVD_API_KEY", "fake-key")
    fake_get = Mock(return_value=make_response())
    monkeypatch.setattr(api_client.requests, "get", fake_get)
    api_client.fetch_response("CVE-2099-10001")
    kwargs = fake_get.call_args.kwargs
    assert kwargs["headers"]["apiKey"] == "fake-key"
    assert kwargs["params"] == {"cveId": "CVE-2099-10001"}


def test_http_error_propagates(monkeypatch):
    response = make_response(500)
    response.raise_for_status.side_effect = requests.exceptions.HTTPError(
        response=response
    )
    monkeypatch.setattr(api_client.requests, "get", Mock(return_value=response))
    with pytest.raises(requests.exceptions.HTTPError):
        api_client.fetch_response("CVE-2099-10001")


@pytest.mark.parametrize(
    "error", [requests.exceptions.ConnectTimeout, requests.exceptions.ConnectionError]
)
def test_network_errors_propagate(monkeypatch, error):
    monkeypatch.setattr(api_client.requests, "get", Mock(side_effect=error("x")))
    with pytest.raises(error):
        api_client.fetch_response("CVE-2099-10001")


def test_unexpected_status(monkeypatch):
    monkeypatch.setattr(
        api_client.requests, "get", Mock(return_value=make_response(204))
    )
    with pytest.raises(api_client.UnexpectedStatusError):
        api_client.fetch_response("CVE-2099-10001")


def test_invalid_json(monkeypatch):
    response = make_response()
    response.json.side_effect = requests.exceptions.JSONDecodeError(
        "Invalid JSON", "{", 1
    )
    monkeypatch.setattr(api_client.requests, "get", Mock(return_value=response))
    with pytest.raises(requests.exceptions.JSONDecodeError):
        api_client.fetch_response("CVE-2099-10001")
