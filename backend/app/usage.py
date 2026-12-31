"""Token and cost tracking. Every model call is recorded with the stage that made it."""

from contextvars import ContextVar
from dataclasses import dataclass
from uuid import UUID

from app import db

# USD per 1M tokens (input, output), from the Groq and Gemini paid price lists.
# Output includes thinking tokens. gemini-3.8-flash uses its 1 January 2027 price.
PRICES = {
    "openai/gpt-oss-120b": (0.33, 0.71),
    "openai/gpt-oss-20b": (0.17, 0.36),
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-3.1-flash-lite": (0.25, 1.50),
    "gemini-3.8-flash": (1.50, 7.50),
    "gemini-embedding-2": (0.20, 0.0),
}


@dataclass
class Call:
    stage: str
    model: str
    input_tokens: int
    output_tokens: int
    duration_ms: int

    @property
    def cost_usd(self) -> float:
        price_in, price_out = PRICES[self.model]
        return (self.input_tokens * price_in + self.output_tokens * price_out) / 1_000_000


_calls: ContextVar[list[Call] | None] = ContextVar("model_calls", default=None)


def start() -> list[Call]:
    """Begins collecting calls for the current request."""
    calls: list[Call] = []
    _calls.set(calls)
    return calls


def record(call: Call) -> None:
    calls = _calls.get()
    if calls is not None:
        calls.append(call)


async def save(calls: list[Call], conversation_id: UUID, message_id: int) -> None:
    await db.pool().executemany(
        """INSERT INTO llm_calls (conversation_id, message_id, stage, model,
                                  input_tokens, output_tokens, cost_usd, duration_ms)
           VALUES ($1, $2, $3, $4, $5, $6, round($7::float8::numeric, 8), $8)""",
        [
            (
                conversation_id,
                message_id,
                c.stage,
                c.model,
                c.input_tokens,
                c.output_tokens,
                c.cost_usd,
                c.duration_ms,
            )
            for c in calls
        ],
    )


async def spent_today_usd() -> float:
    return float(
        await db.pool().fetchval(
            "SELECT coalesce(sum(cost_usd), 0) FROM llm_calls "
            "WHERE created_at > now() - interval '24 hours'"
        )
    )
