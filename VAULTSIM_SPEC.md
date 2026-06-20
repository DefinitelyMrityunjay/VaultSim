# VaultSim — Claude Code Build Specification
> AI Agent-Based Credit Card Ecosystem Simulation
> Target Company: American Express | Role: Data Analyst
> Version: 1.0 | Status: Ready to Build

---

## IMPORTANT: HOW TO USE THIS FILE

You are Claude Code. Your job is to build VaultSim end-to-end based on this specification.

**Build rules:**
- Build phase by phase in the order listed. Do not skip ahead.
- After each phase, confirm what was built and what the next phase will do.
- Ask for clarification only if a decision would significantly change the architecture.
- Prefer working code over perfect code. We can refine later.
- Every file you create should have a comment at the top explaining what it does and why.
- Use Python wherever possible. The user knows Python well.

---

## PROJECT OVERVIEW

VaultSim is a multi-agent AI simulation of a living credit card ecosystem. 200–300 AI-powered cardholder agents make spending decisions, react to world events, and generate a continuous stream of transactions that flow into a real-time live dashboard.

This is a portfolio project targeting American Express. It must feel like a production system, not a student project. Every architectural decision has a documented reason.

### What It Does
1. Simulates 200–300 cardholder personas (agents) living their financial lives
2. Agents make spending decisions — routine ones via rules, meaningful ones via LLM
3. Transactions stream through Kafka in real time
4. A live React dashboard shows the ecosystem breathing — transactions, spend heatmaps, agent personas, cohort metrics
5. A scenario control panel lets the user trigger world events (recession, bonus season, competitor launch) and watch agent behavior shift live
6. Jupyter notebooks provide post-simulation business analysis

### The Two Core Constraints (drive all architecture decisions)
1. **Real-time live dashboard** — transactions must appear on the dashboard the moment they are generated. No polling. No batch refresh.
2. **Hybrid LLM** — Groq free tier (~500 req/min). Rules handle 90% of routine decisions. LLM handles 10% of meaningful decisions. This is identical to how production AI triage works at companies like Amex.

---

## TECH STACK

| Layer | Tool | Why (do not change without good reason) |
|---|---|---|
| Agent Engine | Python OOP classes | Agents are Python objects. No new framework needed. |
| LLM Core | Groq API (Llama 3.1 70B) | Free tier, sub-second latency, 500 req/min |
| Agent Orchestration | LangChain (Python) | Clean LLM chain management, prompt templating |
| Decision Logic | Hybrid: Rules + LLM | Rate limit management + production-realistic architecture |
| Event Streaming | Apache Kafka | Decouples simulation from dashboard. Real-time push, not polling. |
| Database | TimescaleDB (PostgreSQL extension) | Time-series optimised. Handles continuous high-volume transaction writes. |
| Backend API | FastAPI (Python) | Native async WebSocket support. Serves live events to dashboard. |
| Dashboard | React + Recharts + TailwindCSS | WebSocket live updates. Only changed components re-render. |
| Analysis | Pandas + Seaborn + Jupyter | User's strongest area. Post-simulation business insight layer. |
| Orchestration | Docker Compose | One command starts all services. Reproducible environment. |

---

## PROJECT STRUCTURE

Build this exact folder structure:

```
vaultsim/
├── docker-compose.yml
├── .env.example
├── README.md
│
├── simulation/
│   ├── __init__.py
│   ├── main.py                  # Simulation runner — entry point
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── base_agent.py        # Base Agent class
│   │   ├── personas.py          # 10 persona definitions
│   │   └── agent_factory.py     # Creates agent population
│   ├── decisions/
│   │   ├── __init__.py
│   │   ├── router.py            # Routes decisions: rule vs LLM
│   │   ├── rule_engine.py       # Rule-based spend logic
│   │   └── llm_engine.py        # Groq/LangChain LLM decisions
│   ├── world/
│   │   ├── __init__.py
│   │   ├── world_state.py       # Current world conditions
│   │   ├── event_engine.py      # World event triggers
│   │   ├── merchant_network.py  # Merchant categories and names
│   │   └── calendar.py          # Seasonal patterns
│   └── kafka/
│       ├── __init__.py
│       └── producer.py          # Kafka transaction producer
│
├── pipeline/
│   ├── __init__.py
│   ├── consumer_db.py           # Kafka → TimescaleDB consumer
│   └── consumer_api.py          # Kafka → FastAPI queue consumer
│
├── api/
│   ├── __init__.py
│   ├── main.py                  # FastAPI app entry point
│   ├── websocket.py             # WebSocket manager
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── simulation.py        # Start/pause/speed control
│   │   ├── world_events.py      # Trigger world events
│   │   └── agents.py            # Agent state queries
│   └── db/
│       ├── __init__.py
│       └── timescale.py         # DB connection and queries
│
├── dashboard/
│   ├── package.json
│   ├── tailwind.config.js
│   └── src/
│       ├── App.jsx
│       ├── index.css
│       ├── components/
│       │   ├── LiveFeed.jsx         # Real-time transaction feed
│       │   ├── SpendHeatmap.jsx     # Category spend heatmap
│       │   ├── AgentCard.jsx        # Individual agent persona card
│       │   ├── CohortMetrics.jsx    # Segment-level analytics panel
│       │   ├── ScenarioPanel.jsx    # World event trigger controls
│       │   └── SimulationControls.jsx # Start/pause/speed
│       └── hooks/
│           └── useWebSocket.js      # WebSocket connection hook
│
├── notebooks/
│   ├── 01_rewards_roi_analysis.ipynb
│   ├── 02_churn_signal_detection.ipynb
│   ├── 03_segment_profitability.ipynb
│   ├── 04_upgrade_candidates.ipynb
│   └── 05_scenario_comparison.ipynb
│
└── requirements.txt
```

