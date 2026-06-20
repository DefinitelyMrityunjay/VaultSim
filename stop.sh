#!/usr/bin/env bash
# stop.sh — tear down VaultSim cleanly.
#
# Kills FastAPI and simulation processes (by saved PID files, then by name as
# fallback), then runs docker compose down.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

LOGS="$SCRIPT_DIR/logs"

cyan=$'\e[36m'
green=$'\e[32m'
yellow=$'\e[33m'
reset=$'\e[0m'

info()    { printf '%s[VaultSim]%s %s\n' "$cyan"   "$reset" "$*"; }
success() { printf '%s[VaultSim]%s %s\n' "$green"  "$reset" "$*"; }
warn()    { printf '%s[VaultSim]%s %s\n' "$yellow" "$reset" "$*"; }

# ---------------------------------------------------------------------------
# Kill a process: try PID file first, fall back to pkill pattern.
# ---------------------------------------------------------------------------
kill_proc() {
    local label="$1"
    local pid_file="$2"
    local pkill_pattern="$3"

    if [[ -f "$pid_file" ]]; then
        local pid
        pid=$(cat "$pid_file")
        if kill -0 "$pid" 2>/dev/null; then
            info "Stopping $label (PID $pid)…"
            kill "$pid" 2>/dev/null || true
            # Give it a moment; escalate to SIGKILL if still alive.
            sleep 1
            if kill -0 "$pid" 2>/dev/null; then
                warn "$label did not exit cleanly — sending SIGKILL"
                kill -9 "$pid" 2>/dev/null || true
            fi
        else
            warn "$label PID $pid not running (already stopped?)"
        fi
        rm -f "$pid_file"
    else
        # No PID file — try pkill as best-effort fallback.
        if pkill -f "$pkill_pattern" 2>/dev/null; then
            info "Stopped $label via pattern match"
        else
            warn "No running $label process found"
        fi
    fi
}

# ---------------------------------------------------------------------------
# 1. Kill FastAPI
# ---------------------------------------------------------------------------
kill_proc "FastAPI" "$LOGS/api.pid" "uvicorn main:app"

# ---------------------------------------------------------------------------
# 2. Kill simulation
# ---------------------------------------------------------------------------
kill_proc "Simulation" "$LOGS/simulation.pid" "simulation/main.py"

# ---------------------------------------------------------------------------
# 3. Docker Compose down
# ---------------------------------------------------------------------------
info "Stopping Docker services…"
docker compose down

success "VaultSim stopped."
