"""Read-only transport for the AIL v1 API."""

import json
import os
from urllib.parse import urlsplit

import requests
from fastmcp.exceptions import ToolError


# AIL may include full object content even when the caller only wants metadata.
MAX_RESPONSE_BYTES = 4 * 1024 * 1024
MAX_RESULT_BYTES = 64 * 1024
HTTP_ERRORS = {
    400: "AIL rejected the request. Check the arguments and API key format.",
    401: "AIL authentication failed. Check AIL_MCP_API_KEY.",
    403: "The AIL account does not have permission for this request.",
    404: "AIL could not find this record or endpoint.",
    429: "AIL rate limit reached. Try again later.",
}


def _settings() -> tuple[str, str, bool]:
    """Read configuration at call time so discovery works without credentials."""
    url = os.getenv("AIL_MCP_URL", "").strip().rstrip("/")
    key = os.getenv("AIL_MCP_API_KEY", "").strip()
    verify = os.getenv("AIL_MCP_VERIFY_SSL", "true").strip().lower()
    if not url or not key:
        raise ToolError("Set AIL_MCP_URL and AIL_MCP_API_KEY in the server environment.")
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise ToolError("Invalid AIL_MCP_URL.") from None
    if not parts.hostname or parts.username is not None or parts.query or parts.fragment or port == 0:
        raise ToolError("Set AIL_MCP_URL to the AIL base URL without credentials, query or fragment.")
    local_http = parts.scheme == "http" and parts.hostname in {"localhost", "127.0.0.1", "::1"}
    if parts.scheme != "https" and not local_http:
        raise ToolError("AIL_MCP_URL must use HTTPS except on loopback.")
    if verify not in {"true", "false"}:
        raise ToolError("AIL_MCP_VERIFY_SSL must be true or false.")
    if not key.isascii() or not key.isprintable():
        raise ToolError("Invalid AIL_MCP_API_KEY.")
    return url, key, verify == "true"


def _read_json(response: requests.Response) -> dict:
    status = response.status_code
    if 300 <= status < 400:
        raise ToolError("AIL redirected the request. Set AIL_MCP_URL to the final base URL.")
    if status != 200:
        raise ToolError(HTTP_ERRORS.get(status, f"AIL returned HTTP {status}."))

    body = bytearray()
    for chunk in response.iter_content(chunk_size=65536):
        if len(body) + len(chunk) > MAX_RESPONSE_BYTES:
            raise ToolError("AIL response too large. Request a smaller page or use the AIL interface.")
        body.extend(chunk)
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        raise ToolError("AIL returned invalid JSON. Check AIL_MCP_URL.") from None
    if not isinstance(data, dict) or data.get("status") == "error" or "errors" in data:
        raise ToolError("Unexpected response from the AIL API.")
    return data


def get(path: str, params: dict | None = None, *, fields: set[str] | None = None) -> dict:
    """Fetch one fixed endpoint. Never forward upstream error bodies or request headers."""
    url, key, verify = _settings()
    try:
        with requests.get(
            f"{url}/api/v1/{path}",
            params=params,
            headers={"X-AIL-AUTH": key, "Accept": "application/json"},
            timeout=(5, 15),
            verify=verify,
            allow_redirects=False,
            stream=True,
        ) as response:
            data = _read_json(response)
    except requests.exceptions.SSLError:
        raise ToolError("AIL TLS verification failed. Check the certificate and CA bundle.") from None
    except requests.Timeout:
        raise ToolError("The AIL request timed out.") from None
    except (requests.RequestException, OSError):
        raise ToolError("Could not reach AIL. Check the server URL and connection.") from None

    if fields is not None:
        data = {field: value for field, value in data.items() if field in fields}
    try:
        encoded = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
    except (ValueError, RecursionError):
        raise ToolError("AIL returned data that cannot be represented as JSON.") from None
    if len(encoded) > MAX_RESULT_BYTES:
        raise ToolError("Result too large. Request a smaller page or use the AIL interface.")
    if key.encode() in encoded:
        raise ToolError("AIL returned a credential. The result was withheld.")
    return data
