"""Shared fixtures: a fake broker with the topology declared,
and an API client pointed at it.
"""

import json

import pytest
from fastapi.testclient import TestClient

from swiftparcel import broker, topology
from swiftparcel.api import create_app
from swiftparcel.store import STORE, load_seed

GOOD_ORDER = {
    "order_id": "ORD-1001",
    "customer": "Ada Lovelace",
    "items": ["Mechanical keyboard"],
    "total": 89.99,
    "status": "received",
}

FLAKY_ORDER = {
    "order_id": "ORD-9999",
    "customer": "Flaky Card",
    "items": ["Widget"],
    "total": 13.37,
    "status": "received",
}

POISON_BODY = b'{"customer": "Nobody", "items": ["Widget"], "total": 9.99}'


@pytest.fixture()
def fake():
    """A FakeBroker with the SwiftParcel topology declared."""
    fake = broker.FakeBroker()
    topology.declare_topology(fake)
    return fake


@pytest.fixture()
def client(fake):
    """An API client pointed at the fake broker."""
    STORE.orders.clear()
    STORE.notifications.clear()
    load_seed(STORE)
    return TestClient(create_app(broker_source=fake))


def publish_order(fake, order, routing_key="order.new"):
    """Publish an order dict to the orders exchange."""
    from pika import BasicProperties

    fake.basic_publish(
        exchange="orders",
        routing_key=routing_key,
        body=json.dumps(order).encode("utf-8"),
        properties=BasicProperties(delivery_mode=2, content_type="application/json"),
    )
