"""
World event endpoints — Phase 5.

POST /world/event triggers a named world event (recession, boom, etc.) and
broadcasts a world_event WebSocket message so the dashboard can show the
event banner and react to the changed spend patterns in real time.
GET  /world/state returns the current world conditions.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from api.websocket import manager

log = logging.getLogger("[VAULTSIM] [WORLD_EVENTS]")

router = APIRouter(prefix="/world", tags=["world"])

VALID_EVENTS: dict[str, str] = {
    "recession":         "Economic recession — watch spend drop across discretionary categories",
    "boom":              "Economic boom — consumer confidence surges",
    "holiday_season":    "Holiday season — retail and travel spike",
    "competitor_launch": "Competitor card launch — churn risk rises for Platinum and Gold",
    "bonus_season":      "Year-end bonuses land — luxury and travel spend surges",
    "travel_surge":      "Post-restriction travel surge — flights and hotels spike",
}

_world_state: dict = {
    "economic_condition": "stable",
    "economic_modifier": 1.0,
    "active_events": [],
    "season": "winter",
    "is_holiday_period": False,
    "competitor_threat": 0.0,
    "last_updated": datetime.now(timezone.utc).isoformat(),
}


class EventBody(BaseModel):
    event_type: str


@router.post("/event")
async def trigger_event(body: EventBody):
    if body.event_type not in VALID_EVENTS:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown event '{body.event_type}'. Valid: {sorted(VALID_EVENTS)}",
        )

    event_type = body.event_type
    description = VALID_EVENTS[event_type]

    if event_type not in _world_state["active_events"]:
        _world_state["active_events"].append(event_type)

    # Update shared world modifiers so /world/state reflects the change.
    if event_type == "recession":
        _world_state["economic_condition"] = "recession"
        _world_state["economic_modifier"] = 0.65
    elif event_type == "boom":
        _world_state["economic_condition"] = "boom"
        _world_state["economic_modifier"] = 1.35
    elif event_type == "holiday_season":
        _world_state["is_holiday_period"] = True
    elif event_type == "competitor_launch":
        _world_state["competitor_threat"] = 0.2

    _world_state["last_updated"] = datetime.now(timezone.utc).isoformat()
    log.info("World event triggered: %s", event_type)

    await manager.broadcast({
        "type": "world_event",
        "data": {"event": event_type, "message": description},
    })

    return {"triggered": event_type, "description": description}


@router.get("/state")
async def get_world_state():
    return _world_state
