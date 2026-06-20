"""
VaultSim simulation entry point.

Phase 1 (batch mode): rule-based agents → CSV output.
Phase 2 adds:  --event EVENT_TYPE, --life-events, --mode compare
Phase 3 adds:  --llm    (Groq LLM for 10% of decisions → llm_decisions.jsonl)
Phase 4 adds:  --kafka  (stream every transaction to Kafka; run consumer_db.py separately)
               Requires docker-compose up first.
Phase 8 adds:  --mode live  (run indefinitely, tick by tick; honours pause/resume/speed
               signals from the FastAPI dashboard via GET /simulation/status)

Usage examples:
    python simulation/main.py --mode batch --days 30 --agents 50
    python simulation/main.py --mode batch --days 30 --agents 50 --event recession
    python simulation/main.py --mode batch --days 5  --agents 20 --llm
    python simulation/main.py --mode batch --days 5  --agents 50 --kafka
    python simulation/main.py --mode compare --days 30 --agents 100 --event recession --seed 42
    python simulation/main.py --mode live --agents 50 --kafka
    python simulation/main.py --mode live --agents 50 --tick-delay 2.0 --api-url http://localhost:8000
"""

from __future__ import annotations

import argparse
import copy
import csv
import json as _json
import logging
import random
import sys
import time
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Load .env before any other simulation imports (sets GROQ_API_KEY etc.).
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass  # python-dotenv optional for Phase 1/2 rule-only runs

from simulation.agents.agent_factory import create_population
from simulation.agents.base_agent import Agent, Transaction
from simulation.world.event_engine import (
    LIFE_EVENTS,
    LIFE_EVENT_DAILY_PROB,
    WORLD_EVENTS,
    create_event,
    apply_event_to_agents,
)
from simulation.world.world_state import WorldState
from simulation.decisions.router import DecisionRouter
from simulation.kafka.producer import TransactionProducer

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="[VAULTSIM] [MAIN] %(levelname)s %(message)s",
)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"

CSV_FIELDNAMES = [
    "transaction_id", "agent_id", "agent_name", "persona_type", "card_tier",
    "timestamp", "simulated_date", "category", "merchant", "amount", "currency",
    "decision_type", "reasoning", "emotional_state", "points_earned",
    "world_events_active", "life_events_active", "agent_financial_stress", "tick",
]


# ---------------------------------------------------------------------------
# Simulation runner
# ---------------------------------------------------------------------------

def _maybe_trigger_life_events(agents: list[Agent], enable: bool) -> None:
    """Assign random life events to a small fraction of agents at simulation start."""
    if not enable:
        return
    life_event_names = list(LIFE_EVENT_DAILY_PROB)
    for agent in agents:
        # Each agent has a 15% chance of starting with one life event.
        if random.random() < 0.15:
            event = random.choice(life_event_names)
            agent.apply_life_event(event)
            log.debug("Agent %s assigned life event: %s", agent.name, event)


