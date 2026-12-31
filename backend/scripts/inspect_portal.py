"""Shows what the jobs portal offers and returns. Only lists tools and runs one search.

Run: uv run python backend/scripts/inspect_portal.py "AI Engineer"
"""

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mcp import Client

from app.config import get_settings
from app.jobs.portal import SEARCH_TOOLS, TIMEOUT_SECONDS, call


async def main(keyword: str) -> None:
    url = get_settings().alumnx_mcp_url.get_secret_value()
    if not url:
        sys.exit("Set ALUMNX_MCP_URL in .env first")
    schemas = {}
    async with Client(url, read_timeout_seconds=TIMEOUT_SECONDS) as client:
        for tool in (await client.list_tools()).tools:
            allowed = tool.name in SEARCH_TOOLS
            print(f"{tool.name} {'(allowed)' if allowed else '(blocked)'}")
            if allowed:
                schemas[tool.name] = tool.input_schema
                print(json.dumps(tool.input_schema, indent=2))
    argument = next(iter(schemas["search_jobs_by_keyword"]["properties"]))
    result = await call("search_jobs_by_keyword", {argument: keyword})
    print(json.dumps(result, indent=2, ensure_ascii=False)[:6000])


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "AI Engineer"))
