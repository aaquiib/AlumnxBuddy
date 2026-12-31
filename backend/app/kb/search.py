"""Hybrid Knowledge Base search: by meaning (vectors) and by exact words (full text)."""

from dataclasses import dataclass

from app import db
from app.kb.embeddings import embed_query

CANDIDATES = 12  # chunks taken from each kind of search
MAX_SECTIONS = 4  # full sections handed to the agent
RRF_K = 60  # standard constant for reciprocal rank fusion


@dataclass
class Passage:
    section_id: int
    title: str
    kind: str
    content: str


def to_vector(values: list[float]) -> str:
    return "[" + ",".join(f"{v:.7f}" for v in values) + "]"


def fuse(rankings: list[list[int]], limit: int) -> list[int]:
    """Merges ranked section ids. A section scores by its best place in each list."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, section_id in enumerate(dict.fromkeys(ranking), start=1):
            scores[section_id] = scores.get(section_id, 0) + 1 / (RRF_K + rank)
    return sorted(scores, key=lambda s: -scores[s])[:limit]


async def by_meaning(query: str) -> list[int]:
    rows = await db.pool().fetch(
        "SELECT section_id FROM kb_chunks ORDER BY embedding <=> $1::text::vector LIMIT $2",
        to_vector(await embed_query(query)),
        CANDIDATES,
    )
    return [r["section_id"] for r in rows]


async def by_words(query: str) -> list[int]:
    """Any word may match, but rare words count more: "AgriGPT" matters more than "program".

    Postgres has no rarity-aware ranking of its own, so it is computed here (like BM25's IDF).
    """
    rows = await db.pool().fetch(
        """WITH words AS (
               SELECT word, ln((SELECT count(*) FROM kb_chunks)::float / count(c.id)) AS rarity
               FROM unnest(tsvector_to_array(to_tsvector('english', $1))) AS word
               JOIN kb_chunks c ON c.search @@ quote_literal(word)::tsquery
               GROUP BY word
           )
           SELECT c.section_id FROM kb_chunks c
           JOIN words ON c.search @@ quote_literal(word)::tsquery
           GROUP BY c.id ORDER BY sum(rarity) DESC, c.id LIMIT $2""",
        query,
        CANDIDATES,
    )
    return [r["section_id"] for r in rows]


async def search(query: str) -> list[Passage]:
    section_ids = fuse([await by_meaning(query), await by_words(query)], MAX_SECTIONS)
    rows = await db.pool().fetch("SELECT * FROM kb_sections WHERE id = ANY($1::int[])", section_ids)
    found = {r["id"]: Passage(r["id"], r["title"], r["kind"], r["content"]) for r in rows}
    return [found[i] for i in section_ids]