---

## PHASE 1 — FOUNDATION (Build First)

### Goal
Agents can simulate a full day of spending and write transactions to a CSV file. No Kafka, no database, no dashboard yet. Just clean, working Python.

### 1.1 Agent Base Class (`simulation/agents/base_agent.py`)

Each agent must have these attributes:
```python
class Agent:
    agent_id: str           # UUID
    name: str               # Human name
    age: int
    income_bracket: str     # "low", "medium", "high", "ultra_high"
    annual_income: float    # Actual dollar amount
    card_tier: str          # "green", "gold", "platinum", "business"
    persona_type: str       # See personas below
    spending_personality: dict  # Category weights
    rewards_awareness: float    # 0.0 to 1.0
    financial_stress: float     # 0.0 to 1.0
    points_balance: int
    current_month_spend: float
    life_events: list       # Active life events affecting behavior
    location: str           # US city
    created_at: datetime
```

Agent must have these methods:
```python
def get_daily_decisions(self, world_state, tick) -> list[Decision]
def apply_life_event(self, event: str)
def get_context_string(self) -> str  # For LLM prompts
def to_dict(self) -> dict            # For serialization
```

### 1.2 Persona Library (`simulation/agents/personas.py`)

Define exactly these 10 personas. Each persona is a template that the agent factory uses to create agents with variation:

