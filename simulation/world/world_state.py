"""
World state for VaultSim.

Holds the current macro-economic conditions observed by all agents on each tick.
Phase 2 expands this to track active WorldEvent objects and expose a
get_effective_modifier() method that the rule engine uses instead of a bare
economic_modifier float.

Modifier priority (highest wins per category):
    persona + category  >  category  >  global economic_modifier
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING

from simulation.world.calendar import get_season, is_holiday_period

if TYPE_CHECKING:
    from simulation.world.event_engine import WorldEvent


@dataclass
class WorldState:
    """Snapshot of macro-economic and calendar conditions at a simulation tick."""

    current_date: datetime
    economic_condition: str = "stable"       # boom / stable / slowdown / recession
    economic_modifier: float = 1.0           # base modifier when no events are active
    inflation_rate: float = 0.03
    active_world_events: list["WorldEvent"] = field(default_factory=list)
    competitor_threat: float = 0.0           # 0–1; raised by competitor_launch event

    # ------------------------------------------------------------------
    # Computed properties
    # ------------------------------------------------------------------

    @property
    def season(self) -> str:
        return get_season(self.current_date)

    @property
    def is_holiday_period(self) -> bool:
        return is_holiday_period(self.current_date)

    @property
    def active_events(self) -> list[str]:
        """Names of currently active world events (used in transaction logs)."""
        return [e.event_type for e in self.active_world_events]

    # ------------------------------------------------------------------
    # Modifier resolution
    # ------------------------------------------------------------------

    def get_effective_modifier(self, category: str, persona_type: str = "") -> float:
        """
        Resolve the combined spend modifier for a category + persona combination.

        For each active event the priority stack is applied:
          1. persona+category override (most specific)
          2. category override
          3. event's global economic_modifier (fallback)

        Multiple simultaneous events multiply together, so a recession and
        a holiday_season running at the same time compound their effects.

        Returns:
            Float multiplier to apply to the base spend calculation.
            1.0 means no change from baseline.
        """
        if not self.active_world_events:
            return self.economic_modifier

        result = 1.0
        for event in self.active_world_events:
            persona_cats = event.persona_category_modifiers.get(persona_type, {})
            if category in persona_cats:
                result *= persona_cats[category]
            elif category in event.category_modifiers:
                result *= event.category_modifiers[category]
            else:
                result *= event.economic_modifier

        return result

    # ------------------------------------------------------------------
    # Serialisation
    # ------------------------------------------------------------------

    def to_description(self) -> str:
        """Human-readable summary used in LLM prompts (Phase 3)."""
        events_str = ", ".join(self.active_events) or "none"
        return (
            f"Economy: {self.economic_condition} (modifier {self.economic_modifier:.2f}), "
            f"Season: {self.season}, "
            f"Holiday period: {self.is_holiday_period}, "
            f"Active events: {events_str}"
        )
