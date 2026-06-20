"""
Kafka → FastAPI queue consumer — Phase 5.

Runs as a daemon thread inside the FastAPI process (started from api/main.py
lifespan). Polls the vaultsim.transactions Kafka topic using the synchronous
confluent_kafka Consumer, decodes each message, and puts it into an asyncio
Queue that the broadcaster task drains and sends to WebSocket clients.

Uses a separate consumer group (vaultsim-api-broadcaster) from consumer_db.py
so both consumers independently receive every transaction.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

log = logging.getLogger("[VAULTSIM] [CONSUMER_API]")

KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
KAFKA_TOPIC             = os.getenv("KAFKA_TOPIC", "vaultsim.transactions")
KAFKA_GROUP_ID          = "vaultsim-api-broadcaster"

# Set by start_consumer_thread(); used by the thread to safely push messages.
_queue: asyncio.Queue | None = None
_loop:  asyncio.AbstractEventLoop | None = None
_stop_event = threading.Event()


def _consumer_thread() -> None:
    """Synchronous Kafka poll loop — runs in a daemon thread."""
    from confluent_kafka import Consumer, KafkaError

    consumer = Consumer({
        "bootstrap.servers": KAFKA_BOOTSTRAP_SERVERS,
        "group.id": KAFKA_GROUP_ID,
        "auto.offset.reset": "latest",
        "enable.auto.commit": True,
    })
    consumer.subscribe([KAFKA_TOPIC])
    log.info("API consumer thread started — topic: %s group: %s", KAFKA_TOPIC, KAFKA_GROUP_ID)

    try:
        while not _stop_event.is_set():
            msg = consumer.poll(timeout=1.0)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() != KafkaError._PARTITION_EOF:
                    log.error("Kafka error: %s", msg.error())
                continue

            try:
                data = json.loads(msg.value().decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                log.warning("Bad message from Kafka: %s", exc)
                continue

            if _queue is not None and _loop is not None and not _loop.is_closed():
                asyncio.run_coroutine_threadsafe(_queue.put(data), _loop)
    except Exception as exc:
        log.error("API consumer thread crashed: %s", exc, exc_info=True)
    finally:
        consumer.close()
        log.info("API consumer thread stopped")


def start_consumer_thread(
    queue: asyncio.Queue,
    loop: asyncio.AbstractEventLoop,
) -> threading.Thread:
    """
    Inject the asyncio queue and event loop, then launch the consumer thread.

    Called once from api/main.py lifespan startup.
    """
    global _queue, _loop
    _queue = queue
    _loop = loop
    _stop_event.clear()

    t = threading.Thread(target=_consumer_thread, daemon=True, name="kafka-api-consumer")
    t.start()
    log.info("Kafka API consumer thread launched")
    return t


def stop_consumer() -> None:
    """Signal the consumer thread to exit cleanly (called on API shutdown)."""
    _stop_event.set()
