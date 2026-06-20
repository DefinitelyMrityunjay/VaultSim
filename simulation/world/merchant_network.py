"""
Merchant network for VaultSim — Indian market edition.

Provides category-to-merchant mapping inspired by real Merchant Category Codes
(MCCs). Used by the rule engine and LLM engine to assign realistic merchant
names to each transaction.
"""

import random

MERCHANT_CATEGORIES: dict[str, list[str]] = {
    "flights":       ["IndiGo", "Air India", "SpiceJet", "Vistara", "AirAsia India", "Akasa Air"],
    "hotels":        ["Taj Hotels", "Oberoi Hotels", "ITC Hotels", "Leela Palace", "OYO", "Lemon Tree"],
    "dining":        ["Barbeque Nation", "Haldiram's", "Zomato Dining", "McDonald's India", "Cafe Coffee Day", "Social"],
    "groceries":     ["DMart", "Reliance Fresh", "Big Bazaar", "Zepto", "Blinkit", "Nature's Basket"],
    "retail":        ["Flipkart", "Amazon India", "Myntra", "Croma", "Reliance Digital", "Nykaa"],
    "entertainment": ["Hotstar", "Netflix India", "PVR Cinemas", "BookMyShow", "Spotify", "Amazon Prime"],
    "fuel":          ["Indian Oil", "BPCL", "HPCL", "Shell India", "Reliance Petroleum", "Essar Oil"],
    "transit":       ["Ola", "Uber India", "Delhi Metro", "Mumbai Metro", "IRCTC", "Rapido"],
}

# Merchant-level premium multipliers — some merchants skew higher within a category.
MERCHANT_PREMIUM: dict[str, float] = {
    "Taj Hotels": 1.9, "Oberoi Hotels": 1.8, "Leela Palace": 1.7,
    "Vistara": 1.4, "Air India": 1.2,
    "Barbeque Nation": 1.3, "Social": 1.2,
    "Nature's Basket": 1.3, "Nykaa": 1.1,
    "PVR Cinemas": 1.2, "Hotstar": 0.8,
    "OYO": 0.7, "Rapido": 0.6,
    "SpiceJet": 0.8, "Zepto": 0.9,
}

INDIAN_CITIES: list[str] = [
    "Mumbai, MH", "Delhi, DL", "Bengaluru, KA", "Hyderabad, TS",
    "Chennai, TN", "Kolkata, WB", "Pune, MH", "Ahmedabad, GJ",
    "Jaipur, RJ", "Surat, GJ", "Lucknow, UP", "Kanpur, UP",
    "Nagpur, MH", "Indore, MP", "Thane, MH", "Bhopal, MP",
    "Visakhapatnam, AP", "Vadodara, GJ", "Patna, BR", "Ludhiana, PB",
    "Agra, UP", "Nashik, MH", "Kochi, KL", "Coimbatore, TN",
    "Guwahati, AS", "Noida, UP", "Gurugram, HR", "Chandigarh, CH",
]


def get_random_merchant(category: str) -> str:
    """Return a random merchant name for the given spending category."""
    merchants = MERCHANT_CATEGORIES.get(category, ["Generic Merchant"])
    return random.choice(merchants)


def get_merchant_premium(merchant: str) -> float:
    """Return the spend premium multiplier for a specific merchant (default 1.0)."""
    return MERCHANT_PREMIUM.get(merchant, 1.0)


def get_random_city() -> str:
    """Return a random Indian city for agent location assignment."""
    return random.choice(INDIAN_CITIES)
