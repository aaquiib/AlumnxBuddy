"""FastAPI app. In production it also serves the built React app from the same address."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import db
from app.api import chat, dashboard
from app.config import ROOT
from app.kb.embeddings import embed_query

logging.basicConfig(level=logging.INFO)
WEB = ROOT / "frontend" / "dist"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await db.connect()
    await db.create_tables()
    # Load the embedding model now, so the first user doesn't wait for it.
    warm_up = asyncio.create_task(embed_query("warm up"))
    yield
    warm_up.cancel()
    await db.close()


app = FastAPI(title="AlumnxBuddy", lifespan=lifespan, docs_url=None, redoc_url=None)
app.include_router(chat.router)
app.include_router(dashboard.router)


@app.get("/api/health")
async def health() -> dict:
    await db.pool().fetchval("SELECT 1")
    return {"status": "ok"}


@app.get("/api/{path:path}", include_in_schema=False)
async def unknown_api(path: str) -> None:
    raise HTTPException(404, f"No such endpoint: /api/{path}")


if WEB.exists():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def web_page(path: str) -> FileResponse:
        file = (WEB / path).resolve()
        inside = file.is_relative_to(WEB) and file.is_file()
        return FileResponse(file if inside else WEB / "index.html")
