#!/usr/bin/env python3
"""The SwiftParcel topology: exchanges, queues, and bindings.

One topic exchange carries the order pipeline; a fanout exchange
collects dead letters; a second topic exchange holds messages
that are waiting out a retry delay.

    orders (topic)
        order.new        -> payment
        order.paid       -> packing
        order.packed     -> dispatch
        order.dispatched -> notify
    orders.retry (topic)
        #                -> orders.retry queue (TTL 5s, dead-letters
        #                     back to `orders` with the original
        #                     routing key, so the message rejoins
        #                     the pipeline at the right stage)
    orders.dlx (fanout)
        *                -> orders.dead

Every work queue is durable and dead-letters to `orders.dlx`.
The payment queue is a quorum queue: payment is the one stage
where losing a message means losing money, so it gets the
strongest guarantee the broker offers. The `orders` exchange
declares `orders.dlx` as its alternate exchange, so a message
that matches no binding lands in the dead-letter queue instead
of vanishing silently.
"""

ORDERS_EXCHANGE = "orders"
DLX_EXCHANGE = "orders.dlx"
RETRY_EXCHANGE = "orders.retry"

PAYMENT_QUEUE = "payment"
PACKING_QUEUE = "packing"
DISPATCH_QUEUE = "dispatch"
NOTIFY_QUEUE = "notify"
RETRY_QUEUE = "orders.retry"
DEAD_QUEUE = "orders.dead"

RETRY_TTL_MS = 5000

PAYMENT_QUEUE_ARGS = {
    "x-dead-letter-exchange": DLX_EXCHANGE,
    "x-queue-type": "quorum",
}

WORK_QUEUE_ARGS = {
    "x-dead-letter-exchange": DLX_EXCHANGE,
}

RETRY_QUEUE_ARGS = {
    "x-message-ttl": RETRY_TTL_MS,
    "x-dead-letter-exchange": ORDERS_EXCHANGE,
}


def declare_topology(channel) -> None:
    """Declare every exchange, queue, and binding on a channel.

    Works on a real pika channel and on the FakeBroker — both
    speak the same calls. Declarations are idempotent: running
    this twice changes nothing.
    """
    channel.exchange_declare(
        exchange=ORDERS_EXCHANGE,
        exchange_type="topic",
        durable=True,
        arguments={"alternate-exchange": DLX_EXCHANGE},
    )
    channel.exchange_declare(
        exchange=DLX_EXCHANGE, exchange_type="fanout", durable=True
    )
    channel.exchange_declare(
        exchange=RETRY_EXCHANGE, exchange_type="topic", durable=True
    )

    channel.queue_declare(
        queue=PAYMENT_QUEUE,
        durable=True,
        arguments=PAYMENT_QUEUE_ARGS,
    )
    for queue in (PACKING_QUEUE, DISPATCH_QUEUE, NOTIFY_QUEUE):
        channel.queue_declare(
            queue=queue,
            durable=True,
            arguments=WORK_QUEUE_ARGS,
        )
    channel.queue_declare(
        queue=RETRY_QUEUE,
        durable=True,
        arguments=RETRY_QUEUE_ARGS,
    )
    channel.queue_declare(queue=DEAD_QUEUE, durable=True)

    channel.queue_bind(
        queue=PAYMENT_QUEUE, exchange=ORDERS_EXCHANGE, routing_key="order.new"
    )
    channel.queue_bind(
        queue=PACKING_QUEUE, exchange=ORDERS_EXCHANGE, routing_key="order.paid"
    )
    channel.queue_bind(
        queue=DISPATCH_QUEUE, exchange=ORDERS_EXCHANGE, routing_key="order.packed"
    )
    channel.queue_bind(
        queue=NOTIFY_QUEUE, exchange=ORDERS_EXCHANGE, routing_key="order.dispatched"
    )
    channel.queue_bind(
        queue=RETRY_QUEUE, exchange=RETRY_EXCHANGE, routing_key="#"
    )
    channel.queue_bind(queue=DEAD_QUEUE, exchange=DLX_EXCHANGE, routing_key="")
