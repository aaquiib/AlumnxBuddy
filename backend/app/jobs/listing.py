"""Reads job listings: the portal's text results and each job's public page."""

import asyncio
import html
import json
import re

import httpx
from pydantic import BaseModel

from app.jobs import portal

JOB_LINK = re.compile(r"https://alumnx\.com/jobs/[0-9a-f]+")
_JOB = re.compile(
    r"^\d+\. \*\*(?P<title>.+?)\*\*(?: at (?P<company>.+?))?[ ]*\n"
    r"(?P<fields>.*?)\n?\s*Apply: (?P<link>\S+)",
    re.MULTILINE | re.DOTALL,
)
_FIELD = re.compile(r"(Mode|Location|Experience|Skills): (.*)")
_LD_JSON = re.compile(r"<script[^>]*ld\+json[^>]*>(.*?)</script>", re.DOTALL)


class Job(BaseModel):
    link: str
    title: str
    company: str = ""
    mode: str = ""
    locations: list[str] = []
    experience: str = ""
    skills: list[str] = []


def parse_results(text: str) -> list[Job]:
    """Turns the portal's numbered text list into jobs."""
    if text.startswith("No active jobs"):
        return []
    jobs = []
    for match in _JOB.finditer(text):
        fields: dict[str, list[str]] = {}
        name = ""
        # Locations are also separated by " | ", so a part without a label extends the last field.
        for part in match["fields"].strip().split(" | "):
            if labelled := _FIELD.match(part.strip()):
                name = labelled[1]
                fields[name] = [labelled[2]]
            elif name:
                fields[name].append(part.strip())
        if not JOB_LINK.fullmatch(match["link"]):
            continue
        jobs.append(
            Job(
                link=match["link"],
                title=match["title"].strip(),
                company=(match["company"] or "").strip(),
                mode="".join(fields.get("Mode", [])).lower(),
                locations=fields.get("Location", []),
                experience="".join(fields.get("Experience", [])),
                skills=split_skills(", ".join(fields.get("Skills", []))),
            )
        )
    if not jobs:
        raise portal.PortalError("The jobs portal returned results in an unknown format")
    return jobs


def split_skills(text: str) -> list[str]:
    return [s.strip() for s in text.split(",") if s.strip()]


def add_page_details(job: Job, page: str) -> Job:
    """Fills in company and required skills from the job's public page."""
    update: dict = {}
    for block in _LD_JSON.findall(page):
        data = json.loads(block)
        if data.get("@type") == "JobPosting":
            update["company"] = job.company or data.get("hiringOrganization", {}).get("name", "")
    text = html.unescape(re.sub(r"<[^>]+>", "\n", page))
    if found := re.search(r"Required skills:\s*([^\n]+)", text):
        # The page lists all skills; search results show only the first few.
        update["skills"] = split_skills(found[1].strip().rstrip("."))
    return job.model_copy(update=update)


async def with_details(jobs: list[Job]) -> list[Job]:
    """Reads the public pages. If a page fails, the job keeps what the portal returned."""
    limit = asyncio.Semaphore(5)

    async with httpx.AsyncClient(timeout=8) as client:

        async def one(job: Job) -> Job:
            async with limit:
                try:
                    response = await client.get(job.link)
                    response.raise_for_status()
                    return add_page_details(job, response.content.decode("utf-8"))
                except (httpx.HTTPError, ValueError):
                    return job

        return list(await asyncio.gather(*(one(job) for job in jobs)))


async def by_keyword(keyword: str, limit: int = 10) -> list[Job]:
    data = await portal.call("search_jobs_by_keyword", {"keyword": keyword, "topN": limit})
    return parse_results(data)


async def by_resume(resume_text: str, limit: int = 15) -> list[Job]:
    data = await portal.call("search_jobs_by_resume", {"resumeText": resume_text, "topN": limit})
    return parse_results(data)
