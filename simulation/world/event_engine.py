"""
World event engine for VaultSim.

Defines macro-economic and market events that shift agent spending behaviour
across the simulation. Events have:
  - A global economic_modifier (fallback for categories without specific overrides)
  - Per-category modifiers (absolute spend multipliers vs. baseline)
  - Per-persona per-category modifiers (highest specificity — e.g. bonus_season
    hits corporate_warrior harder than average)
  - Immediate agent state changes (financial_stress_delta, churn_risk_delta)

The rule engine calls world_state.get_effective_modifier(category, persona_type)
which resolves the correct modifier from the priority stack:
    persona+category > category > global economic_modifier
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime

log = logging.getLogger("[VAULTSIM] [EVENT_ENGINE]")

# ---------------------------------------------------------------------------
# WorldEvent dataclass
# ---------------------------------------------------------------------------

@dataclass
class WorldEvent:
    """
    A single active macro event affecting the simulation world.

    category_modifiers: absolute spend multipliers for specific categories,
        overriding the global economic_modifier for those categories.
        e.g. recession flights=0.60 means flight spend drops to 60% of baseline.

    persona_category_modifiers: most-specific override — a persona+category pair.
        e.g. bonus_season corporate_warrior flights=1.40.
    """

    event_type: str
    description: str
    economic_modifier: float                              # global fallback multiplier
    duration_days: int
    category_modifiers: dict[str, float] = field(default_factory=dict)
    persona_category_modifiers: dict[str, dict[str, float]] = field(default_factory=dict)
    agent_impact: dict = field(default_factory=dict)     # immediate state deltas
    triggered_at_tick: int = 0
    triggered_at_date: datetime = field(default_factory=datetime.utcnow)
    triggered_by: str = "system"

    def is_active(self, current_tick: int) -> bool:
        """True while this event is within its duration window."""
        elapsed = current_tick - self.triggered_at_tick
        return 0 <= elapsed < self.duration_days

    def days_remaining(self, current_tick: int) -> int:
        return max(0, self.duration_days - (current_tick - self.triggered_at_tick))

    def __repr__(self) -> str:
        return f"<WorldEvent {self.event_type} mod={self.economic_modifier} dur={self.duration_days}d>"


# ---------------------------------------------------------------------------
# Event template library
# ---------------------------------------------------------------------------

# category_modifiers represent the ABSOLUTE spend multiplier vs. baseline for
# that category (already incorporating the macro effect — do not stack with
# economic_modifier for the same category).

WORLD_EVENTS: dict[str, dict] = {
    "recession": {
        "description": "Economic recession begins",
        "economic_modifier": 0.65,          # general categories drop to 65%
        "duration_days": 90,
        "category_modifiers": {
            "flights":       0.60,           # travel -40%
            "hotels":        0.60,           # travel -40%
            "dining":        0.80,           # dining -20%
            "retail":        0.75,
            "entertainment": 0.70,
        },
        "persona_category_modifiers": {},
        "agent_impact": {
            "financial_stress_delta": 0.30,  # agents become stressed
        },
    },
    "boom": {
        "description": "Economic boom — consumer confidence high",
        "economic_modifier": 1.35,
        "duration_days": 60,
        "category_modifiers": {
            "retail":        1.30,           # luxury +30%
            "flights":       1.25,           # travel +25%
            "hotels":        1.25,
            "entertainment": 1.20,
            "dining":        1.15,
        },
        "persona_category_modifiers": {},
        "agent_impact": {
            "financial_stress_delta": -0.15, # agents feel more relaxed
        },
    },
    "holiday_season": {
        "description": "Thanksgiving through New Year",
        "economic_modifier": 1.25,
        "duration_days": 45,
        "category_modifiers": {
            "retail":        1.50,           # retail +50%
            "dining":        1.20,           # dining +20%
            "flights":       1.30,           # flights +30%
            "hotels":        1.15,
            "entertainment": 1.20,
        },
        "persona_category_modifiers": {},
        "agent_impact": {},
    },
    "competitor_launch": {
        "description": "Major competitor launches premium card",
        "economic_modifier": 1.00,          # no macro spend change
        "duration_days": 30,
        "category_modifiers": {},
        "persona_category_modifiers": {},
        "agent_impact": {
            "churn_risk_delta": 0.20,        # applied to platinum + gold holders
            "churn_risk_tiers": ["platinum", "gold"],
        },
    },
    "bonus_season": {
        "description": "Year-end corporate bonuses land",
        "economic_modifier": 1.15,
        "duration_days": 20,
        "category_modifiers": {
            "retail":  1.30,                 # baseline bonus retail lift
            "flights": 1.20,
            "hotels":  1.20,
        },
        "persona_category_modifiers": {
            "corporate_warrior": {
                "retail":  1.60,             # big retail spike +60%
                "flights": 1.40,             # travel bookings +40%
                "hotels":  1.40,
                "dining":  1.25,
            },
            "luxury_spender": {
                "retail":  1.60,
                "flights": 1.40,
                "hotels":  1.40,
                "dining":  1.30,
            },
        },
        "agent_impact": {},
    },
    "travel_surge": {
        "description": "Post-restriction travel surge",
        "economic_modifier": 1.20,
        "duration_days": 45,
        "category_modifiers": {
            "flights": 1.40,                 # broad travel lift
            "hotels":  1.40,
        },
        "persona_category_modifiers": {
            "globe_trotter": {
                "flights": 1.70,             # +70% for heavy travellers
                "hotels":  1.70,
            },
            "corporate_warrior": {
                "flights": 1.70,
                "hotels":  1.70,
            },
        },
        "agent_impact": {},
    },
}


# ---------------------------------------------------------------------------
# Life event library
# ---------------------------------------------------------------------------

LIFE_EVENTS: dict[str, str] = {
    "job_loss":           "financial_stress = 0.9, income drops 80%, travel cancelled",
    "promotion":          "income increases 20%, luxury spend +30%",
    "new_baby":           "retail +40%, dining -20%, travel -60%",
    "home_purchase":      "large retail spike, then reduced discretionary spend for 3 months",
    "divorce":            "financial_stress += 0.4, two separate spend profiles emerge",
    "retirement":         "income changes to fixed, spend pattern shifts to retiree persona",
    "vacation_booked":    "flight + hotel spike incoming, dining + entertainment at destination",
    "medical_emergency":  "financial_stress = 0.95, all discretionary spend halted",
}

# Daily probability of each life event occurring spontaneously (tiny — most agents stable).
LIFE_EVENT_DAILY_PROB: dict[str, float] = {
    "vacation_booked":   0.003,
    "promotion":         0.001,
    "job_loss":          0.0005,
    "new_baby":          0.0003,
    "home_purchase":     0.0003,
    "divorce":           0.0002,
    "medical_emergency": 0.0002,
    "retirement":        0.0001,
}


# ---------------------------------------------------------------------------
# Factory + helpers
# ---------------------------------------------------------------------------

def create_event(
    event_type: str,
    triggered_at_tick: int,
    triggered_at_date: datetime,
    triggered_by: str = "system",
) -> WorldEvent:
    """Instantiate a WorldEvent from the template library."""
    if event_type not in WORLD_EVENTS:
        raise ValueError(f"Unknown event type '{event_type}'. Valid: {list(WORLD_EVENTS)}")
    template = WORLD_EVENTS[event_type]
    return WorldEvent(
        event_type=event_type,
        description=template["description"],
        economic_modifier=template["economic_modifier"],
        duration_days=template["duration_days"],
        category_modifiers=dict(template.get("category_modifiers", {})),
        persona_category_modifiers=dict(template.get("persona_category_modifiers", {})),
        agent_impact=dict(template.get("agent_impact", {})),
        triggered_at_tick=triggered_at_tick,
        triggered_at_date=triggered_at_date,
        triggered_by=triggered_by,
    )


def apply_event_to_agents(event: WorldEvent, agents: list) -> None:
    """
    Apply immediate agent state changes when an event fires.

    Called once per event trigger (not every tick). Modifies agent.financial_stress
    and other attributes in-place based on the event's agent_impact spec.
    """
    impact = event.agent_impact
    stress_delta = impact.get("financial_stress_delta", 0.0)
    churn_delta = impact.get("churn_risk_delta", 0.0)
    churn_tiers = impact.get("churn_risk_tiers", [])

    affected = 0
    for agent in agents:
        if stress_delta != 0.0:
            agent.financial_stress = round(
                max(0.0, min(1.0, agent.financial_stress + stress_delta)), 2
            )
            affected += 1

        if churn_delta != 0.0 and agent.card_tier in churn_tiers:
            # Store churn risk as an attribute (initialised lazily).
            current = getattr(agent, "churn_risk", 0.0)
            agent.churn_risk = round(min(1.0, current + churn_delta), 2)

    if affected > 0 or churn_delta != 0.0:
        log.info(
            "Event '%s' applied to %d agents (stress_delta=%.2f, churn_delta=%.2f tiers=%s)",
            event.event_type, len(agents), stress_delta, churn_delta, churn_tiers,
        )
