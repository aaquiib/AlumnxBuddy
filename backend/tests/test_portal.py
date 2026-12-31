import pytest
from mcp.server import MCPServer

from app.jobs import portal

server = MCPServer("fake portal")


@server.tool()
def search_jobs_by_keyword(keyword: str) -> dict:
    return {"jobs": [{"title": f"{keyword} role", "url": "https://alumnx.com/jobs/1"}]}


@server.tool()
def search_jobs_by_resume(resume_text: str) -> dict:
    raise ValueError("secret-link")


async def test_search_returns_portal_data():
    data = await portal.call("search_jobs_by_keyword", {"keyword": "AI"}, server)
    assert data["jobs"][0] == {"title": "AI role", "url": "https://alumnx.com/jobs/1"}


async def test_post_job_is_blocked():
    with pytest.raises(PermissionError):
        await portal.call("post_job", {}, server)


async def test_portal_failure_is_reported_without_details():
    with pytest.raises(portal.PortalError) as error:
        await portal.call("search_jobs_by_resume", {"resume_text": "x"}, server)
    assert "secret-link" not in str(error.value)
