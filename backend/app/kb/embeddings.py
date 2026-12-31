"""Text embeddings from a small Sentence Transformers model that runs on our own server.

It runs through fastembed (ONNX), which needs far less memory than PyTorch. There is no API cost.
"""

import asyncio
from functools import lru_cache

from fastembed import TextEmbedding

from app.config import ROOT, get_settings


@lru_cache
def _model() -> TextEmbedding:
    return TextEmbedding(get_settings().embedding_model, cache_dir=str(ROOT / ".models"))


def _embed(texts: list[str]) -> list[list[float]]:
    return [vector.tolist() for vector in _model().embed(texts, batch_size=16)]


async def embed(texts: list[str]) -> list[list[float]]:
    # The model is CPU work, so it runs in a thread and does not block other users.
    return await asyncio.to_thread(_embed, texts)


async def embed_query(query: str) -> list[float]:
    return (await embed([query]))[0]


async def embed_chunk_texts(items: list[tuple[str, str]]) -> list[list[float]]:
    """Embeds (section title, chunk) pairs."""
    return await embed([f"{title}\n{text}" for title, text in items])
