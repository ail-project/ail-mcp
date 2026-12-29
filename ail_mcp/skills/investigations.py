"""AIL investigations and their associated objects."""

from uuid import UUID

from ail_mcp import ail


def ail_get_investigation(investigation_uuid: UUID) -> dict:
    """Get an accessible investigation and its object references by UUID."""
    # AIL stores investigation identifiers without hyphens.
    return ail.get(f"investigation/{investigation_uuid.hex}")
