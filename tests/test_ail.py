"""Check request policy, bounds and error handling independently of the MCP transport."""

from io import BytesIO
from unittest.mock import Mock

import pytest
import requests
from fastmcp.exceptions import ToolError

from ail_mcp import ail


@pytest.fixture
def get_request(monkeypatch):
    monkeypatch.setenv("AIL_MCP_URL", "https://ail.example.test/")
    monkeypatch.setenv("AIL_MCP_API_KEY", "secret-for-tests")
    monkeypatch.delenv("AIL_MCP_VERIFY_SSL", raising=False)
    response = requests.Response()
    response.status_code = 200
    response.raw = BytesIO(b'{"version":"v6.0"}')
    request = Mock(return_value=response)
    monkeypatch.setattr(ail.requests, "get", request)
    return request


@pytest.mark.parametrize("setting, expected", [(None, True), ("TRUE", True), ("false", False)])
def test_tls_and_request_options(get_request, monkeypatch, setting, expected):
    if setting is not None:
        monkeypatch.setenv("AIL_MCP_VERIFY_SSL", setting)
    assert ail.get("version") == {"version": "v6.0"}
    get_request.assert_called_once_with(
        "https://ail.example.test/api/v1/version", params=None,
        headers={"X-AIL-AUTH": "secret-for-tests", "Accept": "application/json"},
        timeout=(5, 15), verify=expected, allow_redirects=False, stream=True,
    )


@pytest.mark.parametrize("variable, value", [
    ("AIL_MCP_URL", ""),
    ("AIL_MCP_URL", "http://ail.example.test/"),
    ("AIL_MCP_URL", "file:///etc/hosts"),
    ("AIL_MCP_URL", "https://user:password@ail.example.test"),
    ("AIL_MCP_URL", "https://ail.example.test:invalid"),
    ("AIL_MCP_URL", "https://ail.example.test/?param=value"),
    ("AIL_MCP_URL", "https://ail.example.test/#fragment"),
    ("AIL_MCP_API_KEY", ""),
    ("AIL_MCP_API_KEY", "bad\nheader"),
    ("AIL_MCP_VERIFY_SSL", "nope"),
])
def test_bad_configuration_never_sends_request(get_request, monkeypatch, variable, value):
    monkeypatch.setenv(variable, value)
    with pytest.raises(ToolError, match=variable):
        ail.get("version")
    get_request.assert_not_called()


@pytest.mark.parametrize("error, message", [
    (requests.Timeout, "timed out"),
    (requests.exceptions.SSLError, "TLS"),
    (requests.ConnectionError, "reach AIL"),
    (OSError, "reach AIL"),
])
def test_transport_errors_are_sanitized(get_request, error, message):
    get_request.side_effect = error("sensitive details")
    with pytest.raises(ToolError, match=message) as exc:
        ail.get("version")
    assert "sensitive details" not in str(exc.value)


@pytest.mark.parametrize("body", [
    b"not JSON", b"[]", b'{"status":"error","reason":"private"}',
    b'{"errors":[403,"private"]}', b'{"key":"secret-for-tests"}', b'{"count":NaN}',
])
def test_invalid_or_sensitive_response(get_request, body):
    get_request.return_value.raw = BytesIO(body)
    with pytest.raises(ToolError) as exc:
        ail.get("version")
    assert "private" not in str(exc.value)
    assert "secret-for-tests" not in str(exc.value)


def test_response_limit_while_streaming(get_request, monkeypatch):
    monkeypatch.setattr(ail, "MAX_RESPONSE_BYTES", 65536)
    get_request.return_value.raw = BytesIO(b" " * 65536 + b"{}")
    with pytest.raises(ToolError, match="response too large"):
        ail.get("object")


def test_result_limit(get_request, monkeypatch):
    monkeypatch.setattr(ail, "MAX_RESULT_BYTES", 10)
    with pytest.raises(ToolError, match="Result too large"):
        ail.get("version")


def test_filter_before_result_limit(get_request, monkeypatch):
    monkeypatch.setattr(ail, "MAX_RESULT_BYTES", 20)
    get_request.return_value.raw = BytesIO(b'{"id":"123", "content":"private text"}')
    assert ail.get("object", fields={"id"}) == {"id": "123"}
