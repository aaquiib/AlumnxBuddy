"""Checks that Knowledge Base search finds the right section for each test question.

Run: uv run python backend/evals/check_search.py
"""

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db
from app.kb.search import MAX_SECTIONS, search


async def main() -> None:
    questions = json.loads(Path(__file__).with_name("kb_questions.json").read_text("utf-8"))
    await db.connect()
    results = await asyncio.gather(*(search(item["q"]) for item in questions))
    await db.close()
    first = found = 0
    for item, passages in zip(questions, results, strict=True):
        titles = [p.title.split(" > ")[-1] for p in passages]
        first += titles[0] == item["section"]
        found += item["section"] in titles
        if item["section"] not in titles:
            print(f"MISSED  {item['q']}\n        got {titles}")
    print(f"Right section first: {first}/{len(questions)}")
    print(f"Right section in the top {MAX_SECTIONS}: {found}/{len(questions)}")


if __name__ == "__main__":
    asyncio.run(main())
