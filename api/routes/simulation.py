"""
Simulation control endpoints — Phase 5.

Start/pause/resume/speed REST endpoints used by the dashboard SimulationControls
component. State is held in-memory and broadcast to WebSocket clients so the
header status bar updates instantly on every control action.

Phase 8 adds:
  GET  /simulation/status   — alias for /state, polled by --mode live
  POST /simulation/push_state — lets the live simulation process push
                                tick/date/count updates so the dashboard
                                header stays current without Kafka.
"""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from api.websocket import manager

router = APIRouter(prefix="/simulation", tags=["simulation"])

sim_state: dict = {
    "state": "idle",
    "tick": 0,
    "simulated_date": "2024-01-01",
    "speed": 1.0,
    "agents_count": 0,
    "total_transactions": 0,
    "paused": False,
}


class SpeedBody(BaseModel):
    multiplier: float


class LiveStateBody(BaseModel):
    tick: int | None = None
    simulated_date: str | None = None
    agents_count: int | None = None
    total_transactions: int | None = None


@router.post("/start")
async def start_simulation():
    sim_state["state"] = "running"
    sim_state["paused"] = False
    await manager.broadcast({"type": "status", "data": dict(sim_state)})
    return {"status": "started"}


@router.post("/pause")
async def pause_simulation():
    sim_state["state"] = "paused"
    sim_state["paused"] = True
    await manager.broadcast({"type": "status", "data": dict(sim_state)})
    return {"status": "paused"}


@router.post("/resume")
async def resume_simulation():
    sim_state["state"] = "running"
    sim_state["paused"] = False
    await manager.broadcast({"type": "status", "data": dict(sim_state)})
    return {"status": "resumed"}


@router.post("/speed")
async def set_speed(body: SpeedBody):
    sim_state["speed"] = body.multiplier
    await manager.broadcast({"type": "status", "data": dict(sim_state)})
    return {"speed": body.multiplier}


@router.get("/state")
async def get_sim_state():
    return sim_state


@router.get("/status")
async def get_sim_status():
    """Alias for /state — polled by --mode live between ticks."""
    return sim_state


@router.post("/push_state")
async def push_live_state(body: LiveStateBody):
    """
    Accept state updates from a running --mode live simulation process.

    The live runner calls this after every tick so the dashboard header
    (tick, date, total_transactions) stays current even when Kafka is not used.
    """
    if body.tick is not None:
        sim_state["tick"] = body.tick
    if body.simulated_date is not None:
        sim_state["simulated_date"] = body.simulated_date
    if body.agents_count is not None:
        sim_state["agents_count"] = body.agents_count
    if body.total_transactions is not None:
        sim_state["total_transactions"] = body.total_transactions
    await manager.broadcast({"type": "status", "data": dict(sim_state)})
    return {"ok": True}
