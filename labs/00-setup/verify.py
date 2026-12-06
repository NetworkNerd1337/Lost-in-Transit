#!/usr/bin/env python3
"""Check the Lab 00 setup works: the stack files parse, the
code imports, the topology declares, and the API answers.

This lab has no break — its verify just proves the setup works.
It runs entirely against the FakeBroker, so it needs no Docker
and no live RabbitMQ.

Run from the repo root:

    python labs/00-setup/verify.py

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

    import yaml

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

    compose = yaml.safe_load((args.root / "docker-compose.yml").read_text())
    services = compose.get("services", {})
    check(
        "docker-compose.yml declares the broker and the five services",
        {"rabbitmq", "api", "payment", "packing", "dispatch", "notify"}
        <= set(services),
        f"services: {sorted(services)}",
    )
    check(
        "the broker image is pinned",
        services.get("rabbitmq", {}).get("image", "").startswith("rabbitmq:4."),
        f"image: {services.get('rabbitmq', {}).get('image')}",
    )
    check(
        "the broker publishes only on loopback",
        all(
            str(p).startswith("127.0.0.1:")
            for p in services.get("rabbitmq", {}).get("ports", [])
        ),
        f"ports: {services.get('rabbitmq', {}).get('ports')}",
    )

    fake = broker.FakeBroker()
    topology.declare_topology(fake)
    for exchange in ("orders", "orders.dlx", "orders.retry"):
        check(f"exchange {exchange!r} is declared", exchange in fake.exchanges)
    for queue in (
        "payment", "packing", "dispatch", "notify", "orders.retry", "orders.dead",
    ):
        check(f"queue {queue!r} is declared", queue in fake.queues)

    client = TestClient(create_app(broker_source=fake))
    resp = client.get("/health")
    check(
        "the API answers /health",
        resp.status_code == 200 and resp.json().get("status") == "ok",
        f"got {resp.status_code} {resp.text[:120]}",
    )
    resp = client.get("/orders")
    check(
        "the API lists the 8 seed orders",
        resp.status_code == 200 and len(resp.json()) == 8,
        f"got {resp.status_code}, {len(resp.json()) if resp.status_code == 200 else '?'} orders",
    )
    resp = client.post(
        "/orders",
        json={"customer": "Lab Zero", "items": ["Widget"], "total": 9.99},
    )
    check(
        "creating an order returns 201",
        resp.status_code == 201,
        f"got {resp.status_code} {resp.text[:120]}",
    )
    check(
        "the new order landed in the payment queue",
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
