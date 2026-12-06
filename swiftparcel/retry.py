#!/usr/bin/env python3
"""Retries: what happens when a stage fails transiently.

A failed message is not sent straight back to the work queue —
that is how a retry storm starts, with every consumer retrying
at once and the broker doing nothing but redelivering the same
failing message. Instead the message goes to the retry exchange
with an attempt counter in its headers. The retry queue holds it
for `RETRY_TTL_MS`, then dead-letters it back into the pipeline
at the stage it came from. After `MAX_ATTEMPTS` attempts the
worker stops retrying and dead-letters the message instead.

The delay grows with the attempt number — exponential backoff —
with a random jitter, so a fleet of workers that all failed at
the same moment do not all retry at the same moment.
"""

import random

from pika import BasicProperties

from .topology import RETRY_EXCHANGE, RETRY_TTL_MS

MAX_ATTEMPTS = 3
BASE_DELAY_MS = RETRY_TTL_MS


def attempt_of(properties) -> int:
    """How many times this message has already been retried."""
    headers = (properties.headers or {}) if properties is not None else {}
    return int(headers.get("x-attempt", 0))


def retry_delay_ms(attempt: int) -> int:
    """Delay before attempt N, in milliseconds.

    Exponential backoff (5s, 10s, 20s) with +/-20% jitter. The
    retry queue's TTL is the floor: a message never comes back
    sooner than the TTL, whatever the delay says.
    """
    base = BASE_DELAY_MS * (2**attempt)
    jitter = random.uniform(-0.2, 0.2)
    return max(RETRY_TTL_MS, int(base * (1 + jitter)))


def send_to_retry(channel, body, routing_key, attempt):
    """Publish a failed message to the retry exchange.

    The routing key is the message's original key, so when the
    retry queue's TTL expires the message dead-letters back into
    the pipeline at the stage it came from. The attempt counter
    travels in the headers.
    """
    properties = BasicProperties(
        delivery_mode=2,
        content_type="application/json",
        headers={"x-attempt": attempt + 1},
    )
    channel.basic_publish(
        exchange=RETRY_EXCHANGE,
        routing_key=routing_key,
        body=body,
        properties=properties,
    )
