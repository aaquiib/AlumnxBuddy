"""Chat endpoints. Every query checks that the conversation belongs to the guest."""

import logging
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import BaseModel

from app import db, llm, resume, tagging, usage
from app.agent import graph
from app.agent.tools import Turn, find_matches
from app.api.session import guest
from app.config import get_settings
from app.jobs.portal import PortalError
from app.jobs.ranking import Profile, RankedJob

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api")
Guest = Annotated[UUID, Depends(guest)]

INDIA = timezone(timedelta(hours=5, minutes=30))
HISTORY_MESSAGES = 10
MAX_TEXT = 2000
BUSY = "I'm getting a lot of messages right now. Please try again in a minute."
FAILED = "Sorry, something went wrong on my side. Please try again."


async def _own_conversation(conversation_id: UUID, guest_id: UUID) -> dict:
    row = await db.pool().fetchrow(
        "SELECT id, title, summary FROM conversations WHERE id = $1 AND guest_id = $2",
        conversation_id,
        guest_id,
    )
    if row is None:
        raise HTTPException(404, "Conversation not found")
    return dict(row)


@router.get("/conversations")
async def list_conversations(guest_id: Guest) -> list[dict]:
    rows = await db.pool().fetch(
        """SELECT c.id, c.title, c.updated_at,
                  (SELECT left(content, 80) FROM messages m
                   WHERE m.conversation_id = c.id ORDER BY m.id DESC LIMIT 1) AS preview
           FROM conversations c WHERE guest_id = $1 ORDER BY updated_at DESC LIMIT 100""",
        guest_id,
    )
    return [dict(r) for r in rows]


@router.post("/conversations", status_code=201)
async def create_conversation(guest_id: Guest) -> dict:
    row = await db.pool().fetchrow(
        "INSERT INTO conversations (guest_id) VALUES ($1) RETURNING id, title, updated_at", guest_id
    )
    return dict(row)


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(conversation_id: UUID, guest_id: Guest) -> None:
    await _own_conversation(conversation_id, guest_id)
    await db.pool().execute("DELETE FROM conversations WHERE id = $1", conversation_id)


async def load_messages(conversation_id: UUID) -> list[dict]:
    """Messages with the rating and the cost of each reply, by stage."""
    rows = await db.pool().fetch(
        """SELECT m.id, m.role, m.content, m.attachment, m.sources, m.jobs, m.created_at,
                  m.question_type, m.ai_sentiment, f.rating
           FROM messages m LEFT JOIN feedback f ON f.message_id = m.id
           WHERE m.conversation_id = $1 ORDER BY m.id""",
        conversation_id,
    )
    calls = await db.pool().fetch(
        """SELECT message_id, stage, model, sum(input_tokens)::int AS input_tokens,
                  sum(output_tokens)::int AS output_tokens, sum(cost_usd)::float AS cost_usd
           FROM llm_calls WHERE conversation_id = $1 GROUP BY message_id, stage, model
           ORDER BY min(id)""",
        conversation_id,
    )
    by_question: dict[int, list[dict]] = {}
    for call in calls:
        by_question.setdefault(call["message_id"], []).append(dict(call))
    messages, question = [], 0
    for row in rows:
        message = dict(row)
        if message["role"] == "user":
            question = message["id"]
        else:
            message["usage"] = by_question.get(question, [])
        messages.append(message)
    return messages


@router.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: UUID, guest_id: Guest) -> dict:
    conversation = await _own_conversation(conversation_id, guest_id)
    return {
        "id": conversation["id"],
        "title": conversation["title"],
        "messages": await load_messages(conversation_id),
    }


async def _check_limits(guest_id: UUID) -> None:
    settings = get_settings()
    recent = await db.pool().fetchval(
        """SELECT count(*) FROM messages m JOIN conversations c ON c.id = m.conversation_id
           WHERE c.guest_id = $1 AND m.role = 'user' AND m.created_at > now() - interval '1 hour'""",
        guest_id,
    )
    if recent >= settings.messages_per_hour:
        raise HTTPException(429, "You've reached the hourly message limit. Please try again later.")
    if await usage.spent_today_usd() >= settings.daily_cost_limit_usd:
        raise HTTPException(429, "The assistant has reached today's limit. Please come back later.")


async def _load_turn(guest_id: UUID) -> Turn:
    profile = await db.pool().fetchval(
        "SELECT profile FROM resume_profiles WHERE guest_id = $1", guest_id
    )
    jobs = await db.pool().fetch(
        "SELECT job FROM recommended_jobs WHERE guest_id = $1 ORDER BY position", guest_id
    )
    return Turn(
        profile=Profile(**profile) if profile else None,
        recommended=[RankedJob(**r["job"]) for r in jobs],
    )


async def _save_turn(guest_id: UUID, turn: Turn) -> None:
    async with db.pool().acquire() as conn, conn.transaction():
        if turn.profile_changed:
            await conn.execute(
                """INSERT INTO resume_profiles (guest_id, profile) VALUES ($1, $2)
                   ON CONFLICT (guest_id) DO UPDATE SET profile = $2, updated_at = now()""",
                guest_id,
                turn.profile.model_dump(),
            )
        if turn.recommended_changed:
            await conn.execute("DELETE FROM recommended_jobs WHERE guest_id = $1", guest_id)
            await conn.executemany(
                "INSERT INTO recommended_jobs (guest_id, position, job) VALUES ($1, $2, $3)",
                [(guest_id, i, card.model_dump()) for i, card in enumerate(turn.recommended, 1)],
            )


