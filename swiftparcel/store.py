#!/usr/bin/env python3
"""Orders: the data the pipeline carries.

An order is a plain dict — the same shape in the seed file, on
the wire as JSON, and in the store. The API owns the store of
orders it created; the workers read the orders out of the
messages they consume. Nothing here needs a database: the store
is in memory and the seed file reloads on every start.
"""

import json
from pathlib import Path

REQUIRED_FIELDS = ("order_id", "customer", "items", "total")


class PoisonMessage(Exception):
    """A message that can never be a valid order.

    Retrying it would fail the same way forever, so the workers
    dead-letter it instead of requeueing it.
    """


class TransientError(Exception):
    """A failure that might succeed if tried again later.

    The payment provider timing out, the warehouse API being
    briefly unreachable — the kind of failure a retry is for.
    """


class Store:
    """An in-memory store of orders, keyed by order id."""

    def __init__(self):
        self.orders: dict[str, dict] = {}
        self.notifications: list[dict] = []

    def add(self, order: dict) -> None:
        self.orders[order["order_id"]] = dict(order)

    def get(self, order_id: str) -> dict | None:
        return self.orders.get(order_id)

    def set_status(self, order_id: str, status: str) -> None:
        if order_id in self.orders:
            self.orders[order_id]["status"] = status

    def all(self) -> list[dict]:
        return [dict(order) for order in self.orders.values()]

    def notify(self, order_id: str, message: str) -> None:
        self.notifications.append({"order_id": order_id, "message": message})


STORE = Store()


def parse_order(body: bytes) -> dict:
    """Parse a message body into an order, or raise PoisonMessage."""
    try:
        order = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise PoisonMessage(f"message is not valid JSON: {exc}") from exc
    if not isinstance(order, dict):
        raise PoisonMessage("message is not a JSON object")
    missing = [field for field in REQUIRED_FIELDS if field not in order]
    if missing:
        raise PoisonMessage(f"order is missing fields: {', '.join(missing)}")
    if not isinstance(order["items"], list) or not order["items"]:
        raise PoisonMessage("order has no items")
    if not isinstance(order["total"], (int, float)) or order["total"] <= 0:
        raise PoisonMessage("order total must be a positive number")
    return order


def load_seed(store: Store | None = None) -> Store:
    """Load the seed orders from data/seed.json into a store."""
    store = store if store is not None else STORE
    path = Path(__file__).resolve().parent.parent / "data" / "seed.json"
    for order in json.loads(path.read_text(encoding="utf-8")):
        store.add(order)
    return store
