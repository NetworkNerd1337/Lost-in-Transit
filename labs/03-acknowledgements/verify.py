#!/usr/bin/env python3
"""Check the pipeline behaves the way Lab 03 needs it to.

A poison message — one that can never be a valid order — must
be dead-lettered after exactly one delivery. Nacking it with
requeue=True redelivers it forever: the worker burns its whole
day on a message that will never work, and every good order
behind it waits.

Run from the repo root:

    python labs/03-acknowledgements/verify.py

Exit code 0 means every check passed.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    sys.path.insert(0, str(args.root))

    from pika import BasicProperties

    from swiftparcel import broker, payment, topology
    from swiftparcel.store import STORE

    results: list[bool] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append(ok)
        line = f"[{'PASS' if ok else 'FAIL'}] {name}"
        if detail and not ok:
            line += f" — {detail}"
        print(line)

    STORE.orders.clear()
    STORE.notifications.clear()
    fake = broker.FakeBroker()
    topology.declare_topology(fake)
    payment.start_consuming(fake)

    # A poison message: valid JSON, but not an order — no order_id.
    fake.basic_publish(
        exchange="orders",
        routing_key="order.new",
        body=b'{"customer": "Nobody", "items": ["Widget"], "total": 9.99}',
        properties=BasicProperties(delivery_mode=2),
    )
    delivered = fake.drain(limit=5)
    check(
        "the poison message was delivered exactly once",
        delivered == 1,
        f"delivered {delivered} time(s)",
    )
    check(
        "the poison message is in the dead-letter queue",
        fake.queue_depth("orders.dead") == 1,
        f"dead depth is {fake.queue_depth('orders.dead')}",
    )
    check(
        "the payment queue is empty afterwards",
        fake.queue_depth("payment") == 0,
        f"payment depth is {fake.queue_depth('payment')}",
    )

    # A good order behind the poison one must still get paid.
    order = {
        "order_id": "ORD-1001",
        "customer": "Ada Lovelace",
        "items": ["Mechanical keyboard"],
        "total": 89.99,
        "status": "received",
    }
    STORE.add(order)
    fake.basic_publish(
        exchange="orders",
        routing_key="order.new",
        body=(
            b'{"order_id": "ORD-1001", "customer": "Ada Lovelace", '
            b'"items": ["Mechanical keyboard"], "total": 89.99}'
        ),
        properties=BasicProperties(delivery_mode=2),
    )
    fake.drain(limit=5)
    check(
        "a good order behind the poison one still gets paid",
        STORE.get("ORD-1001") is not None
        and STORE.get("ORD-1001")["status"] == "paid",
        f"status is {(STORE.get('ORD-1001') or {}).get('status')}",
    )

    if all(results):
        print("All checks passed.")
        return 0
    print(f"{results.count(False)} check(s) failed.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
