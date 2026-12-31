import pytest

from app.agent.factcheck import find_problem, take_citations, tidy

EVIDENCE = "Fee ₹20,060 incl. GST. Contact support@alumnx.com, alumnx.com/jobs, +91 99490 14298"


@pytest.mark.parametrize(
    "reply",
    [
        "The fee is ₹20,060.",
        "The fee is Rs. 20060.",
        "Write to support@alumnx.com or call +91 9949014298.",
        "See https://alumnx.com/jobs.",
        "It runs from 18 Jan 2027 to 26 Feb 2027, 9 to 10 PM.",
    ],
)
def test_supported_replies_pass(reply):
    assert find_problem(f"{reply} [S1]", EVIDENCE, searched=True) is None


@pytest.mark.parametrize(
    ("reply", "problem"),
    [
        ("The fee is ₹15,000.", "₹15,000"),
        ("Apply at alumnx.com/apply-now", "alumnx.com/apply-now"),
        ("Mail admissions@alumnx.com", "admissions@alumnx.com"),
        ("Call +91 98765 43210", "98765 43210"),
    ],
)
def test_invented_details_are_caught(reply, problem):
    assert problem in find_problem(f"{reply} [S1]", EVIDENCE, searched=True)


def test_alumnx_facts_need_a_search():
    assert find_problem("The Accelerator is 6 weeks.", "", searched=False)
    assert find_problem("Hi! How can I help you today?", "", searched=False) is None


def test_alumnx_facts_need_a_citation_after_a_search():
    evidence = "Week 2: Agent Frameworks, LangGraph"
    assert "citing" in find_problem("The Accelerator covers LangGraph.", evidence, searched=True)
    assert find_problem("The Accelerator covers it in Week 2 [S18].", evidence, True) is None


def test_honest_no_answer_needs_no_citation():
    reply = "I don’t have the refund policy for the Accelerator. Write to support@alumnx.com."
    assert find_problem(reply, EVIDENCE, searched=True) is None
    assert find_problem("I don't have that, but the Accelerator costs ₹9,000.", EVIDENCE, True)


def test_invented_week_is_caught():
    reply = "The Accelerator covers LangGraph in Weeks 4-5 [S18]."
    assert "Week" in find_problem(reply, "Week 2: LangGraph", searched=True)


def test_invisible_characters_do_not_hide_a_citation():
    assert tidy("It starts in January [\u200bS11].") == "It starts in January [S11]."


def test_citations_are_removed_and_collected():
    text, ids = take_citations("It costs ₹20,060 [S15]. It is live [S16, S15].")
    assert text == "It costs ₹20,060. It is live."
    assert ids == [15, 16]
