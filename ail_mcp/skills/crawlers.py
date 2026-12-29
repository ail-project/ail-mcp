"""AIL crawler statistics."""

from typing import Literal

from ail_mcp import ail


def ail_get_crawler_stats(domain_type: Literal["web", "onion", "i2p"] | None = None) -> dict:
    """Get queue sizes and today's up, down and crawled counts for one network or all three."""
    return ail.get("crawler/stats", {"domain_type": domain_type})
