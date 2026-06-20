"""
Rule-based decision engine for VaultSim.

Calculates transaction amounts for the 90% of decisions that don't require LLM
reasoning. The formula anchors on income-proportional daily spend, then applies
realistic per-category clamping and several multiplicative modifiers.

Modifier stack (all multiplicative):
  financial_stress  — high stress compresses discretionary spend
  world_modifier    — resolved via WorldState.get_effective_modifier() which picks
                      the most specific applicable rule from active world events:
                      persona+category > category > global economic_modifier
  seasonal_modifier — calendar-driven demand shifts
  life_event_mod    — individual life circumstances (job loss, promotion, etc.)
  merchant_premium  — specific merchant skews (e.g. Four Seasons vs. Airbnb)
"""

from __future__ import annotations

import random
from typing import TYPE_CHECKING

from simulation.world.calendar import get_seasonal_modifier
from simulation.world.merchant_network import get_merchant_premium

if TYPE_CHECKING:
    from simulation.world.world_state import WorldState

# Realistic transaction amount floors and ceilings per category (INR).
CATEGORY_AMOUNT_RANGES: dict[str, tuple[float, float]] = {
    "flights":       (3_000.0,  80_000.0),
    "hotels":        (1_200.0,  25_000.0),
    "dining":        (200.0,     5_000.0),
    "groceries":     (300.0,     8_000.0),
    "retail":        (500.0,    50_000.0),
    "entertainment": (100.0,     3_000.0),
    "fuel":          (500.0,     6_000.0),
    "transit":       (20.0,      1_500.0),
}

# Life event spend multipliers per category.
# Keys are life event names; values are {category: multiplier} dicts.
# Missing categories default to 1.0.
_LIFE_EVENT_MODIFIERS: dict[str, dict[str, float]] = {
    "job_loss": {
        "flights": 0.1, "hotels": 0.1, "dining": 0.5,
        "retail": 0.4, "entertainment": 0.3, "fuel": 0.7,
        "groceries": 0.8, "transit": 0.9,
    },
    "promotion": {
        "retail": 1.3, "dining": 1.2, "flights": 1.2, "hotels": 1.2,
        "entertainment": 1.2, "groceries": 1.0, "fuel": 1.0, "transit": 1.0,
    },
    "new_baby": {
        "retail": 1.4, "groceries": 1.3, "dining": 0.8,
        "flights": 0.4, "hotels": 0.4, "entertainment": 0.6,
        "fuel": 1.1, "transit": 0.9,
    },
    "home_purchase": {
        "retail": 1.6, "groceries": 1.1, "dining": 0.7,
        "flights": 0.5, "hotels": 0.5, "entertainment": 0.6,
        "fuel": 1.0, "transit": 1.0,
    },
    "divorce": {
        "dining": 0.8, "retail": 0.7, "flights": 0.6,
        "hotels": 0.6, "entertainment": 0.7, "groceries": 1.0,
        "fuel": 1.0, "transit": 1.0,
    },
    "retirement": {
        "flights": 1.1, "hotels": 1.1, "dining": 1.0,
        "groceries": 1.0, "retail": 0.9, "entertainment": 1.0,
        "fuel": 0.9, "transit": 0.9,
    },
    "vacation_booked": {
        "flights": 1.8, "hotels": 1.6, "dining": 1.3,
        "entertainment": 1.2, "retail": 1.1, "groceries": 0.8,
        "fuel": 1.0, "transit": 1.1,
    },
    "medical_emergency": {
        "flights": 0.1, "hotels": 0.1, "dining": 0.4,
        "retail": 0.3, "entertainment": 0.1, "fuel": 0.7,
        "groceries": 0.9, "transit": 0.9,
    },
}


def _get_life_event_modifier(life_events: list[str], category: str) -> float:
    """
    Combine all active life event modifiers for a category.
    Multiple events multiply together — a promotion + vacation_booked stacks.
    """
    modifier = 1.0
    for event in life_events:
        event_mods = _LIFE_EVENT_MODIFIERS.get(event, {})
        modifier *= event_mods.get(category, 1.0)
    return modifier


def calculate_spend(agent, category: str, merchant: str, world_state: "WorldState") -> float:
    """
    Calculate a realistic transaction amount for an agent in a given category.

    Base formula:
        base = (annual_income / 365) * category_weight * daily_variance

    The result is clamped to a realistic per-category range, then adjusted
    by the full modifier stack. Income acts as a positioning signal within the
    range: higher income agents naturally produce amounts toward the ceiling.

    Args:
        agent: Any Agent-like object with annual_income, spending_personality,
               financial_stress, and life_events attributes.
        category: Spending category key (e.g. "flights", "dining").
        merchant: Specific merchant name, used for premium adjustment.
        world_state: Current macro conditions.

    Returns:
        Rounded transaction amount in INR.
    """
    weight = agent.spending_personality.get(category, 0.05)
    daily_income = agent.annual_income / 365.0
    daily_variance = random.uniform(0.6, 1.8)
    raw_amount = daily_income * weight * daily_variance

    # Clamp to realistic category range.
    low, high = CATEGORY_AMOUNT_RANGES.get(category, (10.0, 500.0))
    amount = max(low, min(raw_amount, high))

    # Modifier stack.
    stress_mod = 1.0 - (agent.financial_stress * 0.5)   # 0.5–1.0
    # Phase 2: resolve world event modifier (persona+category > category > global).
    world_mod = world_state.get_effective_modifier(category, getattr(agent, "persona_type", ""))
    seasonal_mod = get_seasonal_modifier(world_state.current_date, category)
    life_mod = _get_life_event_modifier(agent.life_events, category)
    merchant_mod = get_merchant_premium(merchant)

    amount *= stress_mod * world_mod * seasonal_mod * life_mod * merchant_mod

    # Never drop below 50% of category floor (agent still buys groceries in a recession).
    return round(max(low * 0.5, amount), 2)


# Card tier points multipliers per category.
_TIER_POINTS: dict[str, dict[str, int]] = {
    "platinum": {"flights": 5, "hotels": 5, "dining": 3, "default": 1},
    "gold":     {"dining": 4, "groceries": 4, "flights": 3, "default": 1},
    "business": {"flights": 4, "hotels": 4, "dining": 4, "default": 2},
    "green":    {"transit": 3, "default": 1},
}


def calculate_points(amount: float, card_tier: str, category: str) -> int:
    """Return Membership Rewards points earned for a transaction."""
    tier_map = _TIER_POINTS.get(card_tier, {"default": 1})
    rate = tier_map.get(category, tier_map.get("default", 1))
    return int(amount * rate)
