"""
Agent factory for VaultSim — Indian market edition.

Generates a diverse cardholder population by sampling from the 10 persona
templates, adding random variation within each persona's defined ranges, and
distributing card tiers to mirror a typical Indian premium card portfolio:

  Green    30%
  Gold     35%
  Platinum 25%
  Business 10%

Each agent receives a randomly generated Indian name to make the live feed
feel authentic to the Indian market.
"""

from __future__ import annotations

import random

from simulation.agents.base_agent import Agent
from simulation.agents.personas import PERSONAS
from simulation.world.merchant_network import get_random_city

# Card tier distribution weights [green, gold, platinum, business].
# Ordered to match CARD_TIER_POOL entries.
_TIER_POOL = ["green", "gold", "platinum", "business"]
_TIER_WEIGHTS = [30, 35, 25, 10]

# Income bracket thresholds (annual INR).
_INCOME_BRACKETS = {
    "low":        (0,           500_000),
    "medium":     (500_000,   1_500_000),
    "high":       (1_500_000, 5_000_000),
    "ultra_high": (5_000_000, float("inf")),
}

# Indian first and last name pools for realistic agent naming.
_FIRST_NAMES = [
    "Aarav", "Aditi", "Aditya", "Akash", "Amit", "Ananya", "Anjali", "Arjun",
    "Arya", "Deepak", "Divya", "Gaurav", "Ishaan", "Kavya", "Kiran", "Lakshmi",
    "Manish", "Meera", "Mohit", "Neha", "Nikhil", "Nisha", "Pooja", "Prateek",
    "Priya", "Rahul", "Riya", "Rohit", "Sachin", "Shreya", "Siddharth", "Sneha",
    "Suresh", "Tanvi", "Uday", "Vanita", "Vikram", "Vishal", "Yash", "Zoya",
    "Abhishek", "Bhavna", "Chetan", "Dhruv", "Esha", "Farhan", "Geeta", "Harsh",
]

_LAST_NAMES = [
    "Agarwal", "Bhatia", "Chauhan", "Desai", "Gandhi", "Gupta", "Iyer", "Jain",
    "Joshi", "Kapoor", "Khanna", "Kumar", "Mehta", "Mishra", "Nair", "Patel",
    "Pillai", "Rao", "Reddy", "Sharma", "Shukla", "Singh", "Srivastava", "Trivedi",
    "Varma", "Verma", "Yadav", "Malhotra", "Saxena", "Tiwari", "Banerjee", "Das",
    "Chatterjee", "Mukherjee", "Menon", "Krishnan", "Bose", "Ghosh", "Pandey", "Dixit",
]


def _random_name() -> str:
    return f"{random.choice(_FIRST_NAMES)} {random.choice(_LAST_NAMES)}"


def _income_bracket(income: float) -> str:
    for bracket, (low, high) in _INCOME_BRACKETS.items():
        if low <= income < high:
            return bracket
    return "ultra_high"


def _pick_card_tier(persona_name: str) -> str:
    """
    Pick a card tier respecting two constraints:
    1. The persona must allow that tier.
    2. The overall population distribution must stay near target weights.

    We sample from the intersection of persona-allowed tiers and the global
    pool. This is a best-effort heuristic; distribution is approximate across
    large populations.
    """
    allowed = PERSONAS[persona_name]["card_tiers"]
    # Filter tier pool to allowed tiers, preserving relative weights.
    valid = [(tier, w) for tier, w in zip(_TIER_POOL, _TIER_WEIGHTS) if tier in allowed]
    tiers, weights = zip(*valid)
    return random.choices(tiers, weights=weights, k=1)[0]


def _add_variation(weights: dict[str, float], noise: float = 0.05) -> dict[str, float]:
    """Add small random noise to spending weights, then re-normalise to sum 1."""
    noisy = {k: max(0.01, v + random.uniform(-noise, noise)) for k, v in weights.items()}
    total = sum(noisy.values())
    return {k: round(v / total, 4) for k, v in noisy.items()}


def create_agent(persona_name: str) -> Agent:
    """Create a single Agent from a named persona template with random variation."""
    persona = PERSONAS[persona_name]
    income_low, income_high = persona["income_range"]
    annual_income = round(random.uniform(income_low, income_high), -3)  # round to ₹1000

    ra_low, ra_high = persona["rewards_awareness"]
    rewards_awareness = round(random.uniform(ra_low, ra_high), 2)

    financial_stress = round(random.betavariate(2, 5), 2)  # skewed low — most agents not stressed

    card_tier = _pick_card_tier(persona_name)
    spending_personality = _add_variation(persona["spending_weights"])
    age = random.randint(22, 72)

    return Agent(
        name=_random_name(),
        age=age,
        income_bracket=_income_bracket(annual_income),
        annual_income=annual_income,
        card_tier=card_tier,
        persona_type=persona_name,
        spending_personality=spending_personality,
        rewards_awareness=rewards_awareness,
        financial_stress=financial_stress,
        location=get_random_city(),
        llm_trigger_categories=list(persona.get("llm_trigger_categories", [])),
    )


def create_population(n: int = 250) -> list[Agent]:
    """
    Create a diverse population of n Agent objects.

    Persona distribution is uniform across all 10 archetypes (n/10 each,
    with remainder distributed randomly). Card tier distribution across the
    full population will approximate the 30/35/25/10 target.
    """
    persona_names = list(PERSONAS.keys())
    base_count = n // len(persona_names)
    remainder = n % len(persona_names)

    agents: list[Agent] = []
    for persona_name in persona_names:
        count = base_count + (1 if persona_names.index(persona_name) < remainder else 0)
        for _ in range(count):
            agents.append(create_agent(persona_name))

    # Shuffle so tier/persona groups don't cluster in the live feed.
    random.shuffle(agents)
    return agents
