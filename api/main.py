"""
FastAPI application entry point — Phase 5.

Starts the WebSocket broadcaster, Kafka consumer thread, and REST routes.
The data flow is:

  simulation/main.py --kafka
        ↓  (confluent_kafka producer)
  Kafka topic: vaultsim.transactions
        ↓  (consumer_api thread — consumer group: vaultsim-api-broadcaster)
  asyncio.Queue (transaction_queue)
        ↓  (_broadcaster task)
  WebSocket /ws → all connected dashboard clients

Run with:
  uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
"""

from __future__ import annotations

import asyncio
import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from api.websocket import manager
from api.routes.simulation import router as sim_router, sim_state
from api.routes.world_events import router as world_router
from api.routes.agents import router as agents_router
from pipeline.consumer_api import start_consumer_thread, stop_consumer

logging.basicConfig(
    level=logging.INFO,
    format="%(name)s %(levelname)s %(message)s",
)
log = logging.getLogger("[VAULTSIM] [API]")

# Queue bridging the sync Kafka thread and the async broadcaster task.
transaction_queue: asyncio.Queue = asyncio.Queue(maxsize=10_000)

METRICS_EVERY = 10   # broadcast a metrics_update signal every N transactions
_tx_counter = 0


async def _broadcaster() -> None:
    """Drain transaction_queue and broadcast to all WebSocket clients."""
    global _tx_counter
    log.info("Broadcaster task started")

    while True:
        try:
            tx = await asyncio.wait_for(transaction_queue.get(), timeout=5.0)
        except asyncio.TimeoutError:
            continue
        except asyncio.CancelledError:
            break

        sim_state["tick"] = tx.get("tick", sim_state["tick"])
        sim_state["simulated_date"] = tx.get("simulated_date", sim_state["simulated_date"])
        sim_state["total_transactions"] = sim_state.get("total_transactions", 0) + 1

        await manager.broadcast({"type": "transaction", "data": tx})
        _tx_counter += 1

        if _tx_counter % METRICS_EVERY == 0:
            # Signal the dashboard to re-fetch metrics. We send no payload here so
            # the signal is unconditional — a failed DB query no longer silently
            # blocks the broadcast. Each component fetches fresh data itself.
            await manager.broadcast({"type": "metrics_update", "data": {}})

        transaction_queue.task_done()


@asynccontextmanager
async def lifespan(app: FastAPI):
    loop = asyncio.get_event_loop()
    start_consumer_thread(transaction_queue, loop)
    broadcaster_task = asyncio.create_task(_broadcaster())
    log.info("VaultSim API ready on http://0.0.0.0:8000")
    yield
    broadcaster_task.cancel()
    stop_consumer()
    log.info("VaultSim API shut down")


app = FastAPI(
    title="VaultSim API",
    description="Real-time credit card ecosystem simulation — American Express portfolio project",
    version="1.0.0",
    lifespan=lifespan,
)

# Expose simulation control state via app.state so it can be shared across modules.
# sim_state is the same dict object used by the simulation routes — mutations are shared.
app.state.simulation_state = sim_state

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(sim_router)
app.include_router(world_router)
app.include_router(agents_router)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        # Send the current status immediately so the dashboard header populates.
        await websocket.send_json({"type": "status", "data": dict(sim_state)})
        # Hold the connection open; the broadcaster pushes outbound messages.
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await manager.disconnect(websocket)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "ws_clients": len(manager.active_connections),
        "queue_depth": transaction_queue.qsize(),
    }
