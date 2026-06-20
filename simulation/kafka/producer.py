"""
Kafka transaction producer for VaultSim — Phase 4.

Publishes every Transaction to the vaultsim.transactions Kafka topic as a JSON
message. The agent_id is used as the partition key so all transactions from a
given agent land on the same partition (ordering guarantee per agent).

Failure contract: delivery failures are logged as ERROR but never raise —
the simulation must not crash because a Kafka broker is temporarily unavailable.
The producer uses an internal queue; call flush() at the end of each day to
drain it before moving on.
"""

from __future__ import annotations

import json
import logging
import os
from typing import TYPE_CHECKING, Callable, Optional

log = logging.getLogger("[VAULTSIM] [PRODUCER]")

if TYPE_CHECKING:
    from simulation.agents.base_agent import Transaction

# Pulled from .env by main.py before this module is imported.
_DEFAULT_BOOTSTRAP = "localhost:9092"
_DEFAULT_TOPIC = "vaultsim.transactions"


class TransactionProducer:
    """
    Thin wrapper around confluent-kafka's Producer.

    One instance is shared across all agents in a simulation run and is
    created lazily so a missing Kafka broker doesn't break Phase 1/2 runs
    that don't pass --kafka.
    """

    def __init__(
        self,
        bootstrap_servers: str | None = None,
        topic: str | None = None,
    ) -> None:
        self.bootstrap_servers = bootstrap_servers or os.getenv(
            "KAFKA_BOOTSTRAP_SERVERS", _DEFAULT_BOOTSTRAP
        )
        self.topic = topic or os.getenv("KAFKA_TOPIC", _DEFAULT_TOPIC)
        self._producer = self._build_producer()
        self._sent = 0
        self._errors = 0
        log.info(
            "TransactionProducer ready — servers=%s  topic=%s",
            self.bootstrap_servers, self.topic,
        )

    def _build_producer(self):
        try:
            from confluent_kafka import Producer
        except ImportError:
            raise RuntimeError(
                "confluent-kafka not installed. Run: pip install confluent-kafka"
            )
        return Producer({
            "bootstrap.servers": self.bootstrap_servers,
            "acks": "1",                # leader ack only — fast enough for dev
            "retries": 3,
            "retry.backoff.ms": 500,
            "queue.buffering.max.messages": 100_000,
            "queue.buffering.max.ms": 50,   # batch messages within 50ms windows
        })

    def _delivery_callback(self, err, msg) -> None:
        if err:
            self._errors += 1
            log.error(
                "Kafka delivery failed — topic=%s partition=%s error=%s",
                msg.topic(), msg.partition(), err,
            )

    def send(self, transaction: "Transaction") -> None:
        """
        Enqueue one transaction for delivery to Kafka.

        Non-blocking — the internal librdkafka queue handles batching and
        retries. Call flush() to wait for all outstanding messages.
        """
        try:
            payload = json.dumps(transaction.to_dict()).encode("utf-8")
            self._producer.produce(
                topic=self.topic,
                key=transaction.agent_id.encode("utf-8"),
                value=payload,
                callback=self._delivery_callback,
            )
            self._producer.poll(0)   # trigger callbacks without blocking
            self._sent += 1
        except BufferError:
            # Internal queue full — flush and retry once.
            log.warning("Kafka queue full — flushing before retry")
            self._producer.flush(timeout=5)
            self._producer.produce(
                topic=self.topic,
                key=transaction.agent_id.encode("utf-8"),
                value=payload,
                callback=self._delivery_callback,
            )
        except Exception as exc:
            self._errors += 1
            log.error("Kafka produce error: %s", exc)

    def flush(self, timeout: float = 10.0) -> None:
        """Block until all queued messages are delivered (or timeout)."""
        remaining = self._producer.flush(timeout=timeout)
        if remaining > 0:
            log.warning("Kafka flush timed out — %d messages undelivered", remaining)
        else:
            log.debug("Kafka flush complete — %d sent, %d errors", self._sent, self._errors)

    @property
    def stats(self) -> dict:
        return {"sent": self._sent, "errors": self._errors}