```python
PERSONAS = {
    "globe_trotter": {
        "description": "Frequent business and leisure traveller, maximises travel rewards",
        "card_tiers": ["platinum", "gold"],
        "income_range": (95000, 250000),
        "spending_weights": {
            "flights": 0.28, "hotels": 0.18, "dining": 0.15,
            "transit": 0.08, "retail": 0.12, "groceries": 0.08,
            "entertainment": 0.06, "fuel": 0.05
        },
        "rewards_awareness": (0.75, 0.99),
        "llm_trigger_categories": ["flights", "hotels"],  # These always go to LLM
    },
    "urban_foodie": {
        "description": "City dweller, heavy dining and entertainment spender",
        "card_tiers": ["gold", "green"],
        "income_range": (55000, 130000),
        "spending_weights": {
            "dining": 0.32, "entertainment": 0.18, "groceries": 0.15,
            "retail": 0.14, "transit": 0.10, "flights": 0.06,
            "hotels": 0.03, "fuel": 0.02
        },
        "rewards_awareness": (0.50, 0.85),
        "llm_trigger_categories": ["dining"],
    },
    "suburban_family": {
        "description": "Family-focused spender, groceries, fuel, children-related",
        "card_tiers": ["gold", "green"],
        "income_range": (60000, 120000),
        "spending_weights": {
            "groceries": 0.28, "fuel": 0.15, "retail": 0.20,
            "dining": 0.12, "entertainment": 0.10, "flights": 0.08,
            "hotels": 0.05, "transit": 0.02
        },
        "rewards_awareness": (0.30, 0.65),
        "llm_trigger_categories": ["retail"],
    },
    "corporate_warrior": {
        "description": "Business card holder, client dinners, flights, hotels, business services",
        "card_tiers": ["business", "platinum"],
        "income_range": (120000, 400000),
        "spending_weights": {
            "dining": 0.22, "flights": 0.25, "hotels": 0.18,
            "retail": 0.10, "transit": 0.10, "groceries": 0.06,
            "entertainment": 0.05, "fuel": 0.04
        },
        "rewards_awareness": (0.60, 0.90),
        "llm_trigger_categories": ["flights", "dining"],
    },
    "young_professional": {
        "description": "Early career, building credit, moderate spender across categories",
        "card_tiers": ["green", "gold"],
        "income_range": (38000, 75000),
        "spending_weights": {
            "dining": 0.22, "groceries": 0.18, "entertainment": 0.16,
            "retail": 0.18, "transit": 0.12, "fuel": 0.08,
            "flights": 0.04, "hotels": 0.02
        },
        "rewards_awareness": (0.40, 0.70),
        "llm_trigger_categories": ["retail"],
    },
    "luxury_spender": {
        "description": "Ultra-high income, premium everything, concierge services, luxury retail",
        "card_tiers": ["platinum"],
        "income_range": (300000, 1000000),
        "spending_weights": {
            "retail": 0.25, "dining": 0.20, "flights": 0.20,
            "hotels": 0.15, "entertainment": 0.10, "groceries": 0.05,
            "transit": 0.03, "fuel": 0.02
        },
        "rewards_awareness": (0.50, 0.80),
        "llm_trigger_categories": ["retail", "flights", "hotels"],
    },
    "budget_conscious": {
        "description": "Value-focused, uses card primarily for cashback on essentials",
        "card_tiers": ["green"],
        "income_range": (28000, 58000),
        "spending_weights": {
            "groceries": 0.35, "fuel": 0.20, "retail": 0.18,
            "dining": 0.12, "transit": 0.08, "entertainment": 0.05,
            "flights": 0.01, "hotels": 0.01
        },
        "rewards_awareness": (0.55, 0.85),
        "llm_trigger_categories": [],
    },
    "remote_worker": {
        "description": "Works from home, heavy on subscriptions, home office, occasional travel",
        "card_tiers": ["gold", "green"],
        "income_range": (70000, 160000),
        "spending_weights": {
            "retail": 0.24, "groceries": 0.20, "dining": 0.16,
            "entertainment": 0.14, "flights": 0.10, "hotels": 0.08,
            "fuel": 0.05, "transit": 0.03
        },
        "rewards_awareness": (0.45, 0.75),
        "llm_trigger_categories": ["flights"],
    },
    "retiree": {
        "description": "Fixed income, regular predictable spend, occasional leisure travel",
        "card_tiers": ["gold", "green"],
        "income_range": (40000, 90000),
        "spending_weights": {
            "groceries": 0.30, "dining": 0.18, "retail": 0.16,
            "fuel": 0.12, "entertainment": 0.10, "hotels": 0.08,
            "flights": 0.04, "transit": 0.02
        },
        "rewards_awareness": (0.25, 0.55),
        "llm_trigger_categories": ["hotels"],
    },
    "side_hustler": {
        "description": "Gig economy worker, variable income, mixes personal and business spend",
        "card_tiers": ["business", "green"],
        "income_range": (32000, 85000),
        "spending_weights": {
            "fuel": 0.22, "dining": 0.18, "retail": 0.18,
            "groceries": 0.15, "transit": 0.12, "entertainment": 0.08,
            "flights": 0.04, "hotels": 0.03
        },
        "rewards_awareness": (0.35, 0.65),
        "llm_trigger_categories": ["fuel"],
    }
}
```

### 1.3 Agent Factory (`simulation/agents/agent_factory.py`)

```python
def create_population(n: int = 250) -> list[Agent]:
    """
    Creates a diverse population of agents.
    Distribution should roughly mirror Amex's real card tier distribution:
    - Green: 30%
    - Gold: 35%
    - Platinum: 25%
    - Business: 10%
    Each persona gets random variation within its defined ranges.
    """
```

### 1.4 Merchant Network (`simulation/world/merchant_network.py`)

Categories must use real MCC (Merchant Category Code) inspired naming:
```python
MERCHANT_CATEGORIES = {
    "flights": ["Delta Airlines", "United Airlines", "American Airlines", "Emirates", "British Airways", "Southwest"],
    "hotels": ["Marriott", "Hilton", "Four Seasons", "Hyatt", "IHG", "Airbnb"],
    "dining": ["Local Restaurant", "Starbucks", "Fine Dining", "Fast Casual", "Bar & Grill", "Sushi Bar"],
    "groceries": ["Whole Foods", "Trader Joe's", "Walmart Grocery", "Kroger", "Costco", "Safeway"],
    "retail": ["Amazon", "Apple Store", "Nordstrom", "Target", "Best Buy", "Nike"],
    "entertainment": ["Netflix", "Spotify", "AMC Theaters", "Ticketmaster", "Steam", "Broadway"],
    "fuel": ["Shell", "BP", "Chevron", "ExxonMobil", "Mobil", "Circle K"],
    "transit": ["Uber", "Lyft", "NYC MTA", "Chicago CTA", "BART", "Amtrak"],
}
```

