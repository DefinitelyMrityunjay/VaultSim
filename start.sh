#!/usr/bin/env bash
# start.sh — launch VaultSim with one command.
#
# Order of operations:
#   1. docker compose up -d
#   2. wait for Kafka + TimescaleDB healthchecks to pass
#   3. start FastAPI (background) → logs/api.log
#   4. wait 3 s for FastAPI to bind
#   5. start simulation batch run (background) → logs/simulation.log
#   6. print ready message and tail both logs

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

VENV="$SCRIPT_DIR/.venv"
PYTHON="$VENV/bin/python"
UVICORN="$VENV/bin/uvicorn"
LOGS="$SCRIPT_DIR/logs"

# ---------------------------------------------------------------------------
# Colour helpers
# ---------------------------------------------------------------------------
bold=$'\e[1m'
green=$'\e[32m'
yellow=$'\e[33m'
cyan=$'\e[36m'
reset=$'\e[0m'

info()    { printf '%s[VaultSim]%s %s\n' "$cyan"  "$reset" "$*"; }
success() { printf '%s[VaultSim]%s %s\n' "$green" "$reset" "$*"; }
warn()    { printf '%s[VaultSim]%s %s\n' "$yellow" "$reset" "$*"; }

# ---------------------------------------------------------------------------
# 1. Prepare log directory
# ---------------------------------------------------------------------------
mkdir -p "$LOGS"
: > "$LOGS/api.log"
: > "$LOGS/simulation.log"

# ---------------------------------------------------------------------------
# 2. Docker Compose
# ---------------------------------------------------------------------------
info "Starting Docker services…"
docker compose up -d

# ---------------------------------------------------------------------------
# 3. Wait for Kafka and TimescaleDB to be healthy
# ---------------------------------------------------------------------------
wait_healthy() {
    local container="$1"
    local label="$2"
    local max_attempts=60
    local attempt=0
    printf '%s[VaultSim]%s Waiting for %s' "$cyan" "$reset" "$label"
    while [[ $attempt -lt $max_attempts ]]; do
        status=$(docker inspect --format '{{.State.Health.Status}}' "$container" 2>/dev/null || echo "missing")
        if [[ "$status" == "healthy" ]]; then
            printf ' %s✓%s\n' "$green" "$reset"
            return 0
        fi
        printf '.'
        sleep 2
        (( attempt++ ))
    done
    printf '\n'
    warn "$label did not become healthy after $((max_attempts * 2))s — continuing anyway"
}

wait_healthy "vaultsim-kafka"      "Kafka"
wait_healthy "vaultsim-timescaledb" "TimescaleDB"

# ---------------------------------------------------------------------------
# 4. Start FastAPI
# ---------------------------------------------------------------------------
info "Starting FastAPI on port 8000…"
(
    cd "$SCRIPT_DIR/api"
    PYTHONPATH="$SCRIPT_DIR" "$UVICORN" main:app --reload --port 8000 \
        >> "$LOGS/api.log" 2>&1
) &
API_PID=$!
echo "$API_PID" > "$LOGS/api.pid"
info "FastAPI PID $API_PID → logs/api.log"

# ---------------------------------------------------------------------------
# 5. Wait for FastAPI to bind
# ---------------------------------------------------------------------------
info "Waiting 3 s for FastAPI to initialize…"
sleep 3

# Verify FastAPI is actually up before launching the simulation.
if ! curl -sf http://localhost:8000/health > /dev/null 2>&1; then
    warn "FastAPI health check failed — it may still be starting; proceeding anyway"
fi

# ---------------------------------------------------------------------------
# 6. Start simulation
# ---------------------------------------------------------------------------
info "Starting simulation (batch · 365 days · 250 agents · Kafka · LLM)…"
(
    cd "$SCRIPT_DIR"
    "$PYTHON" simulation/main.py \
        --mode batch --days 365 --agents 250 --kafka --llm \
        >> "$LOGS/simulation.log" 2>&1
) &
SIM_PID=$!
echo "$SIM_PID" > "$LOGS/simulation.pid"
info "Simulation PID $SIM_PID → logs/simulation.log"

# ---------------------------------------------------------------------------
# 7. Ready
# ---------------------------------------------------------------------------
printf '\n%s%s VaultSim is running — open http://localhost:3000 %s\n\n' \
    "$bold$green" "★" "$reset"
printf '  Dashboard  →  %shttp://localhost:3000%s\n'  "$cyan" "$reset"
printf '  API        →  %shttp://localhost:8000%s\n'  "$cyan" "$reset"
printf '  Kafka UI   →  %shttp://localhost:8080%s\n'  "$cyan" "$reset"
printf '\n  Ctrl-C to stop tailing logs (services keep running — use ./stop.sh to shut down)\n\n'

# ---------------------------------------------------------------------------
# 8. Tail both logs
# ---------------------------------------------------------------------------
tail -f "$LOGS/api.log" "$LOGS/simulation.log"
