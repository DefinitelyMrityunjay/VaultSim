"""
Phase 4 verification script.

Connects to TimescaleDB and runs a Pandas read_sql query to confirm that
transactions written via the Kafka → consumer_db pipeline are queryable.

Run after:
  1. docker-compose up
  2. python pipeline/consumer_db.py  (in background)
  3. python simulation/main.py --mode batch --days 5 --agents 50 --kafka

Then:
  python scripts/verify_phase4.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

import pandas as pd
from api.db.timescale import get_engine


def main() -> None:
    print("\n[VaultSim] Phase 4 Verification — Pandas → TimescaleDB")
    print("─" * 60)

    engine = get_engine()

    # Total transaction count.
    total = pd.read_sql("SELECT COUNT(*) AS n FROM transactions", engine).iloc[0]["n"]
    print(f"\nTotal transactions in TimescaleDB: {total:,}")

    if total == 0:
        print("\nNo data found. Make sure to run:")
        print("  python simulation/main.py --mode batch --days 5 --agents 50 --kafka")
        print("  python pipeline/consumer_db.py")
        return

    # Spend by category.
    cat_df = pd.read_sql("""
        SELECT category,
               COUNT(*)                        AS tx_count,
               ROUND(SUM(amount)::numeric, 2)  AS total_spend,
               ROUND(AVG(amount)::numeric, 2)  AS avg_spend
        FROM transactions
        GROUP BY category
        ORDER BY total_spend DESC
    """, engine)

    print("\nSpend by Category:")
    print(cat_df.to_string(index=False))

    # Spend by card tier.
    tier_df = pd.read_sql("""
        SELECT card_tier,
               COUNT(*)                        AS tx_count,
               ROUND(SUM(amount)::numeric, 2)  AS total_spend
        FROM transactions
        GROUP BY card_tier
        ORDER BY total_spend DESC
    """, engine)

    print("\nSpend by Card Tier:")
    print(tier_df.to_string(index=False))

    # LLM vs rule breakdown.
    decision_df = pd.read_sql("""
        SELECT decision_type,
               COUNT(*) AS tx_count,
               ROUND(AVG(amount)::numeric, 2) AS avg_amount
        FROM transactions
        GROUP BY decision_type
    """, engine)

    print("\nDecision Type Breakdown:")
    print(decision_df.to_string(index=False))

    # Most recent 5 transactions.
    recent_df = pd.read_sql("""
        SELECT agent_name, card_tier, category, merchant,
               amount, decision_type, simulated_date
        FROM transactions
        ORDER BY timestamp DESC
        LIMIT 5
    """, engine)

    print("\nMost Recent 5 Transactions:")
    print(recent_df.to_string(index=False))

    print("\n[VaultSim] Phase 4 verification complete ✓")
    print("─" * 60)


if __name__ == "__main__":
    main()