### 1.5 Rule Engine (`simulation/decisions/rule_engine.py`)

Spend amount calculation for rule-based decisions:
```python
def calculate_spend(agent: Agent, category: str, merchant: str, world_state: WorldState) -> float:
    """
    Base spend = (annual_income / 365) * category_weight * daily_variance
    Modified by:
    - financial_stress: multiplier 0.5–1.0
    - world_state.economic_modifier: multiplier 0.7–1.3
    - seasonal_modifier from calendar
    - life_event_modifier: e.g. job_loss = 0.4 multiplier
    Always returns a realistic amount for the category (e.g. flights: $200–$1800, coffee: $4–$8)
    """
```

### 1.6 Phase 1 Output

At the end of Phase 1, running `python simulation/main.py --mode batch --days 30 --agents 50` should:
- Create 50 agents
- Simulate 30 days
- Write all transactions to `output/transactions.csv`
- Print a summary: total transactions, spend by category, spend by card tier
- No LLM calls yet — pure rule-based

**Phase 1 is complete when this command works and produces a sensible CSV.**

---

## PHASE 2 — WORLD ENGINE

### Goal
The world has state. World events change agent behavior. Seasonal patterns affect spend.

### 2.1 World State (`simulation/world/world_state.py`)

```python
@dataclass
class WorldState:
    current_date: datetime
    economic_condition: str      # "boom", "stable", "slowdown", "recession"
    economic_modifier: float     # 0.6 (recession) to 1.4 (boom)
    inflation_rate: float        # affects spend amounts
    active_events: list[WorldEvent]
    season: str                  # "spring", "summer", "fall", "winter"
    is_holiday_period: bool
    competitor_threat: float     # 0.0 to 1.0, affects churn probability
```

### 2.2 World Events (`simulation/world/event_engine.py`)

Implement these triggerable events:

```python
WORLD_EVENTS = {
    "recession": {
        "description": "Economic recession begins",
        "economic_modifier": 0.65,
        "duration_days": 90,
        "affects": ["all"],
        "agent_impact": "financial_stress += 0.3, travel spend -40%, dining spend -20%"
    },
    "boom": {
        "description": "Economic boom — consumer confidence high",
        "economic_modifier": 1.35,
        "duration_days": 60,
        "affects": ["all"],
        "agent_impact": "luxury spend +30%, travel +25%"
    },
    "holiday_season": {
        "description": "Thanksgiving through New Year",
        "economic_modifier": 1.25,
        "duration_days": 45,
        "affects": ["retail", "dining", "flights"],
        "agent_impact": "retail +50%, dining +20%, flights +30%"
    },
    "competitor_launch": {
        "description": "Major competitor launches premium card",
        "economic_modifier": 1.0,
        "duration_days": 30,
        "affects": ["platinum", "gold"],
        "agent_impact": "churn_risk += 0.2 for affected tiers"
    },
    "bonus_season": {
        "description": "Year-end corporate bonuses land",
        "economic_modifier": 1.15,
        "duration_days": 20,
        "affects": ["corporate_warrior", "luxury_spender"],
        "agent_impact": "large retail purchases +60%, travel bookings +40%"
    },
    "travel_surge": {
        "description": "Post-restriction travel surge",
        "economic_modifier": 1.2,
        "duration_days": 45,
        "affects": ["flights", "hotels"],
        "agent_impact": "travel spend +70% for globe_trotter and corporate_warrior"
    },
}
```

### 2.3 Life Event Engine

Individual agents can experience life events:
```python
LIFE_EVENTS = {
    "job_loss": "financial_stress = 0.9, income drops 80%, travel cancelled",
    "promotion": "income increases 20%, luxury spend +30%",
    "new_baby": "retail +40%, dining -20%, travel -60%",
    "home_purchase": "large retail spike, then reduced discretionary spend for 3 months",
    "divorce": "financial_stress += 0.4, two separate spend profiles emerge",
    "retirement": "income changes to fixed, spend pattern shifts to retiree persona",
    "vacation_booked": "flight + hotel spike incoming, dining + entertainment at destination",
    "medical_emergency": "financial_stress = 0.95, all discretionary spend halted",
}
```

**Phase 2 is complete when:** triggering `recession` as a world event demonstrably reduces travel and dining spend across the next 30 simulated days. Show this with a before/after CSV comparison.

---

## PHASE 3 — LLM INTEGRATION

