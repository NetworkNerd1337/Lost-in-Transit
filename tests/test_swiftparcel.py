"""Baseline behaviour of the reference pipeline.

These tests run against the code as shipped (correct state).
They prove the fixed behaviour every lab's verify script
checks, and they catch regressions in the pipeline itself.
All of them run on the FakeBroker — no Docker, no live broker.
"""

import json

import pytest
from pika import BasicProperties

from conftest import FLAKY_ORDER, GOOD_ORDER, POISON_BODY, publish_order
from swiftparcel import broker, dispatch, notify, packing, payment, retry, topology
from swiftparcel.store import STORE, PoisonMessage, parse_order


def test_topology_declares_everything(fake):
    assert {"orders", "orders.dlx", "orders.retry"} <= set(fake.exchanges)
    assert {
        "payment", "packing", "dispatch", "notify", "orders.retry", "orders.dead",
    } <= set(fake.queues)
    assert fake.exchanges["orders"]["arguments"]["alternate-exchange"] == "orders.dlx"
    assert fake.queues["payment"].durable is True
    assert fake.queues["payment"].queue_type == "quorum"
    assert fake.queues["payment"].dead_letter_exchange == "orders.dlx"
    assert fake.queues["orders.retry"].message_ttl == 5000


def test_full_pipeline_happy_path(fake):
    STORE.orders.clear()
    STORE.notifications.clear()
    STORE.add(dict(GOOD_ORDER))
    payment.start_consuming(fake)
    packing.start_consuming(fake)
    dispatch.start_consuming(fake)
    notify.start_consuming(fake)
    publish_order(fake, GOOD_ORDER)
    assert fake.drain(limit=10) == 4
    assert STORE.get("ORD-1001")["status"] == "notified"
    assert len(STORE.notifications) == 1
    assert fake.queue_depth("orders.dead") == 0


def test_routing_keys_reach_the_right_queues(fake):
    for key, queue in (
        ("order.new", "payment"),
        ("order.paid", "packing"),
        ("order.packed", "dispatch"),
        ("order.dispatched", "notify"),
    ):
        publish_order(fake, GOOD_ORDER, routing_key=key)
        assert fake.queue_depth(queue) == 1, f"{key} did not reach {queue}"


def test_unroutable_message_goes_to_the_dead_letter_queue(fake):
    publish_order(fake, GOOD_ORDER, routing_key="order.nope")
    assert fake.queue_depth("orders.dead") == 1
    assert fake.queue_depth("payment") == 0


def test_mandatory_publish_with_no_route_raises(fake):
    bare = broker.FakeBroker()
    bare.exchange_declare(exchange="bare", exchange_type="topic", durable=True)
    with pytest.raises(broker.UnroutableError):
        bare.basic_publish(
            exchange="bare",
            routing_key="nothing.matches",
            body=b"{}",
            properties=BasicProperties(delivery_mode=2),
            mandatory=True,
        )


def test_poison_message_is_dead_lettered_once(fake):
    payment.start_consuming(fake)
    fake.basic_publish(
        exchange="orders", routing_key="order.new", body=POISON_BODY,
        properties=BasicProperties(delivery_mode=2),
    )
    assert fake.drain(limit=5) == 1
    assert fake.queue_depth("orders.dead") == 1
    assert fake.queue_depth("payment") == 0


def test_parse_order_rejects_poison():
    for bad in (
        b"not json",
        b"[]",
        b'{"customer": "X"}',
        b'{"order_id": "O1", "customer": "X", "items": [], "total": 5}',
        b'{"order_id": "O1", "customer": "X", "items": ["a"], "total": -5}',
    ):
        with pytest.raises(PoisonMessage):
            parse_order(bad)
    assert parse_order(json.dumps(GOOD_ORDER).encode())["order_id"] == "ORD-1001"


def test_flaky_order_retries_then_dead_letters(fake):
    payment.start_consuming(fake)
    publish_order(fake, FLAKY_ORDER)
    assert fake.drain(limit=10) == 1
    assert fake.queue_depth("orders.retry") == 1
    fake.advance_time(5000)
    assert fake.queue_depth("payment") == 1
    for _ in range(2):
        assert fake.drain(limit=10) == 1
        fake.advance_time(5000)
    assert fake.drain(limit=10) == 1
    assert fake.queue_depth("orders.dead") == 1
    assert fake.queue_depth("orders.retry") == 0


def test_retry_delay_grows_with_attempt():
    assert retry.retry_delay_ms(0) >= 5000
    assert retry.retry_delay_ms(1) >= retry.retry_delay_ms(0)
    assert retry.retry_delay_ms(2) >= retry.retry_delay_ms(1)


def test_restart_keeps_durable_persistent_and_drops_the_rest(fake):
    publish_order(fake, GOOD_ORDER)
    fake.basic_publish(
        exchange="orders", routing_key="order.new",
        body=json.dumps(GOOD_ORDER).encode(),
        properties=BasicProperties(delivery_mode=1),
    )
    assert fake.queue_depth("payment") == 2
    fake.restart()
    assert "payment" in fake.queues
    assert fake.queue_depth("payment") == 1


def test_health_and_root(client):
    assert client.get("/health").json() == {"status": "ok", "version": "1.0.0"}
    root = client.get("/").json()
    assert root["name"] == "SwiftParcel Orders API"
    assert root["docs"] == "/docs"


def test_docs_load(client):
    resp = client.get("/docs")
    assert resp.status_code == 200
    assert "swagger" in resp.text.lower()


def test_list_orders_has_the_seed(client):
    orders = client.get("/orders").json()
    assert len(orders) == 8
    assert orders[0]["order_id"] == "ORD-1001"


def test_get_order_and_missing_order_envelope(client):
    resp = client.get("/orders/ORD-1001")
    assert resp.status_code == 200
    assert resp.json()["customer"] == "Ada Lovelace"
    resp = client.get("/orders/ORD-9999")
    assert resp.status_code == 404
    assert resp.json() == {
        "error": {"code": "not_found", "message": "Order not found"}
    }


def test_create_order_publishes_and_returns_201(client, fake):
    resp = client.post(
        "/orders",
        json={"customer": "Test Person", "items": ["Widget"], "total": 12.5},
    )
    assert resp.status_code == 201
    assert resp.json()["order_id"] == "ORD-1009"
    assert fake.queue_depth("payment") == 1
    method, properties, body = fake.basic_get("payment", auto_ack=True)
    assert properties.delivery_mode == 2
    assert json.loads(body)["order_id"] == "ORD-1009"


def test_create_order_validation(client):
    for bad in (
        {"customer": "X", "items": [], "total": 5},
        {"customer": "X", "items": ["a"], "total": -1},
        {"customer": "", "items": ["a"], "total": 5},
        {"customer": "X", "items": ["a"]},
    ):
        assert client.post("/orders", json=bad).status_code == 422


def test_unknown_route_uses_envelope(client):
    resp = client.get("/v1/nope")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"


def test_publisher_confirms_are_on(fake):
    assert fake.confirms is False
    broker.channel_for(fake)
    assert fake.confirms is True
