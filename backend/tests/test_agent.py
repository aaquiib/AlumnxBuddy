"""Runs the real graph with a scripted model, so no API calls are made."""

from datetime import date

import pytest
from langchain_core.messages import AIMessage

from app import llm
from app.agent import graph, tools
from app.kb.search import Passage

FEES = Passage(14, "3. Our programs and curriculum", "fact", "Accelerator Standard: ₹20,060")


def call(name: str, **args) -> AIMessage:
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": "1"}])


@pytest.fixture
def script(monkeypatch):
    """Sets the model's replies in order and returns what each call received."""
    seen = []

    def use(*replies):
        queue = list(replies)

        async def chat(messages, tools=None):
            seen.append((messages, tools))
            return queue.pop(0) if len(queue) > 1 else queue[0]

        monkeypatch.setattr(llm, "chat", chat)
        return seen

    async def search(query):
        return [FEES]

    monkeypatch.setattr(tools, "search", search)
    return use


async def ask(text="How much is it?", turn=None):
    return await graph.answer(text, [], "", turn or tools.Turn(), date(2026, 12, 31))


async def test_answer_uses_the_knowledge_base_and_names_its_source(script):
    script(call("search_knowledge_base", query="fee"), AIMessage("It costs ₹20,060 [S14]."))
    reply = await ask()
    assert reply.text == "It costs ₹20,060."
    assert reply.sources == ["3. Our programs and curriculum"]


async def test_wrong_fee_is_corrected_on_retry(script):
    seen = script(
        call("search_knowledge_base", query="fee"),
        AIMessage("It costs ₹15,000 [S14]."),
        AIMessage("It costs ₹20,060 [S14]."),
    )
    assert (await ask()).text == "It costs ₹20,060."
    assert "₹15,000 is not in the sources" in seen[-1][0][-1].content


async def test_wrong_fee_twice_is_never_sent(script):
    script(call("search_knowledge_base", query="fee"), AIMessage("It costs ₹15,000."))
    reply = await ask()
    assert reply.text == graph.FALLBACK


async def test_fact_without_a_search_is_sent_back(script):
    seen = script(
        AIMessage("The Accelerator is 6 weeks."),
        call("search_knowledge_base", query="Accelerator length"),
        AIMessage("The Accelerator is 6 weeks [S14]."),
    )
    assert (await ask()).sources == ["3. Our programs and curriculum"]
    assert len(seen) == 3


async def test_tool_calls_are_limited(script):
    seen = script(*[call("search_knowledge_base", query="x")] * 4, AIMessage("Hello there!"))
    assert (await ask()).text == "Hello there!"
    assert seen[3][1] is not None
    assert seen[4][1] is None


async def test_matching_without_a_resume_asks_for_one(script):
    seen = script(call("match_resume", extra_skills=[]), AIMessage("Please attach your resume."))
    await ask("Which jobs suit me?")
    assert "no resume yet" in seen[-1][0][-1].content
