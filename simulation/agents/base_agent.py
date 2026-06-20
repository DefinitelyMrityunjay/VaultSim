"""
Base Agent class for VaultSim cardholders.

Each Agent represents one American Express cardholder living their financial
life. Agents hold demographic and behavioural state, and on each simulation
tick they produce a list of spending decisions via get_daily_decisions().

Phase 1/2: all decisions are rule-based (decision_type = "rule").
Phase 3: pass a DecisionRouter to get_daily_decisions() to activate LLM decisions.
"""

from __future__ import annotations

import random
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from simulation.world.world_state import WorldState

# Average number of transactions an agent makes per day (Poisson lambda).
# Scaled slightly by income bracket in get_daily_decisions().
_BASE_DAILY_TX_LAMBDA: float = 2.5

# Maximum transactions an agent can make in a single simulated day.
_MAX_DAILY_TX: int = 7


@dataclass
class Transaction:
    """
    A single spending event produced by an agent.

    Matches the Kafka message schema (Phase 4) so the same object can be
    serialised to CSV (Phase 1), Kafka JSON (Phase 4), and the DB (Phase 4).
    """

    transaction_id: str
    agent_id: str
    agent_name: str
    persona_type: str
    card_tier: str
    timestamp: datetime
    simulated_date: str          # YYYY-MM-DD
    category: str
    merchant: str
    amount: float
    currency: str = "INR"
    decision_type: str = "rule"  # "rule" | "llm"
    reasoning: Optional[str] = None
    emotional_state: Optional[str] = None
    points_earned: int = 0
    world_events_active: list[str] = field(default_factory=list)
    life_events_active: list[str] = field(default_factory=list)
    agent_financial_stress: float = 0.0
    tick: int = 0

    def to_dict(self) -> dict:
        """Flatten to a plain dict for CSV/JSON serialisation."""
        return {
            "transaction_id": self.transaction_id,
            "agent_id": self.agent_id,
            "agent_name": self.agent_name,
            "persona_type": self.persona_type,
            "card_tier": self.card_tier,
            "timestamp": self.timestamp.isoformat(),
            "simulated_date": self.simulated_date,
            "category": self.category,
            "merchant": self.merchant,
            "amount": self.amount,
            "currency": self.currency,
            "decision_type": self.decision_type,
            "reasoning": self.reasoning or "",
            "emotional_state": self.emotional_state or "",
            "points_earned": self.points_earned,
            "world_events_active": "|".join(self.world_events_active),
            "life_events_active": "|".join(self.life_events_active),
            "agent_financial_stress": self.agent_financial_stress,
            "tick": self.tick,
        }


