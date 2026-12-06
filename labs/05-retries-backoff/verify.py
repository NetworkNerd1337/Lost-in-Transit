#!/usr/bin/env python3
"""Check the pipeline behaves the way Lab 05 needs it to.

A message that fails transiently must wait in the retry queue —
not come straight back. Each attempt raises the counter in the
headers, and after the maximum number of attempts the message
is dead-lettered instead of retried again.

The flaky-card order (total 13.37) always fails the charge with
a transient error, on purpose: it is the lab's way to watch a
retry happen on demand.

Run from the repo root:

    python labs/05-retries-backoff/verify.py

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

    flaky = {
        "order_id": "ORD-9999",
        "customer": "Flaky Card",
        "items": ["Widget"],
        "total": 13.37,
        "status": "received",
    }
    STORE.add(flaky)
    fake.basic_publish(
        exchange="orders",
        routing_key="order.new",
        body=json.dumps(flaky).encode("utf-8"),
        properties=BasicProperties(delivery_mode=2),
    )

    delivered = fake.drain(limit=10)
    check(
        "the failing message was delivered once, then parked — not stormed",
        delivered == 1,
        f"delivered {delivered} time(s) in one drain",
    )
    check(
        "the failing message is waiting in the retry queue",
        fake.queue_depth("orders.retry") == 1,
        f"retry depth is {fake.queue_depth('orders.retry')}",
    )
    method, properties, body = fake.basic_get("orders.retry", auto_ack=True)
    check(
        "the retry carries attempt 1 in its headers",
        properties is not None
        and (properties.headers or {}).get("x-attempt") == 1,
        f"headers: {properties.headers if properties else None}",
    )
    # Put it back: the check above consumed it.
    fake.basic_publish(
        exchange="orders.retry",
        routing_key="order.new",
        body=body,
        properties=properties,
    )

    # The delay expires and the message rejoins the pipeline at
    # the payment stage, not anywhere else.
    fake.advance_time(5000)
    check(
        "after the delay the message is back in the payment queue",
        fake.queue_depth("payment") == 1,
        f"payment depth is {fake.queue_depth('payment')}",
    )
    check(
        "the retry queue is empty after the delay",
        fake.queue_depth("orders.retry") == 0,
        f"retry depth is {fake.queue_depth('orders.retry')}",
    )

    # Two more attempts, then it gives up: the message is
    # dead-lettered instead of retried a fourth time.
    for _ in range(2):
        fake.drain(limit=10)
        fake.advance_time(5000)
    fake.drain(limit=10)
    check(
        "after the maximum attempts the message is dead-lettered",
        fake.queue_depth("orders.dead") == 1,
        f"dead depth is {fake.queue_depth('orders.dead')}",
    )
    check(
        "the message is no longer in the retry queue",
        fake.queue_depth("orders.retry") == 0,
        f"retry depth is {fake.queue_depth('orders.retry')}",
    )

    if all(results):
        print("All checks passed.")
        return 0
    print(f"{results.count(False)} check(s) failed.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
