"""Postgres connection pool."""

import json
from pathlib import Path

import asyncpg

from app.config import get_settings

_pool: asyncpg.Pool | None = None


async def _prepare(conn: asyncpg.Connection) -> None:
    await conn.set_type_codec("jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog")


async def connect() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            get_settings().database_url.get_secret_value(),
            min_size=1,
            max_size=8,
            init=_prepare,
            # Neon's pooled host shares connections, so prepared statements cannot be cached.
            statement_cache_size=0,
        )
    return _pool


async def close() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


def pool() -> asyncpg.Pool:
    if _pool is None:
        raise RuntimeError("Database is not connected")
    return _pool


async def create_tables() -> None:
    sql = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")
    await pool().execute(sql)