class Agent:
    """
    A simulated American Express cardholder.

    Demographic attributes are set at creation by the agent factory.
    Behavioural state (financial_stress, life_events, current_month_spend)
    evolves as the simulation ticks forward.
    """

    def __init__(
        self,
        name: str,
        age: int,
        income_bracket: str,
        annual_income: float,
        card_tier: str,
        persona_type: str,
        spending_personality: dict[str, float],
        rewards_awareness: float,
        financial_stress: float,
        location: str,
        llm_trigger_categories: list[str] | None = None,
    ) -> None:
        self.agent_id: str = str(uuid.uuid4())
        self.name: str = name
        self.age: int = age
        self.income_bracket: str = income_bracket
        self.annual_income: float = annual_income
        self.card_tier: str = card_tier
        self.persona_type: str = persona_type
        self.spending_personality: dict[str, float] = spending_personality
        self.rewards_awareness: float = rewards_awareness
        self.financial_stress: float = financial_stress
        # Categories that always escalate to LLM reasoning (persona-defined).
        self.llm_trigger_categories: list[str] = llm_trigger_categories or []
        self.points_balance: int = random.randint(0, 150_000)
        self.current_month_spend: float = 0.0
        self.life_events: list[str] = []
        self.location: str = location
        self.created_at: datetime = datetime.utcnow()
        self.churn_risk: float = 0.0

    # ------------------------------------------------------------------
    # Core simulation interface
    # ------------------------------------------------------------------

    def get_daily_decisions(
        self,
        world_state: "WorldState",
        tick: int,
        router=None,
    ) -> list[Transaction]:
        """
        Generate all spending transactions for one simulated day.

        Transaction count is drawn from a Poisson-like distribution anchored
        to income bracket. Categories are sampled from spending_personality
        weights to reflect each agent's lifestyle.

        Args:
            router: Optional DecisionRouter. When provided, qualifying decisions
                    are escalated to the LLM engine (Phase 3). When None, all
                    decisions use the rule engine (Phase 1/2 behaviour).
        """
        from simulation.world.merchant_network import get_random_merchant
        from simulation.decisions.rule_engine import calculate_spend, calculate_points

        income_lambda = {
            "low": 1.8, "medium": 2.5, "high": 3.2, "ultra_high": 4.0,
        }.get(self.income_bracket, 2.5)

        n_tx = 0
        while n_tx < 1:
            n_tx = max(1, min(_MAX_DAILY_TX, round(random.gauss(income_lambda, 1.2))))

        categories = list(self.spending_personality.keys())
        weights = list(self.spending_personality.values())
        chosen_categories = random.choices(categories, weights=weights, k=n_tx)

        transactions: list[Transaction] = []
        for category in chosen_categories:
            merchant = get_random_merchant(category)
            rule_amount = calculate_spend(self, category, merchant, world_state)

            # Phase 3: route through LLM or rule engine.
            if router is not None:
                result = router.make_decision(self, category, rule_amount, merchant, world_state)
                if not result.get("proceed", True):
                    # Agent decided against this purchase — skip the transaction.
                    continue
                final_amount = result["amount"]
                final_merchant = result["merchant"]
                decision_type = result["decision_type"]
                reasoning = result.get("reasoning")
                emotional_state = result.get("emotional_state")
            else:
                final_amount = rule_amount
                final_merchant = merchant
                decision_type = "rule"
                reasoning = None
                emotional_state = None

            points = calculate_points(final_amount, self.card_tier, category)

            tx = Transaction(
                transaction_id=str(uuid.uuid4()),
                agent_id=self.agent_id,
                agent_name=self.name,
                persona_type=self.persona_type,
                card_tier=self.card_tier,
                timestamp=datetime.utcnow(),
                simulated_date=world_state.current_date.strftime("%Y-%m-%d"),
                category=category,
                merchant=final_merchant,
                amount=final_amount,
                decision_type=decision_type,
                reasoning=reasoning,
                emotional_state=emotional_state,
                points_earned=points,
                world_events_active=list(world_state.active_events),
                life_events_active=list(self.life_events),
                agent_financial_stress=self.financial_stress,
                tick=tick,
            )
            self.current_month_spend += final_amount
            self.points_balance += points
            transactions.append(tx)

        return transactions

    def apply_life_event(self, event: str) -> None:
        """
        Apply a life event to this agent.

        Life events persist until explicitly cleared and influence the modifier
        stack inside the rule engine on every subsequent tick.
        """
        if event not in self.life_events:
            self.life_events.append(event)

        # Immediate state adjustments for certain events.
        immediate = {
            "job_loss":          lambda: setattr(self, "financial_stress", min(1.0, self.financial_stress + 0.4)),
            "promotion":         lambda: setattr(self, "annual_income", self.annual_income * 1.20),
            "medical_emergency": lambda: setattr(self, "financial_stress", min(1.0, self.financial_stress + 0.5)),
            "divorce":           lambda: setattr(self, "financial_stress", min(1.0, self.financial_stress + 0.3)),
        }
        if event in immediate:
            immediate[event]()

    def get_context_string(self) -> str:
        """One-paragraph agent summary used in LLM decision prompts (Phase 3)."""
        top_categories = sorted(
            self.spending_personality.items(), key=lambda x: x[1], reverse=True
        )[:3]
        top_str = ", ".join(f"{cat} ({w:.0%})" for cat, w in top_categories)
        return (
            f"{self.name}, {self.age}yo {self.persona_type.replace('_', ' ')} in {self.location}. "
            f"Amex {self.card_tier.title()} card, ₹{self.annual_income:,.0f}/yr income. "
            f"Top spending: {top_str}. "
            f"Rewards awareness: {self.rewards_awareness:.0%}, "
            f"Financial stress: {self.financial_stress:.0%}. "
            f"Points balance: {self.points_balance:,}. "
            f"Active life events: {', '.join(self.life_events) or 'none'}."
        )

    def to_dict(self) -> dict:
        """Serialise agent profile for DB storage or export."""
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "age": self.age,
            "income_bracket": self.income_bracket,
            "annual_income": self.annual_income,
            "card_tier": self.card_tier,
            "persona_type": self.persona_type,
            "spending_personality": self.spending_personality,
            "rewards_awareness": self.rewards_awareness,
            "financial_stress": self.financial_stress,
            "points_balance": self.points_balance,
            "current_month_spend": self.current_month_spend,
            "life_events": self.life_events,
            "location": self.location,
            "created_at": self.created_at.isoformat(),
        }

    def __repr__(self) -> str:
        return f"<Agent {self.name} | {self.persona_type} | {self.card_tier} | ₹{self.annual_income:,.0f}>"
