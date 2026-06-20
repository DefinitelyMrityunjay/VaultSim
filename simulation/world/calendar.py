"""
Seasonal calendar for VaultSim.

Maps dates to seasons and computes per-category seasonal spend modifiers.
Holiday periods drive significant retail and travel uplift; summer boosts travel.
"""

from datetime import datetime

# Seasonal base modifiers per category (multiplicative).
# 1.0 = no change from baseline.
_SEASONAL_MODIFIERS: dict[str, dict[str, float]] = {
    "spring": {
        "flights": 1.10, "hotels": 1.10, "dining": 1.05, "groceries": 1.00,
        "retail": 1.05, "entertainment": 1.05, "fuel": 1.00, "transit": 1.00,
    },
    "summer": {
        "flights": 1.35, "hotels": 1.40, "dining": 1.10, "groceries": 1.05,
        "retail": 1.10, "entertainment": 1.15, "fuel": 1.05, "transit": 0.95,
    },
    "fall": {
        "flights": 1.05, "hotels": 1.00, "dining": 1.05, "groceries": 1.05,
        "retail": 1.15, "entertainment": 1.10, "fuel": 1.00, "transit": 1.05,
    },
    "winter": {
        "flights": 1.20, "hotels": 1.15, "dining": 1.05, "groceries": 1.10,
        "retail": 1.40, "entertainment": 1.20, "fuel": 1.05, "transit": 1.00,
    },
}

# Holiday period (Thanksgiving through New Year) adds further uplift.
_HOLIDAY_EXTRA: dict[str, float] = {
    "retail": 0.15, "dining": 0.10, "flights": 0.10, "entertainment": 0.10,
    "hotels": 0.05, "groceries": 0.08, "fuel": 0.00, "transit": 0.00,
}


def get_season(date: datetime) -> str:
    """Return the meteorological season for a given date."""
    month = date.month
    if month in (3, 4, 5):
        return "spring"
    elif month in (6, 7, 8):
        return "summer"
    elif month in (9, 10, 11):
        return "fall"
    return "winter"


def is_holiday_period(date: datetime) -> bool:
    """True for Thanksgiving week through New Year's Day."""
    return (
        (date.month == 11 and date.day >= 22)
        or date.month == 12
        or (date.month == 1 and date.day == 1)
    )


def get_seasonal_modifier(date: datetime, category: str) -> float:
    """
    Return the combined seasonal + holiday spend multiplier for a category.

    Holiday uplift stacks additively on top of the seasonal modifier so that
    December retail comes out at 1.40 + 0.15 = 1.55× baseline.
    """
    season = get_season(date)
    base = _SEASONAL_MODIFIERS[season].get(category, 1.0)
    if is_holiday_period(date):
        base += _HOLIDAY_EXTRA.get(category, 0.0)
    return base
