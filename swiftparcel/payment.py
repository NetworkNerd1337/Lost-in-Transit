#!/usr/bin/env python3
"""Payment: the first stage of the pipeline.

Consumes `order.new` from the payment queue, charges the
customer, and publishes `order.paid`. The charge is simulated —
no real money moves — but the failure modes are real: a card
processor that times out (transient, retry it) and a message
that is not an order at all (poison, dead-letter it).

The test total 13.37 always fails the charge with a transient
error, on purpose: Lab 05 uses it to watch a retry happen.
"""

import json

from pika import BasicProperties

from . import topology, worker
from .store import STORE, TransientError, parse_order
from .topology import ORDERS_EXCHANGE, PAYMENT_QUEUE


def charge(order):
    """Simulate charging the customer.

    The total 13.37 is the lab's flaky card: the processor times
    out every time, so an order for exactly that amount always
    fails transiently. Real processors fail this way too, just
    less predictably.
    """
    if order["total"] == 13.37:
        raise TransientError("card processor timed out")
    return {"charged": order["total"], "txn": f"txn-{order['order_id']}"}


def handle(body, channel, store=STORE):
    """Charge one order and move it to the packing stage."""
    order = parse_order(body)
    receipt = charge(order)
    store.set_status(order["order_id"], "paid")
    channel.basic_publish(
        exchange=ORDERS_EXCHANGE,
        routing_key="order.paid",
        body=json.dumps({**order, "receipt": receipt}).encode("utf-8"),
        properties=BasicProperties(delivery_mode=2, content_type="application/json"),
    )


def start_consuming(channel):
    worker.start_consuming(channel, PAYMENT_QUEUE, handle)


def run():
    worker.run(PAYMENT_QUEUE, handle)


if __name__ == "__main__":
    run()
