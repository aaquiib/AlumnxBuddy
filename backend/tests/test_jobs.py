import pytest

from app.jobs.listing import Job, add_page_details, parse_results
from app.jobs.portal import PortalError
from app.jobs.ranking import Profile, experience_range, normal, rank, score, skill_gaps

KEYWORD_RESULT = """Here are jobs matching "AI Engineer":

1. **AI Architect / AI Lead (Agentic AI & GenAI)**
   Mode: hybrid | Location: Bengaluru, India | Chennai, India | Experience: 12+ yrs
   Apply: https://alumnx.com/jobs/19156a00

2. **AI Engineer Co-op (Spring 2027)**
   Mode: office | Location: San Francisco, United States | Experience: Fresher
   Apply: https://alumnx.com/jobs/cb42a442"""

RESUME_RESULT = """Here are jobs matching your resume's skills and experience:

1. **AI Automation Engineer** at DataBeat
   Experience: 0-3 yrs | Location: Hyderabad, India | India | Skills: Python, SQL, LangChain
   Apply: https://alumnx.com/jobs/7896e8d9"""

PAGE = """<script type="application/ld+json">{"@type":"JobPosting",
"hiringOrganization":{"name":"Acme"}}</script><p>Required skills: Voice AI, Agentic AI.</p>"""

PROFILE = Profile(
    skills=["Python", "React.js", "LLMs", "SQL"],
    years_experience=3,
    target_roles=["AI Engineer"],
    city="Bangalore",
    country="India",
)


def job(**fields) -> Job:
    base = {
        "link": "https://alumnx.com/jobs/1",
        "title": "AI Engineer",
        "locations": ["Bengaluru, India"],
        "experience": "2-5 yrs",
        "skills": ["Python", "React", "LLM", "SQL"],
    }
    return Job(**{**base, **fields})


def test_keyword_results_with_several_locations():
    first, second = parse_results(KEYWORD_RESULT)
    assert first.locations == ["Bengaluru, India", "Chennai, India"]
    assert (first.mode, first.experience, first.company) == ("hybrid", "12+ yrs", "")
    assert second.link == "https://alumnx.com/jobs/cb42a442"


def test_resume_results_include_company_and_skills():
    (result,) = parse_results(RESUME_RESULT)
    assert result.company == "DataBeat"
    assert result.skills == ["Python", "SQL", "LangChain"]


def test_no_jobs_and_unknown_format_are_different():
    assert parse_results('No active jobs found matching "x".') == []
    with pytest.raises(PortalError):
        parse_results("Something new")


def test_page_details_fill_the_gaps():
    detailed = add_page_details(job(skills=[]), PAGE)
    assert (detailed.company, detailed.skills) == ("Acme", ["Voice AI", "Agentic AI"])


def test_skill_names_are_matched_loosely():
    assert normal("React.js") == normal("React")
    assert normal("LLMs") == normal("LLMS") == normal("Large Language Models")
    assert normal("C++") != normal("C") != normal("C#")


@pytest.mark.parametrize(
    ("text", "expected"),
    [("Fresher", (0, 1)), ("3-7 yrs", (3, 7)), ("12+ yrs", (12, float("inf"))), ("", None)],
)
def test_experience_range(text, expected):
    assert experience_range(text) == expected


def test_perfect_job_scores_100_and_one_skill_job_does_not():
    assert score(job(), PROFILE).score == 100
    assert score(job(skills=["Python"]), PROFILE).score < 70


def test_jobs_in_another_country_are_dropped_unless_remote():
    assert score(job(locations=["San Francisco, United States"]), PROFILE) is None
    assert score(job(locations=["United States"], mode="remote"), PROFILE) is not None


def test_senior_job_is_a_stretch_with_a_note():
    result = score(job(experience="12+ yrs"), PROFILE)
    assert result.stretch and "12+ yrs" in result.notes[0]


def test_stretch_jobs_only_appear_when_few_jobs_fit():
    senior = job(link="https://alumnx.com/jobs/99", experience="12+ yrs")
    good = [job(link=f"https://alumnx.com/jobs/{i}") for i in range(3)]
    assert not any(r.stretch for r in rank([senior, *good], PROFILE))
    assert [r.stretch for r in rank([senior, good[0], good[0]], PROFILE)] == [False, True]


def test_skill_gaps_are_ordered_by_how_many_jobs_ask():
    ranked = rank(
        [
            job(link="https://alumnx.com/jobs/1", skills=["Python", "RAG", "Docker"]),
            job(link="https://alumnx.com/jobs/2", skills=["Python", "Rag"]),
        ],
        PROFILE,
    )
    assert skill_gaps(ranked)[0][1] == 2
    assert normal(skill_gaps(ranked)[0][0]) == "rag"


def test_related_skills_are_not_reported_missing():
    result = score(job(skills=["SQL", "JavaScript", "Go"]), Profile(skills=["Postgres", "React"]))
    assert result.missing_skills == ["Go"]


def test_weak_matches_are_hidden_or_marked_as_a_stretch():
    accountant = Profile(
        skills=["Tally"], years_experience=4, target_roles=["Accountant"], country="India"
    )
    assert rank([job(experience="", skills=[])], accountant) == []
    (closest,) = rank([job(skills=["Tally", "Excel", "SAP", "Audit"])], accountant)
    assert closest.stretch
