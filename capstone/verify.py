#!/usr/bin/env python3
"""Check the pipeline behaves the way the capstone needs it to.

Black Friday morning, five bugs: orders never reach payment,
a poison message loops forever, rejected messages vanish, a
failing order retries with no delay, and nothing is durable.
Every group of checks below is one bug.

Run from the repo root:

    python capstone/verify.py

Exit code 0 means every check passed.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    sys.path.insert(0, str(args.root))

    from fastapi.testclient import TestClient

    from pika import BasicProperties

    from swiftparcel import broker, payment, topology
    from swiftparcel.api import create_app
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
    props = BasicProperties(delivery_mode=2, content_type="application/json")

    # Bug 1 (Lab 02): new orders never reach payment.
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
        properties=props,
    )
    check(
        "[routing] order.new reaches the payment queue",
        fake.queue_depth("payment") == 1,
        f"payment depth is {fake.queue_depth('payment')}",
    )
    fake.drain(limit=5)
    check(
        "[routing] the order was paid once it arrived",
        STORE.get("ORD-1001") is not None
        and STORE.get("ORD-1001")["status"] == "paid",
        f"status is {(STORE.get('ORD-1001') or {}).get('status')}",
    )

    # Bug 2 (Lab 03): a poison message loops forever.
    fake.basic_publish(
        exchange="orders",
        routing_key="order.new",
        body=b'{"customer": "Nobody", "items": ["Widget"], "total": 9.99}',
        properties=props,
    )
    delivered = fake.drain(limit=5)
    check(
        "[poison] the poison message was delivered exactly once",
        delivered == 1,
        f"delivered {delivered} time(s)",
    )
    check(
        "[poison] the poison message is in the dead-letter queue",
        fake.queue_depth("orders.dead") == 1,
        f"dead depth is {fake.queue_depth('orders.dead')}",
    )

    # Bug 3 (Lab 04): rejected messages vanish instead of
    # dead-lettering. The payment queue must declare its DLX.
    check(
        "[dlq] the payment queue declares a dead-letter exchange",
        fake.queues["payment"].dead_letter_exchange == "orders.dlx",
        f"DLX is {fake.queues['payment'].dead_letter_exchange!r}",
    )

    # Bug 4 (Lab 05): a failing order retries with no delay.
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
        properties=props,
    )
    delivered = fake.drain(limit=10)
    check(
        "[retry] the failing message was delivered once, then parked",
        delivered == 1,
        f"delivered {delivered} time(s) in one drain",
    )
    check(
        "[retry] the failing message is waiting in the retry queue",
        fake.queue_depth("orders.retry") == 1,
        f"retry depth is {fake.queue_depth('orders.retry')}",
    )

    # Bug 5 (Lab 06): nothing is durable.
    check(
        "[durability] the payment queue is durable",
        fake.queues["payment"].durable is True,
        f"durable is {fake.queues['payment'].durable}",
    )
    check(
        "[durability] the payment queue is a quorum queue",
        fake.queues["payment"].queue_type == "quorum",
        f"queue type is {fake.queues['payment'].queue_type!r}",
    )
    client = TestClient(create_app(broker_source=fake))
    resp = client.post(
        "/orders",
        json={"customer": "Durable Dan", "items": ["Widget"], "total": 19.99},
    )
    check(
        "[durability] creating an order returns 201",
        resp.status_code == 201,
        f"got {resp.status_code} {resp.text[:120]}",
    )
    method, properties, body = fake.basic_get("payment", auto_ack=True)
    check(
        "[durability] the published order is persistent (delivery_mode 2)",
        properties is not None and properties.delivery_mode == 2,
        f"delivery_mode is {properties.delivery_mode if properties else None}",
    )

    if all(results):
        print("All checks passed.")
        return 0
    print(f"{results.count(False)} check(s) failed.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