async def _reply_to_resume(data: bytes, turn: Turn) -> graph.Reply:
    """An uploaded resume always goes to matching; the agent does not decide this."""
    turn.profile = await resume.build_profile(resume.read_text(data))
    turn.profile_changed = True
    turn.recommended, turn.recommended_changed = [], True
    years = turn.profile.years_experience or 0
    experience = f"about {years:g} years of experience" if years else "an early-career profile"
    intro = (
        f"Thanks for sharing your resume! I see {experience}, "
        f"with skills like *{', '.join(turn.profile.skills[:4])}*."
    )
    if shown := turn.profile.skills_from_projects:
        intro += f" Your projects also show *{', '.join(shown)}*, so I counted that too."
    try:
        cards = await find_matches(turn.profile)
    except PortalError:
        return graph.Reply(
            f"{intro}\n\nThe jobs portal isn't responding right now. "
            "Ask me to find matching jobs again in a few minutes.",
            [],
        )
    if not cards:
        return graph.Reply(f"{intro}\n\nI couldn't find an open job that fits right now.", [])
    turn.cards = turn.recommended = cards
    if all(card.stretch for card in cards):
        return graph.Reply(
            f"{intro}\n\nI didn't find a strong match on the portal, which mostly lists AI and "
            "software jobs. These are the closest options, and each would be a stretch.",
            [],
        )
    return graph.Reply(
        f"{intro}\n\nHere are {len(cards)} jobs worth a look. "
        "You can ask me which skills to focus on for them.",
        [],
    )


@router.post("/conversations/{conversation_id}/messages")
async def send_message(
    conversation_id: UUID,
    guest_id: Guest,
    background: BackgroundTasks,
    text: Annotated[str, Form(max_length=MAX_TEXT)] = "",
    file: Annotated[UploadFile | None, File()] = None,
) -> dict:
    conversation = await _own_conversation(conversation_id, guest_id)
    text = text.strip()
    if not text and file is None:
        raise HTTPException(422, "Please type a message or attach a resume")
    await _check_limits(guest_id)

    max_bytes = get_settings().max_resume_mb * 1024 * 1024
    data = await file.read(max_bytes + 1) if file else b""
    if len(data) > max_bytes:
        raise HTTPException(413, f"Please upload a file under {get_settings().max_resume_mb} MB")

    earlier = await db.pool().fetch(
        """SELECT role, content FROM messages WHERE conversation_id = $1
           ORDER BY id DESC LIMIT $2""",
        conversation_id,
        HISTORY_MESSAGES,
    )
    history = [
        (HumanMessage if r["role"] == "user" else AIMessage)(r["content"][:800])
        for r in reversed(earlier)
    ]
    attachment = (file.filename or "resume")[:120] if file else None
    question_id = await db.pool().fetchval(
        """INSERT INTO messages (conversation_id, role, content, attachment)
           VALUES ($1, 'user', $2, $3) RETURNING id""",
        conversation_id,
        text or "Here is my resume.",
        attachment,
    )

    calls = usage.start()
    turn = await _load_turn(guest_id)
    try:
        if file:
            reply = await _reply_to_resume(data, turn)
        else:
            today = datetime.now(INDIA).date()
            reply = await graph.answer(text, history, conversation["summary"], turn, today)
        await _save_turn(guest_id, turn)
    except resume.ResumeError as error:
        reply = graph.Reply(str(error), [])
    except llm.ModelUnavailableError:
        reply = graph.Reply(BUSY, [])
    except Exception:
        log.exception("Could not answer message %s", question_id)
        reply = graph.Reply(FAILED, [])
    finally:
        await usage.save(calls, conversation_id, question_id)

    await db.pool().execute(
        """INSERT INTO messages (conversation_id, role, content, sources, jobs)
           VALUES ($1, 'assistant', $2, $3, $4)""",
        conversation_id,
        reply.text,
        reply.sources,
        [card.model_dump() for card in turn.cards],
    )
    title = conversation["title"]
    if not earlier:
        title = (text or "Resume review")[:48]
    await db.pool().execute(
        "UPDATE conversations SET updated_at = now(), title = $2 WHERE id = $1",
        conversation_id,
        title,
    )
    background.add_task(tagging.tag, conversation_id, question_id)
    return {"title": title, "messages": (await load_messages(conversation_id))[-2:]}


class Feedback(BaseModel):
    rating: Literal["happy", "neutral", "not_happy"]


@router.put("/messages/{message_id}/feedback", status_code=204)
async def give_feedback(message_id: int, body: Feedback, guest_id: Guest) -> None:
    saved = await db.pool().fetchval(
        """INSERT INTO feedback (message_id, rating)
           SELECT m.id, $2 FROM messages m JOIN conversations c ON c.id = m.conversation_id
           WHERE m.id = $1 AND m.role = 'assistant' AND c.guest_id = $3
           ON CONFLICT (message_id) DO UPDATE SET rating = $2, created_at = now()
           RETURNING message_id""",
        message_id,
        body.rating,
        guest_id,
    )
    if saved is None:
        raise HTTPException(404, "Message not found")
