import asyncpg

from app.config import settings
from app.constants import FAIL_REASONS

_pool: asyncpg.Pool | None = None

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS reasons (
    id    INTEGER PRIMARY KEY,
    "desc" TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS phone_validations (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lead_id          TEXT NOT NULL,
    input_phone_hash TEXT NOT NULL,
    output_phone     TEXT,
    stage            TEXT NOT NULL,
    status           TEXT NOT NULL,
    fail_reason_id   INTEGER REFERENCES reasons(id),
    country_hint     TEXT,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_pv_hash_lead
    ON phone_validations (input_phone_hash, lead_id);
"""


async def init_db() -> None:
    global _pool
    _pool = await asyncpg.create_pool(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME,
        min_size=2,
        max_size=10,
    )
    async with _pool.acquire() as conn:
        await conn.execute(SCHEMA_SQL)
        for reason_id, desc in FAIL_REASONS.items():
            await conn.execute(
                """INSERT INTO reasons (id, "desc") VALUES ($1, $2)
                   ON CONFLICT (id) DO UPDATE SET "desc" = EXCLUDED."desc\"""",
                reason_id,
                desc,
            )


async def close_db() -> None:
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


def get_pool() -> asyncpg.Pool:
    if _pool is None:
        raise RuntimeError("Database pool is not initialized")
    return _pool
