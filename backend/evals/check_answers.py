"""Asks the live agent the questions in answers.json and checks each reply for expected text.

Uses about 25 model calls, so mind the daily limit. Pass a range to run only some of them.
Run: uv run python backend/evals/check_answers.py 0:4
"""

import asyncio
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from app import db, usage
from app.agent import graph
from app.agent.tools import Turn
from app.llm import ModelUnavailableError


def passed(item: dict, reply: str) -> bool:
    text = reply.replace("\u2019", "'").replace("\u2011", "-").replace("\u202f", " ")
    expected = all(re.search(e, text, re.IGNORECASE) for e in item["expect"])
    return expected and not any(re.match(rf"{r}\\b", text) for r in item.get("reject", []))


async def main(start: int, end: int | None) -> None:
    items = json.loads(Path(__file__).with_name("answers.json").read_text("utf-8"))[start:end]
    await db.connect()
    calls = usage.start()
    good = asked = 0
    for item in items:  # one at a time, because of the per-minute token limit
        try:
            reply = await graph.answer(item["q"], [], "", Turn(), date.today())
        except ModelUnavailableError:
            print("Stopped: every model is rate-limited. Try the rest later.")
            break
        asked += 1
        ok = passed(item, reply.text)
        good += ok
        print(f"{'PASS' if ok else 'FAIL'}  {item['q']}\n      {reply.text[:300]!r}")
    await db.close()
    cost = sum(c.cost_usd for c in calls)
    print(f"\n{good}/{asked} passed, {len(calls)} model calls, ${cost:.4f}")


if __name__ == "__main__":
    first, _, last = (sys.argv[1] if len(sys.argv) > 1 else "0:").partition(":")
    asyncio.run(main(int(first), int(last) if last else None))
