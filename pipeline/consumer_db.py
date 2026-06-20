"""
Kafka → TimescaleDB consumer for VaultSim — Phase 4.

Reads transaction messages from the vaultsim.transactions Kafka topic and
batch-writes them to TimescaleDB. Runs as a standalone process alongside the
simulation:

    # Terminal 1: infrastructure
    docker-compose up

    # Terminal 2: DB consumer
    python pipeline/consumer_db.py

    # Terminal 3: simulation (with Kafka output)
    python simulation/main.py --mode batch --days 30 --agents 250 --kafka

Design decisions:
  - Batch inserts every BATCH_SIZE messages or BATCH_TIMEOUT_S seconds,
    whichever comes first. Reduces DB round-trips under high throughput.
  - Schema is initialised on startup (idempotent IF NOT EXISTS DDL).
  - SIGTERM / KeyboardInterrupt trigger graceful shutdown: flush current batch,
    commit Kafka offsets, close connections.
  - Consumer group id 'vaultsim-db-writer' allows multiple consumer instances
    to parallelise across topic partitions (single-node demo uses one).
"""

from __future__ import annotations

import json
import logging
import os
import signal
import sys
import time
from pathlib import Path

# Resolve project root so imports work when run as `python pipeline/consumer_db.py`.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

logging.basicConfig(
    level=logging.INFO,
    format="[VAULTSIM] [CONSUMER_DB] %(levelname)s %(message)s",
)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
KAFKA_TOPIC             = os.getenv("KAFKA_TOPIC", "vaultsim.transactions")
KAFKA_GROUP_ID          = "vaultsim-db-writer"
BATCH_SIZE              = 50       # insert after accumulating this many messages
BATCH_TIMEOUT_S         = 2.0      # or after this many seconds, whichever comes first
POLL_TIMEOUT_S          = 0.5      # Kafka poll block timeout


# ---------------------------------------------------------------------------
# Consumer
# ---------------------------------------------------------------------------

def _ensure_topic_exists() -> None:
    """Create the Kafka topic if it doesn't already exist."""
    try:
        from confluent_kafka.admin import AdminClient, NewTopic
        admin = AdminClient({"bootstrap.servers": KAFKA_BOOTSTRAP_SERVERS})
        existing = admin.list_topics(timeout=10).topics
        if KAFKA_TOPIC not in existing:
            result = admin.create_topics(
                [NewTopic(KAFKA_TOPIC, num_partitions=3, replication_factor=1)]
            )
            for topic, future in result.items():
                try:
                    future.result()
                    log.info("Created Kafka topic: %s", topic)
                except Exception as exc:
                    log.warning("Topic creation note: %s", exc)
        else:
            log.info("Kafka topic already exists: %s", KAFKA_TOPIC)
    except Exception as exc:
        log.warning("Could not verify topic (will rely on auto-create): %s", exc)


def run_consumer() -> None:
    from confluent_kafka import Consumer, KafkaError
    from api.db.timescale import init_schema, get_connection, insert_transactions_batch

    log.info("Initialising TimescaleDB schema…")
    init_schema()

    _ensure_topic_exists()

    consumer = Consumer({
        "bootstrap.servers": KAFKA_BOOTSTRAP_SERVERS,
        "group.id": KAFKA_GROUP_ID,
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,    # manual commit after successful DB write
    })
    consumer.subscribe([KAFKA_TOPIC])
    log.info("Subscribed to Kafka topic: %s", KAFKA_TOPIC)

    conn = get_connection()
    conn.autocommit = False

    batch: list[dict] = []
    last_flush = time.monotonic()
    total_inserted = 0
    running = True

    def _shutdown(signum, frame):
        nonlocal running
        log.info("Shutdown signal received — draining batch…")
        running = False

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    def _flush_batch() -> None:
        nonlocal batch, last_flush, total_inserted
        if not batch:
            return
        try:
            insert_transactions_batch(conn, batch)
            consumer.commit(asynchronous=False)
            total_inserted += len(batch)
            log.info("Inserted %d rows (total: %d)", len(batch), total_inserted)
        except Exception as exc:
            conn.rollback()
            log.error("DB write failed — batch discarded: %s", exc)
        finally:
            batch = []
            last_flush = time.monotonic()

    log.info("Consumer running. Ctrl+C to stop.")
    try:
        while running:
            msg = consumer.poll(timeout=POLL_TIMEOUT_S)

            if msg is None:
                # Timeout — flush if we have pending messages past the time window.
                if batch and (time.monotonic() - last_flush) >= BATCH_TIMEOUT_S:
                    _flush_batch()
                continue

            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    log.debug("Reached end of partition %s", msg.partition())
                else:
                    log.error("Kafka error: %s", msg.error())
                continue

            try:
                data = json.loads(msg.value().decode("utf-8"))
                batch.append(data)
            except json.JSONDecodeError as exc:
                log.warning("Skipping malformed message: %s", exc)

            if len(batch) >= BATCH_SIZE or (time.monotonic() - last_flush) >= BATCH_TIMEOUT_S:
                _flush_batch()

    finally:
        _flush_batch()   # drain remaining
        consumer.close()
        conn.close()
        log.info("Consumer stopped. Total inserted: %d", total_inserted)


if __name__ == "__main__":
    try:
        from confluent_kafka import Consumer
    except ImportError:
        log.error("confluent-kafka not installed. Run: pip install confluent-kafka")
        sys.exit(1)

    run_consumer()
