"""
Decision router for VaultSim — Phase 3.

Routes each agent spending decision to either the rule engine (fast, 90% of
decisions) or the LLM engine (Groq, 10% of meaningful decisions).

Routing logic — sends to LLM if ANY condition is true:
  1. category is in agent.llm_trigger_categories (persona-defined high-signal categories)
  2. amount > agent.annual_income * 0.02  (significant purchase threshold)
  3. agent has active life events          (context-rich — LLM adds colour)
  4. world has active events AND agent.rewards_awareness > 0.7  (savvy agent in volatile world)
  5. random roll < 0.05                   (5% random sample for variety)

Rate limit guard: if LLM calls in the last 60 seconds >= LLM_RATE_LIMIT_PER_MINUTE,
forces RULE regardless of conditions above. Logged as WARNING.
"""

from __future__ import annotations

import logging
import os
import random
import time
from collections import deque
from typing import Any, Optional

log = logging.getLogger("[VAULTSIM] [ROUTER]")

# Significant purchase threshold as a fraction of annual income.
_SIGNIFICANT_PURCHASE_FRACTION: float = 0.02

# Default rate limit (overridden by env var LLM_RATE_LIMIT_PER_MINUTE).
_DEFAULT_RATE_LIMIT: int = 450


class DecisionRouter:
    """
    Routes agent decisions between rule engine and LLM engine.

    Single instance shared across all agents in a simulation run. Thread-safe
    enough for batch mode (single-threaded); Phase 5 will need async locking
    for concurrent agent coroutines.
    """

    def __init__(self, llm_enabled: bool = True) -> None:
        self.llm_enabled = llm_enabled
        self.rate_limit: int = int(os.getenv("LLM_RATE_LIMIT_PER_MINUTE", _DEFAULT_RATE_LIMIT))
        self._call_times: deque[float] = deque()   # wall-clock timestamps of LLM calls
        self._llm: Optional[Any] = None            # lazy-loaded LLMEngine
        self._stats = {"rule": 0, "llm": 0, "llm_fallback": 0, "rate_limited": 0}

    # ------------------------------------------------------------------
    # LLM engine (lazy init so import errors surface only when LLM needed)
    # ------------------------------------------------------------------

    def _get_llm_engine(self):
        if self._llm is None:
            from simulation.decisions.llm_engine import LLMEngine
            self._llm = LLMEngine()
        return self._llm

    # ------------------------------------------------------------------
    # Rate limiting
    # ------------------------------------------------------------------

    def _is_rate_limited(self) -> bool:
        now = time.monotonic()
        cutoff = now - 60.0
        while self._call_times and self._call_times[0] < cutoff:
            self._call_times.popleft()
        return len(self._call_times) >= self.rate_limit

    def _record_llm_call(self) -> None:
        self._call_times.append(time.monotonic())

    # ------------------------------------------------------------------
    # Routing decision
    # ------------------------------------------------------------------

    def should_use_llm(self, agent: Any, category: str, amount: float, world_state: Any) -> bool:
        """Return True if this decision should go to the LLM."""
        if not self.llm_enabled:
            return False

        if self._is_rate_limited():
            self._stats["rate_limited"] += 1
            log.warning("Rate limit reached — forcing rule engine for %s/%s", agent.name, category)
            return False

        trigger_categories = getattr(agent, "llm_trigger_categories", [])
        significant_threshold = agent.annual_income * _SIGNIFICANT_PURCHASE_FRACTION
        has_life_events = bool(agent.life_events)
        world_events_active = bool(getattr(world_state, "active_events", []))
        rewards_savvy = agent.rewards_awareness > 0.7
        random_sample = random.random() < 0.05

        return (
            category in trigger_categories        # condition 1
            or amount > significant_threshold     # condition 2
            or has_life_events                    # condition 3
            or (world_events_active and rewards_savvy)  # condition 4
            or random_sample                      # condition 5
        )

    # ------------------------------------------------------------------
    # Main entry point called from Agent.get_daily_decisions
    # ------------------------------------------------------------------

    def make_decision(
        self,
        agent: Any,
        category: str,
        rule_amount: float,
        rule_merchant: str,
        world_state: Any,
    ) -> dict:
        """
        Route the decision and return a result dict.

        Always returns a dict with at minimum:
            decision_type: "rule" | "llm"
            amount: float
            merchant: str
            reasoning: str | None
            emotional_state: str | None

        Falls back to rule on any LLM failure.
        """
        use_llm = self.should_use_llm(agent, category, rule_amount, world_state)

        if not use_llm:
            self._stats["rule"] += 1
            return {
                "decision_type": "rule",
                "amount": rule_amount,
                "merchant": rule_merchant,
                "reasoning": None,
                "emotional_state": None,
                "proceed": True,
            }

        # Attempt LLM decision.
        try:
            engine = self._get_llm_engine()
            llm_result = engine.make_decision(
                agent, category, rule_amount, rule_merchant, world_state
            )
            self._record_llm_call()
            self._stats["llm"] += 1

            final_merchant = llm_result.get("merchant_preference") or rule_merchant
            return {
                "decision_type": "llm",
                "amount": llm_result.get("final_amount", rule_amount),
                "merchant": final_merchant,
                "reasoning": llm_result.get("reasoning"),
                "emotional_state": llm_result.get("emotional_state"),
                "proceed": llm_result.get("proceed", True),
            }

        except Exception as exc:
            self._stats["llm_fallback"] += 1
            log.warning(
                "[%s] LLM failed for %s/%s — falling back to rule. Error: %s",
                agent.name, category, rule_amount, exc,
            )
            return {
                "decision_type": "rule",
                "amount": rule_amount,
                "merchant": rule_merchant,
                "reasoning": None,
                "emotional_state": None,
                "proceed": True,
            }

    # ------------------------------------------------------------------
    # Stats
    # ------------------------------------------------------------------

    def print_stats(self) -> None:
        total = sum(self._stats.values())
        if total == 0:
            return
        log.info(
            "Router stats — rule: %d  llm: %d  llm_fallback: %d  rate_limited: %d  (%.1f%% LLM)",
            self._stats["rule"], self._stats["llm"],
            self._stats["llm_fallback"], self._stats["rate_limited"],
            self._stats["llm"] / total * 100 if total else 0,
        )
