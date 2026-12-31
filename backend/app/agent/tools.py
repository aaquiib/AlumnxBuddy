"""The agent's three tools. Each returns text for the model and may add data for the chat."""

import asyncio
from dataclasses import dataclass, field

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app import llm
from app.agent.prompts import EXPLAIN
from app.jobs import listing
from app.jobs.portal import PortalError
from app.jobs.ranking import Profile, RankedJob, rank, skill_gaps
from app.kb.search import Passage, search

PORTAL_DOWN = (
    "The jobs portal is not responding. Tell the user, and suggest trying again shortly "
    "or browsing alumnx.com/jobs."
)


@dataclass
class Turn:
    """Everything one user message collects while the agent works on it."""

    profile: Profile | None = None
    recommended: list[RankedJob] = field(default_factory=list)
    passages: dict[int, Passage] = field(default_factory=dict)
    cards: list[RankedJob] = field(default_factory=list)
    searched_kb: bool = False
    profile_changed: bool = False
    recommended_changed: bool = False


# The model sees only these names, descriptions and arguments. The code below runs them.


@tool
def search_knowledge_base(query: str) -> str:
    """Search the Alumnx AI Labs document. Use for any question about Alumnx: programs, fees,
    dates, schedule, curriculum, founder, contact, success stories, the FDE Talent Hunt, and its
    AI career advice. Write a complete query that makes sense without the chat, for example
    'AI FDE Accelerator start date' and not 'when does it start'. The document
    never says 'cohort', 'batch', 'course' or 'bootcamp' for a schedule: search 'AI FDE Accelerator'
    instead. To check if a program teaches
    some skills, search 'Accelerator curriculum week by week' plus those skills."""
    return query


@tool
def search_jobs(keyword: str) -> str:
    """Find job openings by a role or skill the user names, for example 'React' or 'Data
    Scientist'. Keep the keyword to one to three words, without a location."""
    return keyword


@tool
def match_resume(extra_skills: list[str]) -> str:
    """Find jobs that fit the user's saved resume. Pass skills the user says they have that are
    not in their resume in extra_skills; otherwise pass an empty list."""
    return ""


TOOLS = [search_knowledge_base, search_jobs, match_resume]


async def run(name: str, arguments: dict, turn: Turn) -> str:
    if name == "search_knowledge_base":
        return await _search_kb(str(arguments.get("query", "")), turn)
    if name == "search_jobs":
        return await _search_jobs(str(arguments.get("keyword", "")), turn)
    if name == "match_resume":
        return await _match_resume(arguments.get("extra_skills") or [], turn)
    return f"There is no tool called {name}."


async def _search_kb(query: str, turn: Turn) -> str:
    passages = await search(query)
    turn.searched_kb = True
    turn.passages.update({p.section_id: p for p in passages})
    found = "\n\n".join(f"[S{p.section_id}] {p.title} ({p.kind})\n{p.content}" for p in passages)
    # Repeated here because models follow an instruction next to the data more reliably.
    return f"{found}\n\nAfter every fact you use from above, write its section mark, like [S12]."


async def _search_jobs(keyword: str, turn: Turn) -> str:
    try:
        jobs = await listing.with_details(await listing.by_keyword(keyword))
    except PortalError:
        return PORTAL_DOWN
    if not jobs:
        return f"No open jobs found for '{keyword}'."
    if turn.profile:
        cards = rank(jobs, turn.profile)
    else:
        cards = [
            RankedJob(job=j, score=0, stretch=False, matched_skills=[], missing_skills=[], notes=[])
            for j in jobs[:5]
        ]
    if not cards:
        return f"There are jobs for '{keyword}', but none in the user's country."
    _show(cards, turn, remember=bool(turn.profile))
    return "These job cards are now shown to the user:\n" + describe(cards)


async def _match_resume(extra_skills: list[str], turn: Turn) -> str:
    if turn.profile is None:
        return "There is no resume yet. Ask the user to attach one as a PDF or Word file."
    if extra_skills:
        merged = dict.fromkeys([*turn.profile.skills, *(str(s) for s in extra_skills[:10])])
        turn.profile = turn.profile.model_copy(update={"skills": list(merged)})
        turn.profile_changed = True
    try:
        cards = await find_matches(turn.profile)
    except PortalError:
        return PORTAL_DOWN
    if not cards:
        return "No open jobs fit this resume right now."
    _show(cards, turn, remember=True)
    return "These job cards are now shown to the user:\n" + describe(cards)


def _show(cards: list[RankedJob], turn: Turn, remember: bool) -> None:
    turn.cards = cards
    if remember:
        turn.recommended = cards
        turn.recommended_changed = True


def portal_text(profile: Profile) -> str:
    """What the portal receives: skills and experience, never the resume itself."""
    return (
        f"Roles: {', '.join(profile.target_roles)}. "
        f"Experience: {profile.years_experience or 0:g} years. "
        f"Skills: {', '.join(profile.skills)}. "
        f"Location: {profile.city}, {profile.country}."
    )


async def find_matches(profile: Profile) -> list[RankedJob]:
    keywords = profile.target_roles[:2] + profile.skills[:1]
    results = await asyncio.gather(
        listing.by_resume(portal_text(profile)),
        *(listing.by_keyword(k) for k in keywords),
        return_exceptions=True,
    )
    found = [jobs for jobs in results if isinstance(jobs, list)]
    if not found:
        raise PortalError("Every job search failed")
    unique = {job.link: job for jobs in found for job in jobs}
    cards = rank(await listing.with_details(list(unique.values())), profile)
    return await _add_reasons(cards, profile)


class Reasons(BaseModel):
    reasons: list[str] = Field(description="One sentence per job, in the same order as the jobs")


async def _add_reasons(cards: list[RankedJob], profile: Profile) -> list[RankedJob]:
    """Adds an AI-written reason to each card. Cards still work without it."""
    if not cards:
        return cards
    prompt = f"Profile: {profile.model_dump_json()}\n\nJobs:\n{describe(cards)}"
    try:
        found = await llm.extract(
            "job explanation", Reasons, [SystemMessage(EXPLAIN), HumanMessage(prompt)]
        )
    except llm.ModelUnavailableError:
        return cards
    if len(found.reasons) != len(cards):
        return cards
    return [
        card.model_copy(update={"reason": reason})
        for card, reason in zip(cards, found.reasons, strict=True)
    ]


def describe(cards: list[RankedJob]) -> str:
    lines = []
    for number, card in enumerate(cards, start=1):
        job = card.job
        line = (
            f"{number}. {job.title} at {job.company or 'unnamed company'}; "
            f"{', '.join(job.locations)}; {job.experience}; needs {', '.join(job.skills)}"
        )
        if card.score:
            line += f"; match {card.score}/100; has {', '.join(card.matched_skills) or 'none'}"
            line += f"; not found in resume: {', '.join(card.missing_skills) or 'nothing'}"
            line += "; stretch option" if card.stretch else ""
        lines.append(line)
    return "\n".join(lines)


def describe_context(turn: Turn) -> str:
    """The user's resume and recommended jobs, for follow-up questions."""
    if turn.profile is None:
        return "\nThe user has not shared a resume."
    text = f"\nUser's resume profile: {turn.profile.model_dump_json()}"
    if turn.recommended:
        gaps = ", ".join(f"{s} ({n})" for s, n in skill_gaps(turn.recommended)[:10])
        text += f"\n\nJobs recommended to the user:\n{describe(turn.recommended)}"
        text += f"\nMissing skills and how many of these jobs ask for each: {gaps or 'none'}"
    return text