def run_batch(
    n_agents: int,
    n_days: int,
    start_date: datetime,
    event_type: str | None = None,
    event_day: int = 0,
    enable_life_events: bool = False,
    llm_enabled: bool = False,
    kafka_enabled: bool = False,
    label: str = "baseline",
) -> list[Transaction]:
    """
    Run the simulation in batch mode.

    Args:
        event_type:   Name of a world event to trigger on event_day (or None).
        event_day:    Simulated day index (0-based) when the event fires.
        llm_enabled:  When True, build a DecisionRouter and activate Phase 3 LLM decisions.
        label:        Identifier for log messages (used in compare mode).

    Returns:
        Full list of Transaction objects.
    """
    log.info("[%s] Creating population of %d agents…", label.upper(), n_agents)
    population = create_population(n_agents)
    _maybe_trigger_life_events(population, enable_life_events)

    # Phase 3: build a shared router if LLM mode requested.
    router = DecisionRouter(llm_enabled=llm_enabled) if llm_enabled else None
    if router:
        log.info("[%s] LLM mode ENABLED — DecisionRouter active", label.upper())

    # Phase 4: build Kafka producer if streaming requested.
    producer = TransactionProducer() if kafka_enabled else None
    if producer:
        log.info("[%s] Kafka streaming ENABLED — topic=%s", label.upper(), producer.topic)

    tier_counts: dict[str, int] = defaultdict(int)
    for agent in population:
        tier_counts[agent.card_tier] += 1
    log.info(
        "[%s] Population: Green=%d  Gold=%d  Platinum=%d  Business=%d",
        label.upper(),
        tier_counts["green"], tier_counts["gold"],
        tier_counts["platinum"], tier_counts["business"],
    )

    active_world_events = []
    all_transactions: list[Transaction] = []

    for day_idx in range(n_days):
        current_date = start_date + timedelta(days=day_idx)

        # Fire world event on the configured day.
        if event_type and day_idx == event_day:
            evt = create_event(event_type, triggered_at_tick=day_idx, triggered_at_date=current_date)
            active_world_events.append(evt)
            apply_event_to_agents(evt, population)
            log.info(
                "[%s] *** EVENT TRIGGERED: %s (duration=%d days) ***",
                label.upper(), event_type, evt.duration_days,
            )

        # Expire events that have run their course.
        active_world_events = [e for e in active_world_events if e.is_active(day_idx)]

        # Determine world conditions from active events.
        eco_condition = "stable"
        if active_world_events:
            dominant = max(active_world_events, key=lambda e: abs(e.economic_modifier - 1.0))
            eco_condition = _infer_condition(dominant.economic_modifier)

        world_state = WorldState(
            current_date=current_date,
            economic_condition=eco_condition,
            economic_modifier=1.0,   # used as fallback only; get_effective_modifier() handles events
            active_world_events=list(active_world_events),
        )

        # Occasionally assign spontaneous life events during simulation.
        if enable_life_events:
            for agent in population:
                for evt_name, prob in LIFE_EVENT_DAILY_PROB.items():
                    if random.random() < prob and evt_name not in agent.life_events:
                        agent.apply_life_event(evt_name)

        day_tx: list[Transaction] = []
        for agent in population:
            daily = agent.get_daily_decisions(world_state, tick=day_idx, router=router)
            day_tx.extend(daily)
            # Phase 4: stream each transaction to Kafka as it's generated.
            if producer:
                for tx in daily:
                    producer.send(tx)

        all_transactions.extend(day_tx)

        # Flush Kafka queue at end of each day to keep latency bounded.
        if producer:
            producer.flush(timeout=5.0)

        if day_idx % 5 == 0 or day_idx == n_days - 1:
            log.info(
                "[%s] Day %3d/%d [%s] events=%s — %d tx today, %d total",
                label.upper(), day_idx + 1, n_days,
                current_date.strftime("%Y-%m-%d"),
                [e.event_type for e in active_world_events] or "none",
                len(day_tx),
                len(all_transactions),
            )

    if producer:
        producer.flush(timeout=10.0)
        log.info("[%s] Kafka stats: %s", label.upper(), producer.stats)

    if router:
        router.print_stats()
        llm_count = sum(1 for tx in all_transactions if tx.decision_type == "llm")
        log.info(
            "[%s] LLM decisions: %d / %d (%.1f%%)",
            label.upper(), llm_count, len(all_transactions),
            llm_count / len(all_transactions) * 100 if all_transactions else 0,
        )

    return all_transactions


def _infer_condition(modifier: float) -> str:
    if modifier >= 1.25:
        return "boom"
    elif modifier >= 1.05:
        return "growth"
    elif modifier >= 0.85:
        return "stable"
    elif modifier >= 0.70:
        return "slowdown"
    return "recession"


# ---------------------------------------------------------------------------
# Live-mode helpers
# ---------------------------------------------------------------------------

def _api_get_state(api_url: str) -> dict | None:
    """GET /simulation/status from FastAPI. Returns None on any network error."""
    try:
        import requests as _requests
        return _requests.get(f"{api_url}/simulation/status", timeout=2.0).json()
    except Exception:
        return None


def _api_post(api_url: str, path: str, data: dict | None = None) -> None:
    """POST to FastAPI. Silently ignores errors (API may not be running)."""
    try:
        body = _json.dumps(data or {}).encode()
        req = urllib.request.Request(
            f"{api_url}{path}",
            data=body,
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req, timeout=2.0)
    except Exception:
        pass


