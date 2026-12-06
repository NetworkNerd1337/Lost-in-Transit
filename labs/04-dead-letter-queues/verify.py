#!/usr/bin/env python3
"""Check the pipeline behaves the way Lab 04 needs it to.

A message rejected with requeue=False must land in the
dead-letter queue, where it can be inspected and replayed — not
vanish. A queue only dead-letters when it was declared with a
dead-letter exchange.

Run from the repo root:

    python labs/04-dead-letter-queues/verify.py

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
    fake = broker.FakeBroker()
    topology.declare_topology(fake)
    payment.start_consuming(fake)

    check(
        "the payment queue declares a dead-letter exchange",
        fake.queues["payment"].dead_letter_exchange == "orders.dlx",
        f"DLX is {fake.queues['payment'].dead_letter_exchange!r}",
    )

    # A poison message, rejected by the worker, must be
    # dead-lettered — and a dead-lettered message can be read
    # back out of the dead-letter queue.
    fake.basic_publish(
        exchange="orders",
        routing_key="order.new",
        body=b'{"customer": "Nobody", "items": ["Widget"], "total": 9.99}',
        properties=BasicProperties(delivery_mode=2),
    )
    fake.drain(limit=5)
    check(
        "the rejected message is in the dead-letter queue",
        fake.queue_depth("orders.dead") == 1,
        f"dead depth is {fake.queue_depth('orders.dead')}",
    )
    method, properties, body = fake.basic_get("orders.dead", auto_ack=True)
    check(
        "the dead-lettered message can be read back",
        body is not None and json.loads(body)["customer"] == "Nobody",
        f"body: {body!r}",
    )

    # Replaying it: fix the message and publish it back into the
    # pipeline, where it is handled.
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
        body=json.dumps(order).encode("utf-8"),
        properties=BasicProperties(delivery_mode=2),
    )
    fake.drain(limit=5)
    check(
        "a replayed message is handled normally",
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
