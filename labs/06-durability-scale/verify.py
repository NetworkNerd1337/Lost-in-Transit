#!/usr/bin/env python3
"""Check the pipeline behaves the way Lab 06 needs it to.

Durability is three promises, and all three must hold: the
queue is durable, the message is published persistent, and the
publisher waits for the broker to confirm it. Break any one
and a broker restart eats the order.

Run from the repo root:

    python labs/06-durability-scale/verify.py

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

    from fastapi.testclient import TestClient

    from swiftparcel import broker, topology
    from swiftparcel.api import create_app

    results: list[bool] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append(ok)
        line = f"[{'PASS' if ok else 'FAIL'}] {name}"
        if detail and not ok:
            line += f" — {detail}"
        print(line)

    fake = broker.FakeBroker()
    topology.declare_topology(fake)

    check(
        "the payment queue is durable",
        fake.queues["payment"].durable is True,
        f"durable is {fake.queues['payment'].durable}",
    )
    check(
        "the payment queue is a quorum queue",
        fake.queues["payment"].queue_type == "quorum",
        f"queue type is {fake.queues['payment'].queue_type!r}",
    )
    check(
        "every work queue is durable",
        all(
            fake.queues[q].durable
            for q in ("packing", "dispatch", "notify", "orders.retry", "orders.dead")
        ),
    )

    # Publisher confirms: opening a channel must turn them on.
    confirming = broker.FakeBroker()
    broker.channel_for(confirming)
    check(
        "publisher confirms are on",
        confirming.confirms is True,
        "confirms were never enabled",
    )

    # Publish through the API, then restart the broker: a
    # persistent message in a durable queue must survive.
    client = TestClient(create_app(broker_source=fake))
    resp = client.post(
        "/orders",
        json={"customer": "Durable Dan", "items": ["Widget"], "total": 19.99},
    )
    check(
        "creating an order returns 201",
        resp.status_code == 201,
        f"got {resp.status_code} {resp.text[:120]}",
    )
    method, properties, body = fake.basic_get("payment", auto_ack=True)
    check(
        "the published order is persistent (delivery_mode 2)",
        properties is not None and properties.delivery_mode == 2,
        f"delivery_mode is {properties.delivery_mode if properties else None}",
    )
    # Put it back and restart: the message must still be there.
    fake.basic_publish(
        exchange="orders",
        routing_key="order.new",
        body=body,
        properties=properties,
    )
    fake.restart()
    check(
        "the payment queue survives a broker restart",
        "payment" in fake.queues,
    )
    check(
        "the persistent message survives a broker restart",
        fake.queue_depth("payment") == 1,
        f"payment depth is {fake.queue_depth('payment')}",
    )

    if all(results):
        print("All checks passed.")
        return 0
    print(f"{results.count(False)} check(s) failed.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