def run_live(
    n_agents: int,
    start_date: datetime,
    event_type: str | None = None,
    event_day: int = 0,
    enable_life_events: bool = False,
    llm_enabled: bool = False,
    kafka_enabled: bool = False,
    api_url: str = "http://localhost:8000",
    tick_delay: float = 2.0,
) -> None:
    """
    Run the simulation indefinitely, one tick (day) at a time.

    Between ticks the loop polls GET /simulation/status so that:
      • pause  — the loop spins (sleeping 0.5 s) until state returns to "running"
      • resume — automatically detected on the next poll
      • speed  — tick_delay / speed sets the inter-tick sleep duration

    Transactions are streamed to Kafka when --kafka is supplied; state
    (tick, date, counts) is pushed to POST /simulation/push_state after
    every tick so the dashboard header stays live even without Kafka.

    Runs until interrupted with Ctrl-C.
    """
    log.info(
        "[LIVE] Starting — agents=%d  api=%s  base-delay=%.1fs  kafka=%s  llm=%s",
        n_agents, api_url, tick_delay, kafka_enabled, llm_enabled,
    )

    _api_post(api_url, "/simulation/start")

    population = create_population(n_agents)
    _maybe_trigger_life_events(population, enable_life_events)

    router = DecisionRouter(llm_enabled=llm_enabled) if llm_enabled else None
    if router:
        log.info("[LIVE] LLM mode ENABLED")

    producer = TransactionProducer() if kafka_enabled else None
    if producer:
        log.info("[LIVE] Kafka streaming ENABLED — topic=%s", producer.topic)

    active_world_events: list = []
    total_transactions = 0
    day_idx = 0

    try:
        while True:
            # --- Honour pause: poll until state is not paused ---
            api_state = _api_get_state(api_url)
            while api_state is not None and api_state.get("paused", False):
                log.debug("[LIVE] Paused — waiting…")
                time.sleep(0.5)
                api_state = _api_get_state(api_url)

            # --- Read current speed (default 1×) ---
            speed = float((api_state or {}).get("speed") or 1.0)
            speed = max(speed, 0.1)

            # --- One simulation tick ---
            current_date = start_date + timedelta(days=day_idx)

            if event_type and day_idx == event_day:
                evt = create_event(
                    event_type,
                    triggered_at_tick=day_idx,
                    triggered_at_date=current_date,
                )
                active_world_events.append(evt)
                apply_event_to_agents(evt, population)
                log.info("[LIVE] *** EVENT TRIGGERED: %s ***", event_type)

            active_world_events = [e for e in active_world_events if e.is_active(day_idx)]

            eco_condition = "stable"
            if active_world_events:
                dominant = max(active_world_events, key=lambda e: abs(e.economic_modifier - 1.0))
                eco_condition = _infer_condition(dominant.economic_modifier)

            world_state = WorldState(
                current_date=current_date,
                economic_condition=eco_condition,
                economic_modifier=1.0,
                active_world_events=list(active_world_events),
            )

            if enable_life_events:
                for agent in population:
                    for evt_name, prob in LIFE_EVENT_DAILY_PROB.items():
                        if random.random() < prob and evt_name not in agent.life_events:
                            agent.apply_life_event(evt_name)

            day_tx: list[Transaction] = []
            for agent in population:
                daily = agent.get_daily_decisions(world_state, tick=day_idx, router=router)
                day_tx.extend(daily)
                if producer:
                    for tx in daily:
                        producer.send(tx)

            total_transactions += len(day_tx)

            if producer:
                producer.flush(timeout=5.0)

            log.info(
                "[LIVE] Tick %4d  [%s]  speed=%.1fx  %d tx this tick  %d total",
                day_idx,
                current_date.strftime("%Y-%m-%d"),
                speed,
                len(day_tx),
                total_transactions,
            )

            # Push state to API so dashboard header updates without requiring Kafka.
            _api_post(api_url, "/simulation/push_state", {
                "tick": day_idx,
                "simulated_date": current_date.strftime("%Y-%m-%d"),
                "agents_count": n_agents,
                "total_transactions": total_transactions,
            })

            day_idx += 1

            # Inter-tick sleep, inversely proportional to speed multiplier.
            time.sleep(tick_delay / speed)

    except KeyboardInterrupt:
        log.info("[LIVE] Interrupted — stopped after %d ticks.", day_idx)
    finally:
        if producer:
            producer.flush(timeout=10.0)
            log.info("[LIVE] Kafka stats: %s", producer.stats)
        if router:
            router.print_stats()


