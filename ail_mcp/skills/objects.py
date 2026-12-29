"""AIL object metadata."""

from fastmcp.exceptions import ToolError

from ail_mcp import ail


# The object endpoint also returns raw content, including nested parent objects.
METADATA_FIELDS = {
    "type", "subtype", "id", "uuid", "tags", "date", "first_seen", "last_seen",
    "last_check", "created_at", "source", "domain", "status", "language",
    "protocol", "network", "address", "nb_messages", "nb_participants",
    "size", "mimetype", "parent",
}


def ail_get_object(
    gid: str | None = None,
    object_type: str | None = None,
    object_id: str | None = None,
    subtype: str | None = None,
) -> dict:
    """Get metadata without raw content. Use a gid such as domain::example.org or supply object_type, object_id and optional subtype."""
    if gid is not None:
        if any(value is not None for value in (object_type, object_id, subtype)):
            raise ToolError("Use either gid or the separate object fields.")
        parts = gid.split(":", 2)
        if len(parts) != 3 or not parts[0].strip() or not parts[2].strip():
            raise ToolError("A gid must have the form type:subtype:id. The subtype can be empty.")
        params = {"gid": gid}
    else:
        if not (object_type and object_type.strip() and object_id and object_id.strip()):
            raise ToolError("Provide gid or both object_type and object_id.")
        params = {"type": object_type, "id": object_id, "subtype": subtype}
    return ail.get("object", params, fields=METADATA_FIELDS)
