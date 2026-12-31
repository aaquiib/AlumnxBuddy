"""Analytics for the Alumnx team. Every endpoint except login needs the dashboard password."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel

from app import db
from app.api import session
from app.api.chat import load_messages

router = APIRouter(prefix="/api/dashboard")
protected = APIRouter(dependencies=[Depends(session.admin)])
Days = Annotated[int, Query(ge=1, le=365)]

# One row per user question with its mood. The human rating wins; otherwise the AI's estimate.
MOODS = """
WITH questions AS (
    SELECT m.id, m.conversation_id, m.created_at, m.question_type, m.ai_sentiment,
           (SELECT a.id FROM messages a WHERE a.conversation_id = m.conversation_id
            AND a.role = 'assistant' AND a.id > m.id ORDER BY a.id LIMIT 1) AS reply_id
    FROM messages m WHERE m.role = 'user'
), moods AS (
    SELECT q.id, q.conversation_id, q.created_at, q.question_type, q.ai_sentiment,
           f.rating AS human_rating, coalesce(f.rating, q.ai_sentiment) AS mood,
           CASE WHEN f.rating IS NOT NULL THEN 'human'
                WHEN q.ai_sentiment IS NOT NULL THEN 'ai' END AS source
    FROM questions q LEFT JOIN feedback f ON f.message_id = q.reply_id
)
"""


class Login(BaseModel):
    password: str


@router.post("/login", status_code=204)
async def login(body: Login, request: Request, response: Response) -> None:
    session.log_in(request, response, body.password)


@protected.get("/stats")
async def stats(days: Days = 30) -> dict:
    pool = db.pool()
    since = "created_at > now() - make_interval(days => $1)"
    totals = await pool.fetchrow(
        f"""SELECT (SELECT count(DISTINCT conversation_id) FROM messages WHERE {since})
                       AS conversations,
                   (SELECT count(*) FROM messages WHERE role = 'user' AND {since}) AS queries,
                   coalesce(sum(input_tokens), 0)::int AS input_tokens,
                   coalesce(sum(output_tokens), 0)::int AS output_tokens,
                   coalesce(sum(cost_usd), 0)::float AS cost_usd
            FROM llm_calls WHERE {since}""",
        days,
    )
    question_types = await pool.fetch(
        f"""SELECT question_type AS name, count(*) FROM messages
            WHERE question_type IS NOT NULL AND {since} GROUP BY 1 ORDER BY 2 DESC""",
        days,
    )
    moods = await pool.fetch(
        f"""{MOODS} SELECT source, mood, count(*) FROM moods
            WHERE source IS NOT NULL AND {since} GROUP BY 1, 2""",
        days,
    )
    stages = await pool.fetch(
        f"""SELECT stage, count(*) AS calls, sum(input_tokens)::int AS input_tokens,
                   sum(output_tokens)::int AS output_tokens, sum(cost_usd)::float AS cost_usd
            FROM llm_calls WHERE {since} GROUP BY 1 ORDER BY cost_usd DESC""",
        days,
    )
    daily = await pool.fetch(
        f"""SELECT to_char(created_at AT TIME ZONE 'Asia/Kolkata', 'YYYY-MM-DD') AS day,
                   sum(input_tokens + output_tokens)::int AS tokens, sum(cost_usd)::float AS cost_usd
            FROM llm_calls WHERE {since} GROUP BY 1 ORDER BY 1""",
        days,
    )
    return {
        "totals": dict(totals),
        "question_types": [dict(r) for r in question_types],
        "moods": [dict(r) for r in moods],
        "stages": [dict(r) for r in stages],
        "daily": [dict(r) for r in daily],
    }


@protected.get("/conversations")
async def conversations(days: Days = 30) -> list[dict]:
    rows = await db.pool().fetch(
        f"""{MOODS}
        SELECT c.id, c.title, c.updated_at,
               (SELECT count(*) FROM moods WHERE conversation_id = c.id) AS queries,
               latest.mood, latest.source,
               coalesce(cost.input_tokens, 0)::int AS input_tokens,
               coalesce(cost.output_tokens, 0)::int AS output_tokens,
               coalesce(cost.cost_usd, 0)::float AS cost_usd
        FROM conversations c
        LEFT JOIN LATERAL (
            -- A human rating anywhere in the chat outranks any AI estimate.
            SELECT mood, source FROM moods
            WHERE conversation_id = c.id AND source IS NOT NULL
            ORDER BY (source = 'human') DESC, id DESC LIMIT 1
        ) latest ON true
        LEFT JOIN LATERAL (
            SELECT sum(input_tokens) AS input_tokens, sum(output_tokens) AS output_tokens,
                   sum(cost_usd) AS cost_usd
            FROM llm_calls WHERE conversation_id = c.id
        ) cost ON true
        WHERE c.updated_at > now() - make_interval(days => $1)
          AND EXISTS (SELECT 1 FROM messages WHERE conversation_id = c.id)
        ORDER BY c.updated_at DESC LIMIT 100""",
        days,
    )
    return [dict(r) for r in rows]


@protected.get("/conversations/{conversation_id}")
async def conversation(conversation_id: UUID) -> dict:
    title = await db.pool().fetchval(
        "SELECT title FROM conversations WHERE id = $1", conversation_id
    )
    if title is None:
        raise HTTPException(404, "Conversation not found")
    return {"title": title, "messages": await load_messages(conversation_id)}


router.include_router(protected)
