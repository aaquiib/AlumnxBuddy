"""Loads backend/data/knowledge_base.md into Postgres. Safe to run again after an edit.

Run: uv run python backend/scripts/load_kb.py
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db
from app.config import ROOT
from app.kb.chunking import load_sections
from app.kb.embeddings import embed_chunk_texts
from app.kb.search import to_vector


async def main() -> None:
    markdown = (ROOT / "backend/data/knowledge_base.md").read_text(encoding="utf-8")
    sections = load_sections(markdown)
    # The section's own title is searchable too, so "syllabus" can find "Curriculum".
    chunks = [(s, text) for s in sections for text in [s.title.split(" > ")[-1], *s.chunks]]

    vectors = await embed_chunk_texts([(s.title, text) for s, text in chunks])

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
    print(f"Loaded {len(sections)} sections and {len(chunks)} chunks")


if __name__ == "__main__":
    asyncio.run(main())
