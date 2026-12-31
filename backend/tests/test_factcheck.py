import pytest

from app.agent.factcheck import find_problem, take_citations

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
    assert find_problem(reply, EVIDENCE, searched=True) is None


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
    assert problem in find_problem(reply, EVIDENCE, searched=True)


def test_alumnx_facts_need_a_search():
    assert find_problem("The Accelerator is 6 weeks.", "", searched=False)
    assert find_problem("Hi! How can I help you today?", "", searched=False) is None


def test_citations_are_removed_and_collected():
    text, ids = take_citations("It costs ₹20,060 [S15]. It is live [S16, S15].")
    assert text == "It costs ₹20,060. It is live."
    assert ids == [15, 16]
