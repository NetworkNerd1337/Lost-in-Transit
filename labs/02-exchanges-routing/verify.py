#!/usr/bin/env python3
"""Check the pipeline behaves the way Lab 02 needs it to.

`order.new` must reach the payment queue. A message with a
routing key nothing is bound to must not vanish: the `orders`
exchange declares the dead-letter exchange as its alternate, so
an unroutable message lands in `orders.dead` where it can be
seen. A mandatory publish with no route at all must raise.

Run from the repo root:

    python labs/02-exchanges-routing/verify.py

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

    from swiftparcel import broker, topology

    results: list[bool] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append(ok)
        line = f"[{'PASS' if ok else 'FAIL'}] {name}"
        if detail and not ok:
            line += f" — {detail}"
        print(line)

    fake = broker.FakeBroker()
    topology.declare_topology(fake)

    order = {
        "order_id": "ORD-1001",
        "customer": "Ada Lovelace",
        "items": ["Mechanical keyboard"],
        "total": 89.99,
        "status": "received",
    }
    props = BasicProperties(delivery_mode=2, content_type="application/json")
    fake.basic_publish(
        exchange="orders",
        routing_key="order.new",
        body=json.dumps(order).encode("utf-8"),
        properties=props,
    )
    check(
        "order.new reaches the payment queue",
        fake.queue_depth("payment") == 1,
        f"payment depth is {fake.queue_depth('payment')}",
    )

    fake.basic_publish(
        exchange="orders",
        routing_key="order.nope",
        body=b"{}",
        properties=props,
    )
    check(
        "an unroutable message lands in the dead-letter queue, not nowhere",
        fake.queue_depth("orders.dead") == 1,
        f"dead depth is {fake.queue_depth('orders.dead')}",
    )

    check(
        "the orders exchange declares the dead-letter exchange as alternate",
        fake.exchanges["orders"]["arguments"].get("alternate-exchange") == "orders.dlx",
        f"arguments: {fake.exchanges['orders']['arguments']}",
    )

    # A mandatory publish to an exchange with no alternate and no
    # matching binding must fail loudly. Build a bare exchange
    # with neither, and prove it.
    bare = broker.FakeBroker()
    bare.exchange_declare(exchange="bare", exchange_type="topic", durable=True)
    try:
        bare.basic_publish(
            exchange="bare",
            routing_key="nothing.matches",
            body=b"{}",
            properties=props,
            mandatory=True,
        )
        raised = False
    except broker.UnroutableError:
        raised = True
    check(
        "a mandatory publish with no route raises instead of vanishing",
        raised,
    )

    if all(results):
        print("All checks passed.")
        return 0
    print(f"{results.count(False)} check(s) failed.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
