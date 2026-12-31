"""The LangGraph agent: think -> use tools -> check the reply -> send it or retry once."""

import logging
import operator
from dataclasses import dataclass
from datetime import date
from typing import Annotated, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, StateGraph

from app import llm
from app.agent import tools
from app.agent.factcheck import find_problem, take_citations, tidy
from app.agent.prompts import RETRY, SUPPORT, SYSTEM
from app.agent.tools import Turn
from app.config import get_settings

log = logging.getLogger(__name__)

FALLBACK = (
    "I couldn't confirm that from the Alumnx information I have, so I'd rather not guess. "
    f"Please contact {SUPPORT}."
)


class State(TypedDict):
    messages: Annotated[list[BaseMessage], operator.add]
    turn: Turn
    tool_calls: int
    retried: bool
    problem: str | None


@dataclass
class Reply:
    text: str
    sources: list[str]


async def think(state: State) -> dict:
    # Once the limit is reached the model gets no tools, so it has to answer.
    allowed = state["tool_calls"] < get_settings().max_tool_calls
    return {"messages": [await llm.chat(state["messages"], tools.TOOLS if allowed else None)]}


async def use_tools(state: State) -> dict:
    calls = state["messages"][-1].tool_calls
    results = [
        ToolMessage(await tools.run(c["name"], c["args"], state["turn"]), tool_call_id=c["id"])
        for c in calls
    ]
    return {"messages": results, "tool_calls": state["tool_calls"] + len(calls)}


def _evidence(state: State) -> str:
    """Everything the reply may take facts from.

    The model's own drafts do not count, and neither does our retry note, which quotes the mistake.
    """
    trusted = [
        m
        for m in state["messages"]
        if not isinstance(m, AIMessage) and not m.additional_kwargs.get("retry_note")
    ]
    return "\n".join(str(m.content) for m in trusted)


async def check(state: State) -> dict:
    reply = tidy(state["messages"][-1].text)
    problem = find_problem(reply, _evidence(state), state["turn"].searched_kb)
    if not reply:
        problem = "it was empty"
    if problem:
        log.warning("Reply rejected: %s", problem)
    if problem and not state["retried"]:
        note = HumanMessage(RETRY.format(problem=problem), additional_kwargs={"retry_note": True})
        return {"messages": [note], "retried": True, "problem": problem}
    return {"problem": problem}


def after_thinking(state: State) -> str:
    return "use_tools" if state["messages"][-1].tool_calls else "check"


def after_check(state: State) -> str:
    # A retry adds a note as the last message; a finished reply leaves the model's message last.
    return "think" if isinstance(state["messages"][-1], HumanMessage) else END


def build() -> StateGraph:
    graph = StateGraph(State)
    graph.add_node("think", think)
    graph.add_node("use_tools", use_tools)
    graph.add_node("check", check)
    graph.add_edge(START, "think")
    graph.add_conditional_edges("think", after_thinking, ["use_tools", "check"])
    graph.add_edge("use_tools", "think")
    graph.add_conditional_edges("check", after_check, ["think", END])
    return graph


AGENT = build().compile()


async def answer(
    text: str, history: list[BaseMessage], summary: str, turn: Turn, today: date
) -> Reply:
    context = tools.describe_context(turn)
    if summary:
        context += f"\n\nEarlier in this chat: {summary}"
    system = SYSTEM.format(today=today.strftime("%d %B %Y"), support=SUPPORT, context=context)
    state = await AGENT.ainvoke(
        {
            "messages": [SystemMessage(system), *history, HumanMessage(text)],
            "turn": turn,
            "tool_calls": 0,
            "retried": False,
            "problem": None,
        }
    )
    if state["problem"]:
        turn.cards = []
        return Reply(FALLBACK, [])
    reply, cited = take_citations(tidy(state["messages"][-1].text))
    sources = [turn.passages[i].title for i in cited if i in turn.passages]
    return Reply(reply, sources)