### Goal
Groq + LangChain powers meaningful agent decisions. Every LLM decision is logged with its reasoning.

### 3.1 Environment Setup

Required in `.env`:
```
GROQ_API_KEY=your_key_here
GROQ_MODEL=llama-3.1-70b-versatile
LLM_RATE_LIMIT_PER_MINUTE=450
```

### 3.2 Decision Router (`simulation/decisions/router.py`)

```python
def route_decision(agent: Agent, category: str, amount: float, world_state: WorldState) -> DecisionType:
    """
    Returns DecisionType.LLM or DecisionType.RULE
    
    Routes to LLM if ANY of these are true:
    1. category is in agent.persona.llm_trigger_categories
    2. amount > agent.annual_income * 0.02  (significant purchase)
    3. agent has active life events
    4. world_state has active events AND agent.rewards_awareness > 0.7
    5. random roll < 0.05 (5% random LLM sampling for variety)
    
    Rate limit protection: if LLM calls in last minute >= LLM_RATE_LIMIT_PER_MINUTE,
    fall back to RULE regardless of above conditions.
    """
```

### 3.3 LLM Engine (`simulation/decisions/llm_engine.py`)

```python
DECISION_PROMPT = """
You are {agent_name}, {agent_age} years old, a {persona_description}.
You hold an American Express {card_tier} card.
Annual income: ${annual_income:,}
Current financial stress level: {stress_level} (0=relaxed, 1=highly stressed)
Rewards points balance: {points_balance:,}
Rewards awareness: {rewards_awareness} (0=ignores points, 1=optimises everything)
Spending this month so far: ${month_spend:,.2f}

Active life events: {life_events}
World conditions: {world_conditions}

You are about to make a decision about: {decision_context}
Category: {category}
Estimated spend: ${estimated_amount:.2f}

Consider your personality, current financial situation, and world conditions.
Respond ONLY with valid JSON — no explanation outside the JSON:

{{
  "proceed": true/false,
  "final_amount": <float>,
  "merchant_preference": "<specific merchant name>",
  "reasoning": "<1-2 sentences explaining your decision in first person>",
  "emotional_state": "<one word: excited/content/anxious/reluctant/impulsive/calculated>",
  "points_consideration": "<did points influence this decision? one sentence>"
}}
"""
```

### 3.4 LLM Decision Logger

Every LLM decision must be logged to `output/llm_decisions.jsonl`:
```json
{
  "timestamp": "2024-01-15T14:23:11",
  "agent_id": "uuid",
  "agent_name": "Marcus Chen",
  "persona": "corporate_warrior",
  "card_tier": "platinum",
  "category": "flights",
  "rule_estimated_amount": 847.50,
  "llm_final_amount": 1240.00,
  "merchant": "Emirates",
  "reasoning": "I need to get to Singapore for the Q1 client review and Emirates has the best business class redemption value right now.",
  "emotional_state": "calculated",
  "points_consideration": "I'm using 40,000 points to upgrade to business class on this booking.",
  "world_events_active": ["bonus_season"],
  "life_events_active": []
}
```

**Phase 3 is complete when:** you can show 3 examples of LLM-reasoned decisions in `llm_decisions.jsonl` that read like real human decisions, not random noise.

---

## PHASE 4 — KAFKA + TIMESCALEDB

### Goal
All transactions stream through Kafka. TimescaleDB stores them. The system is decoupled.

### 4.1 Docker Compose (`docker-compose.yml`)

Must include these services:
```yaml
services:
  zookeeper:        # Required by Kafka
  kafka:            # Apache Kafka broker
  timescaledb:      # PostgreSQL + TimescaleDB extension
  kafka-ui:         # Conduktor/Kafka UI for debugging (port 8080)
```

### 4.2 Kafka Topic Structure

Create one topic: `vaultsim.transactions`

Message schema (JSON):
```json
{
  "transaction_id": "uuid",
  "agent_id": "uuid",
  "agent_name": "string",
  "persona_type": "string",
  "card_tier": "string",
  "timestamp": "ISO8601",
  "simulated_date": "YYYY-MM-DD",
  "category": "string",
  "merchant": "string",
  "amount": 0.00,
  "currency": "USD",
  "decision_type": "rule|llm",
  "reasoning": "string|null",
  "emotional_state": "string|null",
  "points_earned": 0,
  "world_events_active": [],
  "life_events_active": [],
  "agent_financial_stress": 0.0,
  "tick": 0
}
```

### 4.3 TimescaleDB Schema

