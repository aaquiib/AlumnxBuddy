"""Loads backend/data/knowledge_base.md into Postgres. Safe to run again after an edit.

Run: uv run python backend/scripts/load_kb.py
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db, usage
from app.config import ROOT
from app.kb.chunking import load_sections
from app.kb.embeddings import embed_chunk_texts
from app.kb.search import to_vector

BATCH = 50


async def main() -> None:
    markdown = (ROOT / "backend/data/knowledge_base.md").read_text(encoding="utf-8")
    sections = load_sections(markdown)
    chunks = [(s, text) for s in sections for text in s.chunks]

    calls = usage.start()
    vectors: list[list[float]] = []
    for i in range(0, len(chunks), BATCH):
        vectors += await embed_chunk_texts([(s.title, t) for s, t in chunks[i : i + BATCH]])

    await db.connect()
    await db.create_tables()
    async with db.pool().acquire() as conn, conn.transaction():
        await conn.execute("DELETE FROM kb_sections")
        await conn.executemany(
            "INSERT INTO kb_sections (id, title, kind, content) VALUES ($1, $2, $3, $4)",
            [(s.id, s.title, s.kind, s.content) for s in sections],
        )
        await conn.executemany(
            """INSERT INTO kb_chunks (id, section_id, content, embedding, search)
               VALUES ($1, $2, $3, $4::text::vector, to_tsvector('english', $5))""",
            [
                (i, s.id, text, to_vector(vector), f"{s.title}\n{text}")
                for i, ((s, text), vector) in enumerate(zip(chunks, vectors, strict=True), 1)
            ],
        )
    await db.close()
    cost = sum(c.cost_usd for c in calls)
    print(f"Loaded {len(sections)} sections and {len(chunks)} chunks for ${cost:.5f}")


if __name__ == "__main__":
    asyncio.run(main())
