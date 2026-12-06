#!/usr/bin/env python3
"""Packing: the second stage of the pipeline.

Consumes `order.paid` from the packing queue, packs the items,
and publishes `order.packed`.
"""

import json

from pika import BasicProperties

from . import worker
from .store import STORE, parse_order
from .topology import ORDERS_EXCHANGE, PACKING_QUEUE


def handle(body, channel, store=STORE):
    """Pack one paid order and move it to the dispatch stage."""
    order = parse_order(body)
    store.set_status(order["order_id"], "packed")
    channel.basic_publish(
        exchange=ORDERS_EXCHANGE,
        routing_key="order.packed",
        body=json.dumps(order).encode("utf-8"),
        properties=BasicProperties(delivery_mode=2, content_type="application/json"),
    )


def start_consuming(channel):
    worker.start_consuming(channel, PACKING_QUEUE, handle)


def run():
    worker.run(PACKING_QUEUE, handle)


if __name__ == "__main__":
    run()
