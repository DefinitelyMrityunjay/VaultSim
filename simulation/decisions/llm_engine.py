"""
LLM decision engine for VaultSim — Phase 3.

Uses Groq (Llama 3.1 70B) via LangChain to produce human-like reasoning for
meaningful agent spending decisions. Called for roughly 10% of transactions via
the DecisionRouter.

Every LLM decision is logged to output/llm_decisions.jsonl with full context
so the reasoning can be inspected in the Jupyter notebooks (Phase 7).

Fallback contract: any exception in make_decision() propagates up to the caller
(DecisionRouter) which catches it and falls back to the rule engine. This module
never silently swallows errors — it lets the router handle the fallback.
"""

from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

log = logging.getLogger("[VAULTSIM] [LLM_ENGINE]")

# ---------------------------------------------------------------------------
# Prompt template (verbatim from spec, with one extra context field)
# ---------------------------------------------------------------------------

DECISION_PROMPT = """\
You are {agent_name}, {agent_age} years old, a {persona_description} based in India.
You hold an American Express {card_tier} card.
Annual income: ₹{annual_income:,}
Current financial stress level: {stress_level} (0=relaxed, 1=highly stressed)
Rewards points balance: {points_balance:,}
Rewards awareness: {rewards_awareness} (0=ignores points, 1=optimises everything)
Spending this month so far: ₹{month_spend:,.2f}

Active life events: {life_events}
World conditions: {world_conditions}

You are about to make a decision about: {decision_context}
Category: {category}
Estimated spend: ₹{estimated_amount:.2f}

Consider your personality, current financial situation, and world conditions.
Respond ONLY with valid JSON — no explanation outside the JSON:

{{
  "proceed": true,
  "final_amount": {estimated_amount:.2f},
  "merchant_preference": "a specific merchant name",
  "reasoning": "1-2 sentences explaining your decision in first person",
  "emotional_state": "one word: excited/content/anxious/reluctant/impulsive/calculated",
  "points_consideration": "did points influence this decision? one sentence"
}}"""

# Natural-language decision context per category (fills {decision_context}).
_DECISION_CONTEXTS: dict[str, str] = {
    "flights":       "booking a flight for an upcoming trip",
    "hotels":        "booking hotel accommodation",
    "dining":        "choosing where to dine out",
    "groceries":     "a grocery shopping trip",
    "retail":        "a retail purchase you have been considering",
    "entertainment": "an entertainment or subscription purchase",
    "fuel":          "filling up your vehicle",
    "transit":       "paying for transportation",
}

# Absolute limits on LLM-modified amounts (relative to rule estimate).
_AMOUNT_FLOOR_RATIO: float = 0.4   # LLM can't drop amount below 40% of rule estimate
_AMOUNT_CEIL_RATIO: float = 3.5    # LLM can't raise amount above 350% of rule estimate


# ---------------------------------------------------------------------------
# JSONL logger
# ---------------------------------------------------------------------------

