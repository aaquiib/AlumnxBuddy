"""Scores jobs against a resume profile. Plain code, so the same input gives the same score."""

import re
from collections import Counter

from pydantic import BaseModel

from app.jobs.listing import Job

WEIGHTS = {"skills": 50, "experience": 20, "role": 15, "location": 15}
MIN_SKILLS = 4  # a job listing one skill cannot get full marks for that one match
MAX_YEARS_SHORT = 2  # asking for more extra years than this is a stretch
MAX_YEARS_OVER = 3
GOOD_SCORE = 45  # below this a job is only a stretch
MIN_SCORE = 35  # below this a job is not worth showing
TOP_JOBS = 5
ENOUGH_GOOD_JOBS = 3

ALIASES = {
    "reactjs": "react",
    "nodejs": "node",
    "js": "javascript",
    "ts": "typescript",
    "postgres": "postgresql",
    "k8s": "kubernetes",
    "ml": "machine learning",
    "gen ai": "generative ai",
    "genai": "generative ai",
    "large language models": "llm",
    "retrieval augmented generation": "rag",
    "restful api": "rest api",
    "restful apis": "rest api",
    "golang": "go",
    "bangalore": "bengaluru",
    "gurgaon": "gurugram",
}

# Knowing the first skill clearly shows the second, so it is not reported as missing.
IMPLIES = {
    "postgresql": {"sql"},
    "mysql": {"sql"},
    "sql server": {"sql"},
    "typescript": {"javascript"},
    "react": {"javascript"},
    "nextjs": {"react", "javascript"},
    "fastapi": {"python", "rest api"},
    "django": {"python"},
    "langgraph": {"langchain"},
}


class Profile(BaseModel):
    """What we keep from a resume. It has no name or contact details."""

    skills: list[str] = []
    skills_from_projects: list[str] = []  # also in skills; described in the resume, not listed
    years_experience: float | None = None
    target_roles: list[str] = []
    qualifications: list[str] = []
    city: str = ""
    country: str = ""
    summary: str = ""


class RankedJob(BaseModel):
    job: Job
    score: int
    stretch: bool
    matched_skills: list[str]
    missing_skills: list[str]
    notes: list[str]
    reason: str = ""


def normal(text: str) -> str:
    """'React.js' and 'React' become the same word, as do 'LLMs' and 'LLM'."""
    text = re.sub(r"[-/_]", " ", text.lower())
    text = re.sub(r"[^a-z0-9+# ]", "", text)
    text = " ".join(text.split())
    text = ALIASES.get(text, text)
    return text[:-1] if len(text) > 3 and text.endswith("s") else text


def known_skills(profile: Profile) -> set[str]:
    listed = {normal(s) for s in profile.skills}
    implied = {normal(i) for s in listed for i in IMPLIES.get(s, ())}
    return listed | implied


def experience_range(text: str) -> tuple[float, float] | None:
    if "fresher" in text.lower():
        return 0, 1
    if found := re.search(r"(\d+)\s*-\s*(\d+)", text):
        return float(found[1]), float(found[2])
    if found := re.search(r"(\d+)\s*\+", text):
        return float(found[1]), float("inf")
    return None


def _role_score(job: Job, profile: Profile) -> float:
    title = {normal(w) for w in re.split(r"[^A-Za-z0-9+#.]+", job.title) if w}
    best = 0.0
    for role in profile.target_roles:
        words = {normal(w) for w in role.split()}
        if words:
            best = max(best, len(words & title) / len(words))
    return best


def _location(job: Job, profile: Profile) -> tuple[float, bool]:
    """Returns (score, whether the job is possible from the user's country)."""
    places = [normal(p) for loc in job.locations for p in loc.split(",")]
    if job.mode == "remote" or "remote" in places:
        return 1.0, True
    if not places or not (profile.city or profile.country):
        return 0.5, True
    if profile.city and normal(profile.city) in places:
        return 1.0, True
    if not profile.country:
        return 0.3, True
    same_country = normal(profile.country) in places
    return (0.6, True) if same_country else (0.0, False)


def score(job: Job, profile: Profile) -> RankedJob | None:
    """Returns None when the job is in a country the user is not in."""
    location, possible = _location(job, profile)
    if not possible:
        return None

    known = known_skills(profile)
    matched = [s for s in job.skills if normal(s) in known]
    missing = [s for s in job.skills if normal(s) not in known]
    skills = len(matched) / max(len(job.skills), MIN_SKILLS)

    notes: list[str] = []
    stretch = False
    experience = 0.5
    wanted = experience_range(job.experience)
    if wanted and profile.years_experience is not None:
        low, high = wanted
        years = profile.years_experience
        short, over = max(low - years, 0), max(years - high, 0)
        experience = max(0.0, 1 - short / 3 - over / 5)
        if short:
            notes.append(f"Asks for {job.experience}; your resume shows {years:g}")
        if over:
            notes.append(f"May be junior for you ({job.experience})")
        stretch = short > MAX_YEARS_SHORT or over > MAX_YEARS_OVER
    if job.skills and not matched:
        stretch = True

    total = (
        WEIGHTS["skills"] * skills
        + WEIGHTS["experience"] * experience
        + WEIGHTS["role"] * _role_score(job, profile)
        + WEIGHTS["location"] * location
    )
    return RankedJob(
        job=job,
        score=round(total),
        stretch=stretch or total < GOOD_SCORE,
        matched_skills=matched,
        missing_skills=missing,
        notes=notes,
    )


def rank(jobs: list[Job], profile: Profile) -> list[RankedJob]:
    unique = {job.link: job for job in jobs}.values()
    ranked = [r for job in unique if (r := score(job, profile)) and r.score >= MIN_SCORE]
    ranked.sort(key=lambda r: -r.score)
    good = [r for r in ranked if not r.stretch][:TOP_JOBS]
    if len(good) < ENOUGH_GOOD_JOBS:
        good += [r for r in ranked if r.stretch][: ENOUGH_GOOD_JOBS - len(good)]
    return good


def skill_gaps(jobs: list[RankedJob]) -> list[tuple[str, int]]:
    """Missing skills with how many recommended jobs ask for each, most common first."""
    counts: Counter[str] = Counter()
    names: dict[str, str] = {}
    for ranked in jobs:
        for key, name in {normal(s): s for s in ranked.missing_skills}.items():
            counts[key] += 1
            names.setdefault(key, name)
    return [(names[key], count) for key, count in counts.most_common()]
