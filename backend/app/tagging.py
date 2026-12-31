"""Runs after a reply is sent: question type, likely mood, and a short running summary."""

import logging
from typing import Literal
from uuid import UUID

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app import db, llm, usage
from app.agent.prompts import TAG

log = logging.getLogger(__name__)

QuestionType = Literal[
    "Programs & courses",
    "Fees & admissions",
    "Jobs & resume",
    "Career advice",
    "About Alumnx",
    "Talent hunt",
    "Other",
]


class Tags(BaseModel):
    question_type: QuestionType = Field(description="Topic of the user's latest message")
    sentiment: Literal["happy", "neutral", "not_happy"]
    summary: str = Field(
        description="What the user wants and has learned so far in this chat, under 60 words"
    )


async def tag(conversation_id: UUID, message_id: int) -> None:
    calls = usage.start()
    try:
        rows = await db.pool().fetch(
            "SELECT role, content FROM messages WHERE conversation_id = $1 ORDER BY id DESC LIMIT 6",
            conversation_id,
        )
        summary = await db.pool().fetchval(
            "SELECT summary FROM conversations WHERE id = $1", conversation_id
        )
        recent = "\n".join(f"{r['role']}: {r['content'][:500]}" for r in reversed(rows))
        tags = await llm.extract(
            "tagging",
            Tags,
            [
                SystemMessage(TAG),
                HumanMessage(f"Summary so far: {summary or 'none'}\n\nRecent messages:\n{recent}"),
            ],
        )
        await db.pool().execute(
            "UPDATE messages SET question_type = $2, ai_sentiment = $3 WHERE id = $1",
            message_id,
            tags.question_type,
            tags.sentiment,
        )
        await db.pool().execute(
            "UPDATE conversations SET summary = $2 WHERE id = $1", conversation_id, tags.summary
        )
    except llm.ModelUnavailableError:
        log.warning("Message %s was not tagged: no model available", message_id)
    finally:
        await usage.save(calls, conversation_id, message_id)
