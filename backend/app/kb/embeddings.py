"""Gemini embeddings. This model takes the task as a text prefix, not as a setting."""

import time
from functools import lru_cache

from google import genai
from google.genai import types

from app import usage
from app.config import get_settings


@lru_cache
def _client() -> genai.Client:
    return genai.Client(api_key=get_settings().gemini_api_key.get_secret_value())


async def embed(texts: list[str]) -> list[list[float]]:
    settings = get_settings()
    started = time.perf_counter()
    result = await _client().aio.models.embed_content(
        model=settings.embedding_model,
        # One Content per text, so each text gets its own vector.
        contents=[types.Content(parts=[types.Part(text=t)]) for t in texts],
        config=types.EmbedContentConfig(output_dimensionality=settings.embedding_dim),
    )
    vectors = [e.values for e in result.embeddings or []]
    if len(vectors) != len(texts):
        raise RuntimeError(f"Expected {len(texts)} embeddings, got {len(vectors)}")

    reported = result.usage_metadata.prompt_token_count if result.usage_metadata else None
    usage.record(
        usage.Call(
            stage="embeddings",
            model=settings.embedding_model,
            input_tokens=reported or sum(len(t) for t in texts) // 4,  # estimate if not reported
            output_tokens=0,
            duration_ms=round((time.perf_counter() - started) * 1000),
        )
    )
    return vectors


async def embed_query(query: str) -> list[float]:
    return (await embed([f"task: search result | query: {query}"]))[0]


async def embed_chunk_texts(items: list[tuple[str, str]]) -> list[list[float]]:
    """Embeds (section title, chunk) pairs."""
    return await embed([f"title: {title} | text: {text}" for title, text in items])
