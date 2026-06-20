"""
Persona library for VaultSim agents.

Defines 10 archetype templates the agent factory uses to generate a diverse
cardholder population. Each persona has income ranges, spending weights, and
the categories that warrant LLM-level reasoning (Phase 3).
"""

PERSONAS: dict[str, dict] = {
    "globe_trotter": {
        "description": "Frequent business and leisure traveller, maximises travel rewards",
        "card_tiers": ["platinum", "gold"],
        "income_range": (1_500_000, 3_500_000),
        "spending_weights": {
            "flights": 0.28, "hotels": 0.18, "dining": 0.15,
            "transit": 0.08, "retail": 0.12, "groceries": 0.08,
            "entertainment": 0.06, "fuel": 0.05,
        },
        "rewards_awareness": (0.75, 0.99),
        "llm_trigger_categories": ["flights", "hotels"],
    },
    "urban_foodie": {
        "description": "City dweller, heavy dining and entertainment spender",
        "card_tiers": ["gold", "green"],
        "income_range": (500_000, 1_500_000),
        "spending_weights": {
            "dining": 0.32, "entertainment": 0.18, "groceries": 0.15,
            "retail": 0.14, "transit": 0.10, "flights": 0.06,
            "hotels": 0.03, "fuel": 0.02,
        },
        "rewards_awareness": (0.50, 0.85),
        "llm_trigger_categories": ["dining"],
    },
    "suburban_family": {
        "description": "Family-focused spender, groceries, fuel, children-related",
        "card_tiers": ["gold", "green"],
        "income_range": (600_000, 1_800_000),
        "spending_weights": {
            "groceries": 0.28, "fuel": 0.15, "retail": 0.20,
            "dining": 0.12, "entertainment": 0.10, "flights": 0.08,
            "hotels": 0.05, "transit": 0.02,
        },
        "rewards_awareness": (0.30, 0.65),
        "llm_trigger_categories": ["retail"],
    },
    "corporate_warrior": {
        "description": "Business card holder, client dinners, flights, hotels, business services",
        "card_tiers": ["business", "platinum"],
        "income_range": (1_800_000, 6_000_000),
        "spending_weights": {
            "dining": 0.22, "flights": 0.25, "hotels": 0.18,
            "retail": 0.10, "transit": 0.10, "groceries": 0.06,
            "entertainment": 0.05, "fuel": 0.04,
        },
        "rewards_awareness": (0.60, 0.90),
        "llm_trigger_categories": ["flights", "dining"],
    },
    "young_professional": {
        "description": "Early career, building credit, moderate spender across categories",
        "card_tiers": ["green", "gold"],
        "income_range": (350_000, 900_000),
        "spending_weights": {
            "dining": 0.22, "groceries": 0.18, "entertainment": 0.16,
            "retail": 0.18, "transit": 0.12, "fuel": 0.08,
            "flights": 0.04, "hotels": 0.02,
        },
        "rewards_awareness": (0.40, 0.70),
        "llm_trigger_categories": ["retail"],
    },
    "luxury_spender": {
        "description": "Ultra-high income, premium everything, concierge services, luxury retail",
        "card_tiers": ["platinum"],
        "income_range": (5_000_000, 20_000_000),
        "spending_weights": {
            "retail": 0.25, "dining": 0.20, "flights": 0.20,
            "hotels": 0.15, "entertainment": 0.10, "groceries": 0.05,
            "transit": 0.03, "fuel": 0.02,
        },
        "rewards_awareness": (0.50, 0.80),
        "llm_trigger_categories": ["retail", "flights", "hotels"],
    },
    "budget_conscious": {
        "description": "Value-focused, uses card primarily for cashback on essentials",
        "card_tiers": ["green"],
        "income_range": (240_000, 500_000),
        "spending_weights": {
            "groceries": 0.35, "fuel": 0.20, "retail": 0.18,
            "dining": 0.12, "transit": 0.08, "entertainment": 0.05,
            "flights": 0.01, "hotels": 0.01,
        },
        "rewards_awareness": (0.55, 0.85),
        "llm_trigger_categories": [],
    },
    "remote_worker": {
        "description": "Works from home, heavy on subscriptions, home office, occasional travel",
        "card_tiers": ["gold", "green"],
        "income_range": (800_000, 2_500_000),
        "spending_weights": {
            "retail": 0.24, "groceries": 0.20, "dining": 0.16,
            "entertainment": 0.14, "flights": 0.10, "hotels": 0.08,
            "fuel": 0.05, "transit": 0.03,
        },
        "rewards_awareness": (0.45, 0.75),
        "llm_trigger_categories": ["flights"],
    },
    "retiree": {
        "description": "Fixed income, regular predictable spend, occasional leisure travel",
        "card_tiers": ["gold", "green"],
        "income_range": (300_000, 800_000),
        "spending_weights": {
            "groceries": 0.30, "dining": 0.18, "retail": 0.16,
            "fuel": 0.12, "entertainment": 0.10, "hotels": 0.08,
            "flights": 0.04, "transit": 0.02,
        },
        "rewards_awareness": (0.25, 0.55),
        "llm_trigger_categories": ["hotels"],
    },
    "side_hustler": {
        "description": "Gig economy worker, variable income, mixes personal and business spend",
        "card_tiers": ["business", "green"],
        "income_range": (250_000, 1_000_000),
        "spending_weights": {
            "fuel": 0.22, "dining": 0.18, "retail": 0.18,
            "groceries": 0.15, "transit": 0.12, "entertainment": 0.08,
            "flights": 0.04, "hotels": 0.03,
        },
        "rewards_awareness": (0.35, 0.65),
        "llm_trigger_categories": ["fuel"],
    },
}
