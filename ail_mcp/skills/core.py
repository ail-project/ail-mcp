"""AIL connectivity and instance information."""

from fastmcp.exceptions import ToolError

from ail_mcp import ail


def ail_ping() -> dict:
    """Check that the configured AIL instance accepts the API key and returns pong."""
    result = ail.get("ping", fields={"status"})
    if result.get("status") != "pong":
        raise ToolError("Unexpected AIL ping response. Check AIL_MCP_URL.")
    return result


def ail_get_version() -> dict:
    """Return the version reported by the AIL Framework instance."""
    result = ail.get("version", fields={"version"})
    if "version" not in result:
        raise ToolError("Unexpected AIL version response. Check AIL_MCP_URL.")
    if result["version"] is None:
        result["message"] = "This AIL instance has no recorded version."
    return result
