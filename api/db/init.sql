-- VaultSim TimescaleDB schema initialisation.
--
-- Runs automatically on first container start via /docker-entrypoint-initdb.d/.
-- Re-running is safe — all DDL uses IF NOT EXISTS.
--
-- Architecture note: transactions is a TimescaleDB hypertable partitioned by
-- timestamp. This lets TimescaleDB auto-manage chunks and run time-range queries
-- (e.g. "last hour", "today by category") extremely fast on large datasets.

-- Enable TimescaleDB extension.
CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;

-- ---------------------------------------------------------------------------
-- Main transactions table → converted to hypertable below.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transactions (
    transaction_id      UUID            NOT NULL DEFAULT gen_random_uuid(),
    agent_id            UUID            NOT NULL,
    agent_name          VARCHAR(100),
    persona_type        VARCHAR(50),
    card_tier           VARCHAR(20),
    timestamp           TIMESTAMPTZ     NOT NULL,
    simulated_date      DATE            NOT NULL,
    category            VARCHAR(50),
    merchant            VARCHAR(100),
    amount              DECIMAL(10,2),
    currency            VARCHAR(3)      DEFAULT 'USD',
    decision_type       VARCHAR(10),
    reasoning           TEXT,
    emotional_state     VARCHAR(20),
    points_earned       INTEGER,
    world_events_active TEXT[],
    life_events_active  TEXT[],
    agent_financial_stress DECIMAL(3,2),
    tick                INTEGER
);

-- Convert to hypertable (no-op if already a hypertable).
SELECT create_hypertable('transactions', 'timestamp', if_not_exists => TRUE);

-- Useful indexes for dashboard queries.
CREATE INDEX IF NOT EXISTS idx_tx_agent_id        ON transactions (agent_id, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_tx_category        ON transactions (category, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_tx_card_tier       ON transactions (card_tier, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_tx_simulated_date  ON transactions (simulated_date);

-- ---------------------------------------------------------------------------
-- Agent state snapshot (written once per agent at population creation).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS agents (
    agent_id            UUID            PRIMARY KEY,
    name                VARCHAR(100),
    persona_type        VARCHAR(50),
    card_tier           VARCHAR(20),
    age                 INTEGER,
    annual_income       DECIMAL(12,2),
    location            VARCHAR(100),
    rewards_awareness   DECIMAL(3,2),
    financial_stress    DECIMAL(3,2),
    llm_trigger_categories TEXT[],
    created_at          TIMESTAMPTZ     DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- World events audit log.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS world_events_log (
    event_id        UUID            DEFAULT gen_random_uuid() PRIMARY KEY,
    event_type      VARCHAR(50),
    description     TEXT,
    triggered_at    TIMESTAMPTZ     DEFAULT NOW(),
    duration_days   INTEGER,
    triggered_by    VARCHAR(50)     DEFAULT 'system'
);