# ---------------------------------------------------------------------------
# Output writers
# ---------------------------------------------------------------------------

def write_csv(transactions: list[Transaction], filename: str = "transactions.csv") -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / filename
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        for tx in transactions:
            writer.writerow(tx.to_dict())
    log.info("Wrote %d transactions → %s", len(transactions), path)
    return path


def print_summary(transactions: list[Transaction], title: str = "Simulation Summary") -> None:
    total_spend = sum(tx.amount for tx in transactions)
    total_points = sum(tx.points_earned for tx in transactions)
    if not transactions:
        print("No transactions to summarise.")
        return

    category_spend: dict[str, float] = defaultdict(float)
    category_count: dict[str, int] = defaultdict(int)
    tier_spend: dict[str, float] = defaultdict(float)
    tier_count: dict[str, int] = defaultdict(int)
    persona_spend: dict[str, float] = defaultdict(float)

    for tx in transactions:
        category_spend[tx.category] += tx.amount
        category_count[tx.category] += 1
        tier_spend[tx.card_tier] += tx.amount
        tier_count[tx.card_tier] += 1
        persona_spend[tx.persona_type] += tx.amount

    sep = "─" * 62
    print(f"\n{sep}")
    print(f"  VAULTSIM — {title}")
    print(sep)
    print(f"  Total transactions : {len(transactions):,}")
    print(f"  Total spend        : ${total_spend:,.2f}")
    print(f"  Total points earned: {total_points:,}")
    print(f"  Avg transaction    : ${total_spend / len(transactions):,.2f}")
    print()

    print("  SPEND BY CATEGORY")
    print(sep)
    for cat, spend in sorted(category_spend.items(), key=lambda x: x[1], reverse=True):
        pct = spend / total_spend * 100
        avg = spend / category_count[cat]
        bar = "█" * int(pct / 2)
        print(f"  {cat:<14} {bar:<30} ${spend:>10,.0f}  ({pct:4.1f}%)  avg ${avg:,.0f}")
    print()

    print("  SPEND BY CARD TIER")
    print(sep)
    for tier in ["platinum", "gold", "business", "green"]:
        if tier not in tier_spend:
            continue
        spend = tier_spend[tier]
        count = tier_count[tier]
        print(f"  {tier:<10} {count:>5} tx  ${spend:>12,.0f}  ({spend/total_spend*100:4.1f}%)  avg tx ${spend/count:,.0f}")

    print(f"\n  Output: {OUTPUT_DIR}")
    print(sep)