```sql
-- Main transactions hypertable (time-series optimised)
CREATE TABLE transactions (
    transaction_id UUID PRIMARY KEY,
    agent_id UUID NOT NULL,
    agent_name VARCHAR(100),
    persona_type VARCHAR(50),
    card_tier VARCHAR(20),
    timestamp TIMESTAMPTZ NOT NULL,
    simulated_date DATE NOT NULL,
    category VARCHAR(50),
    merchant VARCHAR(100),
    amount DECIMAL(10,2),
    currency VARCHAR(3) DEFAULT 'USD',
    decision_type VARCHAR(10),
    reasoning TEXT,
    emotional_state VARCHAR(20),
    points_earned INTEGER,
    world_events_active TEXT[],
    life_events_active TEXT[],
    agent_financial_stress DECIMAL(3,2),
    tick INTEGER
);

SELECT create_hypertable('transactions', 'timestamp');

-- Agent state table
CREATE TABLE agents (
    agent_id UUID PRIMARY KEY,
    name VARCHAR(100),
    persona_type VARCHAR(50),
    card_tier VARCHAR(20),
    age INTEGER,
    annual_income DECIMAL(12,2),
    location VARCHAR(100),
    rewards_awareness DECIMAL(3,2),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- World events log
CREATE TABLE world_events_log (
    event_id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    event_type VARCHAR(50),
    triggered_at TIMESTAMPTZ DEFAULT NOW(),
    duration_days INTEGER,
    triggered_by VARCHAR(50) DEFAULT 'system'
);
```

**Phase 4 is complete when:** running the simulation writes transactions to Kafka, and you can query them from TimescaleDB with a Pandas read_sql call.

---

## PHASE 5 — FASTAPI BACKEND

### Goal
FastAPI serves live data to the dashboard via WebSocket and exposes REST endpoints for control.

### 5.1 WebSocket Manager (`api/websocket.py`)

```python
class ConnectionManager:
    """
    Manages all active WebSocket connections.
    When a new transaction arrives from Kafka consumer,
    broadcast it to ALL connected dashboard clients immediately.
    """
    async def connect(self, websocket: WebSocket)
    async def disconnect(self, websocket: WebSocket)
    async def broadcast(self, message: dict)
```

### 5.2 Required REST Endpoints

```
POST   /simulation/start          # Start the simulation
POST   /simulation/pause          # Pause
POST   /simulation/resume         # Resume
POST   /simulation/speed          # Body: {"multiplier": 2.0}  (1x, 2x, 5x, 10x speed)

POST   /world/event               # Body: {"event_type": "recession"}
GET    /world/state               # Current world state

GET    /agents                    # All agents summary
GET    /agents/{agent_id}         # Single agent full profile + transaction history

GET    /metrics/cohort            # Spend by card tier, last N transactions
GET    /metrics/categories        # Spend by category, last N transactions
GET    /metrics/top_agents        # Top 10 spenders
GET    /metrics/churn_risk        # Agents with declining engagement

WS     /ws                        # WebSocket — live transaction stream
```

### 5.3 WebSocket Message Format

Every message sent over WebSocket must be one of these types:

```json
// Transaction event
{"type": "transaction", "data": {<full transaction object>}}

// World event
{"type": "world_event", "data": {"event": "recession", "message": "Recession triggered — watch spend patterns shift"}}

// Metrics update (sent every 10 transactions)
{"type": "metrics_update", "data": {"cohort_spend": {}, "category_totals": {}, "active_agents": 0}}

// Simulation status
{"type": "status", "data": {"state": "running", "tick": 42, "simulated_date": "2024-03-15", "speed": "2x"}}
```

**Phase 5 is complete when:** you can connect to `ws://localhost:8000/ws` with a WebSocket client and see live transaction messages flowing.

---

## PHASE 6 — REACT DASHBOARD

### Goal
A live, beautiful dashboard that feels like a real analytics product. Amex blue colour scheme. Everything updates in real time.

### 6.1 Colour Scheme

```css
--amex-blue: #006FCF;
--amex-dark: #003087;
--amex-light: #E8F0FB;
--background: #0F1117;        /* Dark mode */
--surface: #1A1D27;
--surface-raised: #22263A;
--text-primary: #FFFFFF;
--text-secondary: #A0AEC0;
--green: #38A169;
--red: #E53E3E;
--gold: #D69E2E;
```

### 6.2 Dashboard Layout