class LLMDecisionLogger:
    """Appends every LLM decision record to output/llm_decisions.jsonl."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (
            Path(__file__).resolve().parent.parent.parent / "output" / "llm_decisions.jsonl"
        )
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = open(self.path, "a", encoding="utf-8")
        self._count = 0

    def log(
        self,
        agent: Any,
        category: str,
        rule_amount: float,
        merchant_selected: str,
        llm_result: dict,
        world_state: Any,
    ) -> None:
        record = {
            "timestamp": datetime.utcnow().isoformat(),
            "agent_id": agent.agent_id,
            "agent_name": agent.name,
            "persona": agent.persona_type,
            "card_tier": agent.card_tier,
            "category": category,
            "rule_estimated_amount": round(rule_amount, 2),
            "llm_final_amount": llm_result.get("final_amount"),
            "merchant": merchant_selected,
            "proceed": llm_result.get("proceed", True),
            "reasoning": llm_result.get("reasoning", ""),
            "emotional_state": llm_result.get("emotional_state", ""),
            "points_consideration": llm_result.get("points_consideration", ""),
            "world_events_active": list(getattr(world_state, "active_events", [])),
            "life_events_active": list(getattr(agent, "life_events", [])),
        }
        self._fh.write(json.dumps(record) + "\n")
        self._fh.flush()
        self._count += 1

    def close(self) -> None:
        self._fh.close()

    @property
    def total_logged(self) -> int:
        return self._count


# ---------------------------------------------------------------------------
# LLM engine
# ---------------------------------------------------------------------------

class LLMEngine:
    """
    Wraps the Groq API via LangChain for agent spending decisions.

    Raises on failure (rate limit exceeded, bad JSON, network error) so the
    DecisionRouter can fall back to the rule engine cleanly.
    """

    def __init__(self) -> None:
        self._llm = self._build_llm()
        self.logger = LLMDecisionLogger()
        log.info("LLMEngine initialised — model=%s", os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"))

    def _build_llm(self):
        try:
            from langchain_groq import ChatGroq
        except ImportError:
            raise RuntimeError(
                "langchain-groq is not installed. Run: pip install langchain-groq"
            )

        api_key = os.getenv("GROQ_API_KEY", "")
        if not api_key or api_key == "your_groq_api_key_here":
            raise RuntimeError(
                "GROQ_API_KEY not set. Copy .env.example → .env and add your key."
            )

        model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
        return ChatGroq(
            model=model,
            temperature=0.85,          # creative enough for varied reasoning
            max_tokens=512,
            groq_api_key=api_key,
        )

    def _build_prompt(
        self,
        agent: Any,
        category: str,
        estimated_amount: float,
        world_state: Any,
    ) -> str:
        from simulation.agents.personas import PERSONAS
        persona_desc = PERSONAS.get(agent.persona_type, {}).get(
            "description", agent.persona_type.replace("_", " ")
        )
        world_cond = (
            world_state.to_description()
            if hasattr(world_state, "to_description")
            else "stable economy"
        )
        life_str = ", ".join(agent.life_events) if agent.life_events else "none"
        decision_ctx = _DECISION_CONTEXTS.get(category, f"a {category} purchase")

        return DECISION_PROMPT.format(
            agent_name=agent.name,
            agent_age=agent.age,
            persona_description=persona_desc,
            card_tier=agent.card_tier.title(),
            annual_income=int(agent.annual_income),
            stress_level=round(agent.financial_stress, 2),
            points_balance=agent.points_balance,
            rewards_awareness=round(agent.rewards_awareness, 2),
            month_spend=round(agent.current_month_spend, 2),
            life_events=life_str,
            world_conditions=world_cond,
            decision_context=decision_ctx,
            category=category,
            estimated_amount=estimated_amount,
        )

    @staticmethod
    def _parse_json(raw: str) -> dict:
        """Strip markdown fences and extract the first JSON object."""
        # Remove ```json ... ``` wrappers
        cleaned = re.sub(r"```(?:json)?\s*", "", raw).strip().rstrip("`").strip()
        # Find the outermost JSON object
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            return json.loads(match.group())
        return json.loads(cleaned)

    @staticmethod
    def _validate_and_bound(result: dict, rule_amount: float, valid_merchants: list[str]) -> dict:
        """Sanitise LLM output — amounts bounded, merchants validated."""
        # Bound final_amount
        raw_amount = float(result.get("final_amount", rule_amount))
        result["final_amount"] = round(
            max(rule_amount * _AMOUNT_FLOOR_RATIO, min(rule_amount * _AMOUNT_CEIL_RATIO, raw_amount)),
            2,
        )
        # Validate merchant preference (keep if in network, else leave as-is for caller to default)
        preferred = result.get("merchant_preference", "")
        if preferred not in valid_merchants:
            result["merchant_preference"] = None   # caller uses rule-selected merchant
        # Ensure boolean proceed
        result["proceed"] = bool(result.get("proceed", True))
        return result

    def make_decision(
        self,
        agent: Any,
        category: str,
        rule_amount: float,
        rule_merchant: str,
        world_state: Any,
    ) -> dict:
        """
        Call the LLM for a spending decision and return the parsed result dict.

        Args:
            agent: Agent-like object.
            category: Spending category.
            rule_amount: Amount calculated by the rule engine (LLM starting point).
            rule_merchant: Merchant selected by rule engine (fallback if LLM preference invalid).
            world_state: Current world conditions.

        Returns:
            Dict with keys: proceed, final_amount, merchant_preference, reasoning,
            emotional_state, points_consideration.

        Raises:
            Any exception from the Groq API or JSON parsing — caller must handle.
        """
        from simulation.world.merchant_network import MERCHANT_CATEGORIES

        prompt = self._build_prompt(agent, category, rule_amount, world_state)

        from langchain_core.messages import HumanMessage
        response = self._llm.invoke([HumanMessage(content=prompt)])
        result = self._parse_json(response.content)

        valid_merchants = MERCHANT_CATEGORIES.get(category, [])
        result = self._validate_and_bound(result, rule_amount, valid_merchants)

        # Resolve final merchant
        final_merchant = result.get("merchant_preference") or rule_merchant
        self.logger.log(agent, category, rule_amount, final_merchant, result, world_state)

        return result
