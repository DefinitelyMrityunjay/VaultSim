"""
TimescaleDB connection and query utilities for VaultSim.

Provides:
  get_engine()           — SQLAlchemy engine singleton (shared pool, for Pandas read_sql)
  get_db()               — FastAPI dependency: yields a Session, closed in finally
  get_connection()       — psycopg2 connection (for pipeline writes — consumer_db only)
  init_schema()          — run DDL from init.sql (idempotent)
  insert_transaction()   — single-row insert
  insert_transactions_batch() — bulk insert via COPY (fast)
  insert_agent()         — upsert agent profile row

All connection parameters read from environment variables loaded by main.py
or set in .env. Defaults match the docker-compose.yml service configuration.

Pool settings (shared across the whole API process):
  pool_size=5        — persistent connections kept open
  max_overflow=2     — extra connections allowed under burst load (total cap: 7)
  pool_recycle=300   — close + reopen connections idle >5 min (prevents server-side
                       timeout drops)
  pool_pre_ping=True — test each connection before use; automatically replaces
                       stale ones without surfacing errors to callers
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Generator

log = logging.getLogger("[VAULTSIM] [TIMESCALE]")

# ---------------------------------------------------------------------------
# Connection config from environment
# ---------------------------------------------------------------------------

def _db_dsn() -> str:
    return (
        f"postgresql://{os.getenv('POSTGRES_USER', 'vaultsim')}"
        f":{os.getenv('POSTGRES_PASSWORD', 'vaultsim_dev')}"
        f"@{os.getenv('POSTGRES_HOST', 'localhost')}"
        f":{os.getenv('POSTGRES_PORT', '5432')}"
        f"/{os.getenv('POSTGRES_DB', 'vaultsim')}"
    )


# ---------------------------------------------------------------------------
# SQLAlchemy engine — module-level singleton shared by all API requests
# ---------------------------------------------------------------------------

_engine = None


def get_engine():
    """
    Return the shared SQLAlchemy engine, creating it on first call.

    The engine is a singleton so all callers share one connection pool.
    Creating a new Engine per request was the root cause of FATAL: sorry,
    too many clients already — each Engine starts its own pool and never
    releases connections from prior requests.
    """
    global _engine
    if _engine is None:
        try:
            from sqlalchemy import create_engine as _create
        except ImportError:
            raise RuntimeError("sqlalchemy not installed. Run: pip install sqlalchemy")
        _engine = _create(
            _db_dsn(),
            pool_size=5,
            max_overflow=2,
            pool_recycle=300,
            pool_pre_ping=True,
        )
        log.info("SQLAlchemy engine created (pool_size=5, max_overflow=2)")
    return _engine


# ---------------------------------------------------------------------------
# FastAPI dependency
# ---------------------------------------------------------------------------

def get_db() -> Generator:
    """
    FastAPI dependency that yields a SQLAlchemy Session.

    Usage in route handlers:
        from sqlalchemy.orm import Session
        from fastapi import Depends
        from api.db.timescale import get_db

        @router.get("/something")
        async def handler(db: Session = Depends(get_db)):
            return await run_in_executor(None, my_sync_fn, db)

    The session's underlying connection is checked out of the shared pool
    when first used and returned automatically when the session closes.
    """
    from sqlalchemy.orm import Session
    db = Session(get_engine())
    try:
        yield db
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Raw psycopg2 connection — used ONLY by pipeline/consumer_db.py
# ---------------------------------------------------------------------------

def get_connection():
    """Return a raw psycopg2 connection for synchronous pipeline writes.

    Not used by any API route. The consumer holds one persistent connection
    for the lifetime of its process.
    """
    try:
        import psycopg2
    except ImportError:
        raise RuntimeError("psycopg2-binary not installed. Run: pip install psycopg2-binary")
    return psycopg2.connect(_db_dsn())


def init_schema() -> None:
    """
    Run the DDL init script against the connected database.

    Idempotent — all statements use IF NOT EXISTS. Safe to call every time
    the consumer starts; no-op if schema already exists.
    """
    sql_path = Path(__file__).parent / "init.sql"
    sql = sql_path.read_text(encoding="utf-8")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()
        log.info("Schema initialised from %s", sql_path)
    except Exception as exc:
        conn.rollback()
        log.error("Schema init failed: %s", exc)
        raise
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Write helpers (psycopg2-based, used by consumer_db.py)
# ---------------------------------------------------------------------------

_INSERT_TX = """
INSERT INTO transactions (
    transaction_id, agent_id, agent_name, persona_type, card_tier,
    timestamp, simulated_date, category, merchant, amount, currency,
    decision_type, reasoning, emotional_state, points_earned,
    world_events_active, life_events_active, agent_financial_stress, tick
) VALUES (
    %(transaction_id)s, %(agent_id)s, %(agent_name)s, %(persona_type)s, %(card_tier)s,
    %(timestamp)s, %(simulated_date)s, %(category)s, %(merchant)s, %(amount)s, %(currency)s,
    %(decision_type)s, %(reasoning)s, %(emotional_state)s, %(points_earned)s,
    %(world_events_active)s, %(life_events_active)s, %(agent_financial_stress)s, %(tick)s
);
"""

_INSERT_AGENT = """
INSERT INTO agents (
    agent_id, name, persona_type, card_tier, age, annual_income, location,
    rewards_awareness, financial_stress, llm_trigger_categories
) VALUES (
    %(agent_id)s, %(name)s, %(persona_type)s, %(card_tier)s, %(age)s, %(annual_income)s,
    %(location)s, %(rewards_awareness)s, %(financial_stress)s, %(llm_trigger_categories)s
) ON CONFLICT (agent_id) DO UPDATE SET
    financial_stress = EXCLUDED.financial_stress;
