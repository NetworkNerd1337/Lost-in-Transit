#!/usr/bin/env python3
"""Check the pipeline behaves the way Lab 01 needs it to.

A worker that crashes mid-message must not lose the order: with
`auto_ack=False` the broker requeues the message and it is
handled on the next delivery. With `auto_ack=True` the message
is gone on delivery, crash or not.

Run from the repo root:

    python labs/01-first-queue/verify.py

Exit code 0 means every check passed.
"""

import argparse
import json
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
    order = {
        "order_id": "ORD-1001",
        "customer": "Ada Lovelace",
        "items": ["Mechanical keyboard"],
        "total": 89.99,
        "status": "received",
    }
    STORE.add(order)

    fake = broker.FakeBroker()
    topology.declare_topology(fake)
    payment.start_consuming(fake)

    # The worker crashes the first time it tries to charge this
    # order, then works. That is the crash Lab 01 is about.
    real_charge = payment.charge
    calls = {"n": 0}

    def crashing_charge(order):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("worker crashed mid-charge")
        return real_charge(order)

    payment.charge = crashing_charge
    try:
        fake.basic_publish(
            exchange="orders",
            routing_key="order.new",
            body=json.dumps(order).encode("utf-8"),
            properties=BasicProperties(delivery_mode=2),
        )
        delivered = fake.drain(limit=10)
    finally:
        payment.charge = real_charge

    check(
        "the order was delivered more than once (redelivery happened)",
        delivered > 1,
        f"delivered {delivered} time(s)",
    )
    check(
        "the order was paid after the redelivery",
        STORE.get("ORD-1001") is not None
        and STORE.get("ORD-1001")["status"] == "paid",
        f"status is {(STORE.get('ORD-1001') or {}).get('status')}",
    )
    check(
        "the payment queue is empty afterwards",
        fake.queue_depth("payment") == 0,
        f"payment depth is {fake.queue_depth('payment')}",
    )
    check(
        "the order was not dead-lettered",
        fake.queue_depth("orders.dead") == 0,
        f"dead depth is {fake.queue_depth('orders.dead')}",
    )
    check(
        "the worker takes one message at a time (prefetch 1)",
        fake.prefetch_count == 1,
        f"prefetch is {fake.prefetch_count}",
    )

    if all(results):
        print("All checks passed.")
        return 0
    print(f"{results.count(False)} check(s) failed.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
