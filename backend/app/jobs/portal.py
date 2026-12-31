"""Client for the Alumnx Jobs MCP server. It can only search."""

import json
import logging
from typing import Any

from mcp import Client

from app.config import get_settings

SEARCH_TOOLS = frozenset({"search_jobs_by_keyword", "search_jobs_by_resume"})
TIMEOUT_SECONDS = 20

# These libraries log full request URLs at INFO, and our URL contains the personal link.
for _name in ("httpx", "httpx2", "mcp"):
    logging.getLogger(_name).setLevel(logging.WARNING)


class PortalError(Exception):
    """The jobs portal could not be searched. Never contains the personal MCP link."""


async def call(tool: str, arguments: dict[str, Any], server: Any = None) -> Any:
    """Runs one search tool and returns its data. `server` is replaced in tests."""
    if tool not in SEARCH_TOOLS:
        raise PermissionError(f"Tool not allowed: {tool}")
    target = server or get_settings().alumnx_mcp_url.get_secret_value()
    if not target:
        raise PortalError("The jobs portal is not configured")
    try:
        async with Client(target, read_timeout_seconds=TIMEOUT_SECONDS) as client:
            result = await client.call_tool(tool, arguments)
    except Exception as error:  # noqa: BLE001 - any failure means "portal unavailable"
        # "from None" keeps the personal link in the original error out of logs.
        raise PortalError(f"The jobs portal did not respond ({type(error).__name__})") from None
    if result.is_error:
        raise PortalError("The jobs portal returned an error")
    if result.structured_content is not None:
        return result.structured_content
    text = "\n".join(c.text for c in result.content if c.type == "text")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text