"""

_INSERT_WORLD_EVENT = """
INSERT INTO world_events_log (event_type, description, duration_days, triggered_by)
VALUES (%(event_type)s, %(description)s, %(duration_days)s, %(triggered_by)s);
"""


def _prepare_tx_row(data: dict) -> dict:
    """Coerce Kafka message dict to DB-ready types."""
    row = dict(data)
    # Pipe-delimited strings → Postgres arrays
    row["world_events_active"] = (
        row["world_events_active"].split("|") if row.get("world_events_active") else []
    )
    row["life_events_active"] = (
        row["life_events_active"].split("|") if row.get("life_events_active") else []
    )
    row["reasoning"] = row.get("reasoning") or None
    row["emotional_state"] = row.get("emotional_state") or None
    return row


def insert_transaction(conn, data: dict) -> None:
    """Insert a single transaction row (used by consumer_db)."""
    with conn.cursor() as cur:
        cur.execute(_INSERT_TX, _prepare_tx_row(data))


def insert_transactions_batch(conn, rows: list[dict]) -> None:
    """Batch insert using executemany — faster than one-at-a-time for bulk loads."""
    prepared = [_prepare_tx_row(r) for r in rows]
    with conn.cursor() as cur:
        cur.executemany(_INSERT_TX, prepared)
    conn.commit()
    log.debug("Inserted batch of %d transactions", len(rows))


def insert_agent(conn, agent_data: dict) -> None:
    """Upsert an agent profile row."""
    row = dict(agent_data)
    row["llm_trigger_categories"] = agent_data.get("llm_trigger_categories") or []
    # psycopg2 needs list for ARRAY columns; spending_personality not in schema
    row.pop("spending_personality", None)
    row.pop("points_balance", None)
    row.pop("current_month_spend", None)
    row.pop("life_events", None)
    row.pop("income_bracket", None)
    row.pop("created_at", None)
    with conn.cursor() as cur:
        cur.execute(_INSERT_AGENT, row)


def log_world_event(conn, event) -> None:
    """Write a world event trigger to the audit log."""
    with conn.cursor() as cur:
        cur.execute(_INSERT_WORLD_EVENT, {
            "event_type": event.event_type,
            "description": event.description,
            "duration_days": event.duration_days,
            "triggered_by": event.triggered_by,
        })
