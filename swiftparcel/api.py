#!/usr/bin/env python3
"""The SwiftParcel order API: the producer at the front of the
pipeline.

`POST /orders` takes an order, stores it, and publishes
`order.new` to the `orders` exchange — mandatory, persistent,
with publisher confirms on. If the broker is unreachable the
endpoint answers 503 instead of pretending the order was
accepted: an order the pipeline never saw is worse than an
error the customer can retry.

Reads (`GET /orders`, `GET /orders/{id}`) come from the store
and never touch the broker. Errors use one envelope, everywhere:

    {"error": {"code": "not_found", "message": "Order not found"}}

`create_app()` takes an optional broker and store so the tests
and the lab verify scripts can run the API against the
FakeBroker without a live RabbitMQ.
"""

import json

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pika import BasicProperties
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import broker, topology
from .store import STORE, Store, load_seed

VERSION = "1.0.0"


class OrderCreate(BaseModel):
    customer: str = Field(min_length=1)
    items: list[str] = Field(min_length=1)
    total: float = Field(gt=0)


def _envelope(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code, content={"error": {"code": code, "message": message}}
    )


def create_app(broker_source=None, store: Store | None = None) -> FastAPI:
    app = FastAPI(title="SwiftParcel Orders API")
    app.state.store = store if store is not None else Store()
    app.state.broker_source = broker_source
    app.state.channel = None
    if store is None:
        load_seed(app.state.store)

    # Unmatched routes raise Starlette's HTTPException, while
    # routes raise FastAPI's subclass. Register the handler for
    # both, or unmatched paths bypass the envelope.
    @app.exception_handler(HTTPException)
    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        code = "not_found" if exc.status_code == 404 else "error"
        return _envelope(exc.status_code, code, str(exc.detail))

    @app.get("/")
    def root() -> dict:
        return {"name": "SwiftParcel Orders API", "docs": "/docs"}

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": VERSION}

    @app.get("/orders")
    def list_orders() -> list[dict]:
        return app.state.store.all()

    @app.get("/orders/{order_id}")
    def get_order(order_id: str) -> dict:
        order = app.state.store.get(order_id)
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found")
        return order

    @app.post("/orders", status_code=201)
    def create_order(payload: OrderCreate) -> dict:
        store = app.state.store
        order_id = f"ORD-{1000 + len(store.orders) + 1}"
        order = {
            "order_id": order_id,
            "customer": payload.customer,
            "items": payload.items,
            "total": payload.total,
            "status": "received",
        }
        channel = _channel(app)
        if channel is None:
            return _envelope(
                503, "broker_unavailable", "The message broker is unreachable"
            )
        try:
            channel.basic_publish(
                exchange=topology.ORDERS_EXCHANGE,
                routing_key="order.new",
                body=json.dumps(order).encode("utf-8"),
                properties=BasicProperties(
                    delivery_mode=2, content_type="application/json"
                ),
                mandatory=True,
            )
        except broker.UnroutableError:
            return _envelope(
                503, "broker_unavailable", "The order could not be routed"
            )
        store.add(order)
        return order

    return app


def _channel(app):
    """The publish channel, opened lazily on first use.

    Returns None when the broker cannot be reached, so the API
    can answer 503 instead of crashing.
    """
    if app.state.channel is not None:
        return app.state.channel
    source = app.state.broker_source
    try:
        if source is None:
            connection = broker.connect()
            app.state.channel = broker.channel_for(connection)
        else:
            app.state.channel = broker.channel_for(source)
    except Exception:
        return None
    return app.state.channel


app = create_app()
