#!/usr/bin/env python3
"""Notify: the last stage of the pipeline.

Consumes `order.dispatched` from the notify queue and tells the
customer their parcel is on its way. Nothing is published after
this stage — the notification is the end of the line, so the
handler's only job is to record that it happened and ack.
"""

from . import worker
from .store import STORE, parse_order
from .topology import NOTIFY_QUEUE


def handle(body, channel, store=STORE):
    """Notify the customer that their order was dispatched."""
    order = parse_order(body)
    store.set_status(order["order_id"], "notified")
    store.notify(
        order["order_id"],
        f"Order {order['order_id']} is on its way to {order['customer']}.",
    )


def start_consuming(channel):
    worker.start_consuming(channel, NOTIFY_QUEUE, handle)


def run():
    worker.run(NOTIFY_QUEUE, handle)


if __name__ == "__main__":
    run()
