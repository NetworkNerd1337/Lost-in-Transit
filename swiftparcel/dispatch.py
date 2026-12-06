#!/usr/bin/env python3
"""Dispatch: the third stage of the pipeline.

Consumes `order.packed` from the dispatch queue, books the
parcel onto a courier, and publishes `order.dispatched`.
"""

import json

from pika import BasicProperties

from . import worker
from .store import STORE, parse_order
from .topology import DISPATCH_QUEUE, ORDERS_EXCHANGE


def handle(body, channel, store=STORE):
    """Dispatch one packed order and move it to notification."""
    order = parse_order(body)
    store.set_status(order["order_id"], "dispatched")
    channel.basic_publish(
        exchange=ORDERS_EXCHANGE,
        routing_key="order.dispatched",
        body=json.dumps(order).encode("utf-8"),
        properties=BasicProperties(delivery_mode=2, content_type="application/json"),
    )


def start_consuming(channel):
    worker.start_consuming(channel, DISPATCH_QUEUE, handle)


def run():
    worker.run(DISPATCH_QUEUE, handle)


if __name__ == "__main__":
    run()