```
┌─────────────────────────────────────────────────────────────────┐
│  🔷 VaultSim          [▶ Running] [Tick: 42] [2024-03-15] [2x] │
│  Simulation Controls: [Start] [Pause] [1x] [2x] [5x] [10x]    │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  LIVE TRANSACTION FEED    │  SPEND HEATMAP BY CATEGORY         │
│  ┌─────────────────────┐  │  ┌─────────────────────────────┐   │
│  │ Marcus | Platinum   │  │  │ [Recharts Treemap/BarChart] │   │
│  │ Emirates $1,240     │  │  │ Flights ████████ $42,100    │   │
│  │ "calculated" ✈      │  │  │ Dining  ██████   $31,200    │   │
│  │ 2s ago             │  │  │ Retail  █████    $28,900    │   │
│  ├─────────────────────┤  │  └─────────────────────────────┘   │
│  │ Sarah | Gold        │  │                                     │
│  │ Whole Foods $127    │  │  COHORT METRICS                     │
│  │ "content" 🛒        │  │  ┌─────────────────────────────┐   │
│  │ 5s ago             │  │  │ Platinum  $182,400  avg $847 │   │
│  └─────────────────────┘  │  │ Gold      $134,200  avg $312 │   │
│                           │  │ Business  $98,700   avg $623 │   │
│  SCENARIO CONTROL PANEL   │  │ Green     $67,100   avg $189 │   │
│  ┌─────────────────────┐  │  └─────────────────────────────┘   │
│  │ [🔴 Recession]      │  │                                     │
│  │ [💰 Bonus Season]   │  │  CHURN RISK SIGNALS                 │
│  │ [✈ Travel Surge]   │  │  ┌─────────────────────────────┐   │
│  │ [🏦 Competitor]     │  │  │ 🔴 High: 12 agents          │   │
│  │ [🎄 Holiday Season] │  │  │ 🟡 Medium: 28 agents        │   │
│  │ [📈 Boom]          │  │  │ 🟢 Low: 260 agents          │   │
│  └─────────────────────┘  │  └─────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

### 6.3 Live Feed Component (`LiveFeed.jsx`)

- Shows last 20 transactions, newest at top
- Each card shows: agent name, card tier badge (colour coded), merchant, amount, emotional state emoji, time ago
- Card tier colours: Platinum=silver, Gold=gold, Green=green, Business=blue
- Smooth slide-in animation when new transaction arrives
- LLM decisions get a special ✨ indicator + reasoning tooltip on hover

### 6.4 Spend Heatmap (`SpendHeatmap.jsx`)

- Recharts BarChart showing spend by category
- Updates every time `metrics_update` WebSocket message arrives
- Animated bar transitions
- Click a bar to filter the live feed to that category

### 6.5 Scenario Panel (`ScenarioPanel.jsx`)

- 6 buttons, one per world event
- On click: POST to `/world/event`, show confirmation toast
- Active events shown with pulsing indicator
- When event triggers, show a banner across the top of the dashboard: "⚠️ RECESSION TRIGGERED — Watch spending patterns shift"

### 6.6 Agent Cards (`AgentCard.jsx`)

- Clicking an agent in the live feed opens a side panel
- Shows: persona type, card tier, income, stress level, points balance, top spending categories (pie chart), recent LLM decisions with reasoning

**Phase 6 is complete when:** the full dashboard renders, connects via WebSocket, and shows live transactions flowing in real time. Triggering a recession shows the banner and demonstrably changes the transaction patterns.

---

## PHASE 7 — JUPYTER NOTEBOOKS

### Goal
5 professional analysis notebooks that tell business stories Amex's strategy team would value.

### Notebook 1: Rewards ROI Analysis (`01_rewards_roi_analysis.ipynb`)
- Which card tier generates the most points per dollar spent?
- Which persona segments are leaving points unredeemed (loyalty risk)?
- What is the cost-to-Amex per redeemed point by segment?
- Visualisations: bar charts, scatter plots, cohort comparison tables

### Notebook 2: Churn Signal Detection (`02_churn_signal_detection.ipynb`)
- Define engagement score: recency × frequency × monetary (RFM model)
- Identify agents whose engagement is declining over time
- Segment by: card tier, persona, active life events
- Flag top 20 churn-risk agents with recommended intervention type
- Visualisations: RFM scatter, time-series engagement curves

### Notebook 3: Segment Profitability (`03_segment_profitability.ipynb`)
- Revenue proxy per segment (interchange fees: 1.5–3% of spend)
- Cost proxy per segment (rewards liability)
- Net profitability estimate by card tier and persona
- Identify the top 3 most and bottom 3 least profitable segments
- Visualisations: waterfall chart, profitability matrix heatmap

### Notebook 4: Upgrade Candidates (`04_upgrade_candidates.ipynb`)
- Identify Gold cardholders spending like Platinum users
- Identify Green cardholders spending like Gold users
- Score each candidate: spend volume, category overlap with higher tier, rewards awareness
- Estimated revenue uplift from each successful upgrade
- Output: ranked upgrade candidate list with business case per candidate

### Notebook 5: Scenario Comparison (`05_scenario_comparison.ipynb`)
- Compare two simulation runs: baseline vs recession
- Show impact on: total spend, category mix, segment behaviour, churn risk
- Answer: which segment is most resilient to economic shocks?
- Answer: which merchants lose most volume in a recession?
- Visualisations: side-by-side comparison charts, delta tables

**Each notebook must:**
- Have a clear business question stated at the top
- Use Pandas + Seaborn/Matplotlib only (no new libraries)
- Connect to TimescaleDB via SQLAlchemy
- End with a "Business Recommendation" markdown cell in plain English

---

## PHASE 8 — POLISH & README

### 8.1 README.md

Must include:
1. Project overview (3 sentences max)
2. Architecture diagram (ASCII is fine)
3. Prerequisites
4. Setup: `cp .env.example .env`, add Groq key, `docker-compose up`
5. Run simulation: single command
6. Access dashboard: URL
7. Trigger a world event: example curl command
8. Run notebooks: instructions
9. Tech stack table with one-line justification per tool

### 8.2 `.env.example`

```
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=llama-3.1-70b-versatile
LLM_RATE_LIMIT_PER_MINUTE=450