def print_comparison(baseline_tx: list[Transaction], event_tx: list[Transaction], event_type: str) -> None:
    """Print a side-by-side before/after comparison for a world event."""
    def _cat_totals(txs: list[Transaction]) -> dict[str, float]:
        d: dict[str, float] = defaultdict(float)
        for tx in txs:
            d[tx.category] += tx.amount
        return d

    base_totals = _cat_totals(baseline_tx)
    event_totals = _cat_totals(event_tx)
    all_cats = sorted(set(base_totals) | set(event_totals))

    sep = "─" * 72
    print(f"\n{sep}")
    print(f"  VAULTSIM — SCENARIO COMPARISON: baseline vs {event_type.upper()}")
    print(sep)
    print(f"  {'CATEGORY':<14}  {'BASELINE':>12}  {'SCENARIO':>12}  {'DELTA':>10}  {'CHANGE':>8}")
    print(sep)

    for cat in all_cats:
        b = base_totals.get(cat, 0.0)
        e = event_totals.get(cat, 0.0)
        delta = e - b
        pct = ((e - b) / b * 100) if b > 0 else 0.0
        arrow = "▼" if pct < -5 else ("▲" if pct > 5 else " ")
        print(f"  {cat:<14}  ${b:>11,.0f}  ${e:>11,.0f}  {delta:>+10,.0f}  {arrow}{pct:>+6.1f}%")

    # Totals row
    b_total = sum(base_totals.values())
    e_total = sum(event_totals.values())
    delta_total = e_total - b_total
    pct_total = (e_total - b_total) / b_total * 100 if b_total > 0 else 0.0
    print(sep)
    print(f"  {'TOTAL':<14}  ${b_total:>11,.0f}  ${e_total:>11,.0f}  {delta_total:>+10,.0f}  {pct_total:>+7.1f}%")
    print(sep)

    # Highlighted observations
    print()
    print("  KEY OBSERVATIONS:")
    for cat in ["flights", "hotels", "dining", "retail"]:
        b = base_totals.get(cat, 0.0)
        e = event_totals.get(cat, 0.0)
        if b > 0:
            pct = (e - b) / b * 100
            direction = "DOWN" if pct < 0 else "UP"
            if abs(pct) > 5:
                print(f"  • {cat.title():<12} {direction} {abs(pct):.1f}%  (${b:,.0f} → ${e:,.0f})")
    print(sep)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="VaultSim — AI Credit Card Ecosystem Simulation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--mode", choices=["batch", "compare", "live"], default="batch",
                        help="batch: single run → CSV | compare: baseline vs event | live: run indefinitely")
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--agents", type=int, default=250)
    parser.add_argument("--start-date", type=str, default="2024-01-01")
    parser.add_argument("--event", type=str, default=None,
                        choices=list(WORLD_EVENTS),
                        help="World event to trigger during simulation")
    parser.add_argument("--event-day", type=int, default=0,
                        help="Simulated day index (0-based) to trigger the event")
    parser.add_argument("--life-events", action="store_true",
                        help="Randomly assign life events to agents")
    parser.add_argument("--seed", type=int, default=None,
                        help="Random seed for reproducible runs")
    parser.add_argument("--llm", action="store_true",
                        help="Enable Phase 3 LLM decisions via Groq (requires GROQ_API_KEY in .env)")
    parser.add_argument("--kafka", action="store_true",
                        help="Enable Phase 4 Kafka streaming (requires docker-compose up)")
    parser.add_argument("--api-url", type=str, default="http://localhost:8000",
                        help="FastAPI base URL polled by --mode live for pause/resume/speed signals")
    parser.add_argument("--tick-delay", type=float, default=2.0,
                        help="Base seconds between ticks in live mode at speed 1× (default: 2.0)")
    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)
        log.info("Random seed: %d", args.seed)

    start_date = datetime.strptime(args.start_date, "%Y-%m-%d")

    log.info(
        "Starting VaultSim | mode=%s | agents=%d | days=%s | start=%s | event=%s | llm=%s | kafka=%s",
        args.mode, args.agents,
        args.days if args.mode != "live" else "∞",
        args.start_date, args.event or "none", args.llm, args.kafka,
    )

    if args.mode == "batch":
        transactions = run_batch(
            n_agents=args.agents,
            n_days=args.days,
            start_date=start_date,
            event_type=args.event,
            event_day=args.event_day,
            enable_life_events=args.life_events,
            llm_enabled=args.llm,
            kafka_enabled=args.kafka,
            label=args.event or "baseline",
        )
        suffix = f"_{args.event}" if args.event else ""
        write_csv(transactions, f"transactions{suffix}.csv")
        print_summary(transactions, title=f"Phase 2 — {args.event or 'Baseline'} Run")

    elif args.mode == "live":
        run_live(
            n_agents=args.agents,
            start_date=start_date,
            event_type=args.event,
            event_day=args.event_day,
            enable_life_events=args.life_events,
            llm_enabled=args.llm,
            kafka_enabled=args.kafka,
            api_url=args.api_url,
            tick_delay=args.tick_delay,
        )

    elif args.mode == "compare":
        if not args.event:
            log.error("--mode compare requires --event EVENT_TYPE")
            sys.exit(1)

        seed_base = args.seed or 42
        random.seed(seed_base)
        baseline_tx = run_batch(
            n_agents=args.agents,
            n_days=args.days,
            start_date=start_date,
            event_type=None,
            enable_life_events=args.life_events,
            llm_enabled=args.llm,
            label="baseline",
        )

        random.seed(seed_base)   # same population seed → apples-to-apples comparison
        event_tx = run_batch(
            n_agents=args.agents,
            n_days=args.days,
            start_date=start_date,
            event_type=args.event,
            event_day=args.event_day,
            enable_life_events=args.life_events,
            llm_enabled=args.llm,
            label=args.event,
        )

        write_csv(baseline_tx, "baseline.csv")
        write_csv(event_tx, f"{args.event}.csv")
        print_comparison(baseline_tx, event_tx, args.event)


if __name__ == "__main__":
    main()
