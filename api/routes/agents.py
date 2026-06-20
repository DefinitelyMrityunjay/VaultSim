"""
Agent query and metrics endpoints — Phase 5.

REST endpoints for the dashboard to fetch agent profiles, cohort spend,
category breakdowns, top spenders, and churn risk signals. All DB calls
use pandas read_sql over a SQLAlchemy Session (checked out from the shared
pool) and run via run_in_executor so they do not block the async event loop.
"""

from __future__ import annotations

import asyncio
import logging
from functools import partial

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from api.db.timescale import get_db

log = logging.getLogger("[VAULTSIM] [AGENTS]")

router = APIRouter(tags=["agents"])


# ---------------------------------------------------------------------------
# Synchronous DB helpers
#
# Each helper accepts a Session whose underlying connection is already checked
# out from the shared pool.  db.connection() returns the live SQLAlchemy
# Connection; pandas read_sql uses it directly without opening a new one.
# ---------------------------------------------------------------------------

def _agents_list(db: Session) -> list[dict]:
    import pandas as pd
    conn = db.connection()
    df = pd.read_sql(
        "SELECT agent_id, name, persona_type, card_tier, annual_income, location FROM agents ORDER BY name",
        conn,
    )
    return df.to_dict(orient="records")


def _agent_detail(db: Session, agent_id: str) -> dict | None:
    import pandas as pd
    conn = db.connection()
    agents_df = pd.read_sql(
        "SELECT * FROM agents WHERE agent_id = %(aid)s",
        conn, params={"aid": agent_id},
    )
    if agents_df.empty:
        return None
    txns_df = pd.read_sql(
        """SELECT category, merchant, amount, decision_type, reasoning, timestamp
           FROM transactions WHERE agent_id = %(aid)s
           ORDER BY timestamp DESC LIMIT 20""",
        conn, params={"aid": agent_id},
    )
    return {
        "agent": agents_df.iloc[0].to_dict(),
        "recent_transactions": txns_df.to_dict(orient="records"),
    }


def _cohort_metrics(db: Session) -> list[dict]:
    import pandas as pd
    conn = db.connection()
    df = pd.read_sql("""
        SELECT card_tier,
               COUNT(*) AS tx_count,
               ROUND(SUM(amount)::numeric, 2)  AS total_spend,
               ROUND(AVG(amount)::numeric, 2)  AS avg_spend
        FROM transactions
        GROUP BY card_tier
        ORDER BY total_spend DESC
    """, conn)
    return df.to_dict(orient="records")


def _category_metrics(db: Session) -> list[dict]:
    import pandas as pd
    conn = db.connection()
    df = pd.read_sql("""
        SELECT category,
               COUNT(*) AS tx_count,
               ROUND(SUM(amount)::numeric, 2)  AS total_spend,
               ROUND(AVG(amount)::numeric, 2)  AS avg_spend
        FROM transactions
        GROUP BY category
        ORDER BY total_spend DESC
    """, conn)
    return df.to_dict(orient="records")


def _top_agents(db: Session) -> list[dict]:
    import pandas as pd
    conn = db.connection()
    df = pd.read_sql("""
        SELECT agent_name, persona_type, card_tier,
               COUNT(*) AS tx_count,
               ROUND(SUM(amount)::numeric, 2) AS total_spend
        FROM transactions
        GROUP BY agent_name, persona_type, card_tier
        ORDER BY total_spend DESC
        LIMIT 10
    """, conn)
    return df.to_dict(orient="records")


def _churn_risk(db: Session) -> dict:
    import pandas as pd
    conn = db.connection()
    df = pd.read_sql("""
        SELECT agent_id, agent_name, card_tier, persona_type,
               COUNT(*) AS tx_count,
               MAX(timestamp) AS last_seen,
               ROUND(AVG(amount)::numeric, 2) AS avg_amount
        FROM transactions
        GROUP BY agent_id, agent_name, card_tier, persona_type
        ORDER BY tx_count ASC
    """, conn)
    if df.empty:
        return {"high_risk": [], "medium_risk": [], "low_risk_count": 0}
    median = float(df["tx_count"].median())
    high = df[df["tx_count"] < median * 0.5].to_dict(orient="records")
    medium = df[
        (df["tx_count"] >= median * 0.5) & (df["tx_count"] < median * 0.8)
    ].to_dict(orient="records")
    return {
        "high_risk": high,
        "medium_risk": medium,
        "low_risk_count": max(0, len(df) - len(high) - len(medium)),
    }


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

async def _exec(fn, *args):
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, partial(fn, *args))


@router.get("/agents")
async def list_agents(db: Session = Depends(get_db)):
    return await _exec(_agents_list, db)


@router.get("/agents/{agent_id}")
async def get_agent(agent_id: str, db: Session = Depends(get_db)):
    result = await _exec(_agent_detail, db, agent_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    return result


@router.get("/metrics/cohort")
async def cohort_metrics(db: Session = Depends(get_db)):
    return await _exec(_cohort_metrics, db)


@router.get("/metrics/categories")
async def category_metrics(db: Session = Depends(get_db)):
    return await _exec(_category_metrics, db)


@router.get("/metrics/top_agents")
async def top_agents(db: Session = Depends(get_db)):
    return await _exec(_top_agents, db)


@router.get("/metrics/churn_risk")
async def churn_risk(db: Session = Depends(get_db)):
    return await _exec(_churn_risk, db)