POSTGRES_USER=vaultsim
POSTGRES_PASSWORD=vaultsim_dev
POSTGRES_DB=vaultsim
POSTGRES_HOST=localhost
POSTGRES_PORT=5432

KAFKA_BOOTSTRAP_SERVERS=localhost:9092
KAFKA_TOPIC=vaultsim.transactions

SIMULATION_AGENTS=250
SIMULATION_TICK_SPEED_MS=500
SIMULATION_DEFAULT_SPEED=1

REACT_APP_WS_URL=ws://localhost:8000/ws
REACT_APP_API_URL=http://localhost:8000
```

### 8.3 requirements.txt

```
# Simulation
langchain>=0.2.0
langchain-groq>=0.1.0
confluent-kafka>=2.3.0
python-dotenv>=1.0.0

# API
fastapi>=0.111.0
uvicorn>=0.30.0
websockets>=12.0
asyncpg>=0.29.0
sqlalchemy>=2.0.0
psycopg2-binary>=2.9.0

# Analysis
pandas>=2.0.0
numpy>=1.24.0
matplotlib>=3.7.0
seaborn>=0.13.0
jupyter>=1.0.0

# Utilities
pydantic>=2.0.0
httpx>=0.27.0
uuid>=1.30
```

---

## QUALITY STANDARDS

### Code Quality
- Every file has a module-level docstring explaining what it does and why
- Every class has a docstring
- Every non-trivial function has a docstring
- Type hints on all function signatures
- No magic numbers — all constants defined at module level with comments

### Error Handling
- LLM calls always have try/except with fallback to rule engine
- Kafka producer failures log and continue — never crash the simulation
- Database write failures log and buffer — retry on next tick
- WebSocket disconnections handled gracefully

### Logging
- Use Python's `logging` module, not `print()`
- Log levels: DEBUG for tick-by-tick, INFO for events and milestones, WARNING for fallbacks, ERROR for failures
- Log format: `[VAULTSIM] [COMPONENT] [LEVEL] message`

### Demo Readiness
- The project must be startable with 3 commands maximum:
  1. `cp .env.example .env` + add Groq key
  2. `docker-compose up`
  3. `python simulation/main.py`
- Dashboard must be accessible at `http://localhost:3000`
- First transactions must appear within 30 seconds of starting

---

## WHAT SUCCESS LOOKS LIKE

The project is complete when you can do this demo in an interview:

1. Open terminal, run `docker-compose up` and `python simulation/main.py`
2. Open `http://localhost:3000` — dashboard is live, transactions flowing
3. Say: "These are 250 AI-powered cardholders living their financial lives"
4. Point to the live feed: "That's Marcus just booked Emirates — he's a corporate warrior on Platinum, and the LLM decided he'd splurge on business class because his year-end bonus just landed"
5. Click the Recession button in the Scenario Panel
6. Say: "Watch what happens to travel and dining spend over the next 30 seconds"
7. The heatmap shifts. Travel drops. Groceries hold. The interviewer leans forward.
8. Open Notebook 2: "Here's the churn risk model I ran after the recession scenario. These 12 Platinum cardholders are at high risk. Here's the intervention I'd recommend for each."

That is the moment this project lands.

---

*VaultSim Build Specification v1.0 — Built for American Express Portfolio Targeting*
*Start with Phase 1. Build phase by phase. Ship something working at every stage.*
