# Lab 02 — Exchanges and routing

A producer never sends a message to a queue. It sends it to
an exchange, with a routing key — and the exchange decides
which queues get a copy.

## Goal

Route an order through the `orders` topic exchange, and prove
that a message with a key nothing is bound to does not
vanish silently.

## The concept, in plain language

The topology lives in `swiftparcel/topology.py`:

- The `orders` exchange is a **topic** exchange. Queues bind
  to it with a routing key, and a message is copied to every
  queue whose binding matches the message's key. `*` matches
  one word, `#` matches any number of words.
- The `orders.dlx` exchange is a **fanout** exchange: every
  message published to it goes to every queue bound to it.
  Fanout ignores routing keys entirely.
- The `orders.retry` exchange is a topic exchange that feeds
  the retry queue (Lab 05).

The bindings are the pipeline:

| Routing key | Queue |
| --- | --- |
| `order.new` | `payment` |
| `order.paid` | `packing` |
| `order.packed` | `dispatch` |
| `order.dispatched` | `notify` |

Two safety nets catch messages that match nothing:

- The `orders` exchange declares `orders.dlx` as its
  **alternate exchange**. A message with no matching binding
  is published to the alternate instead of being dropped, so
  it lands in `orders.dead` where it can be seen.
- The API publishes with `mandatory=True`. A mandatory
  publish to an exchange with no alternate and no matching
  binding fails loudly — the publisher gets the message back
  — instead of the message vanishing.

## Break it

```bash
python labs/02-exchanges-routing/break_it.py
```

The script changes one thing in `swiftparcel/topology.py`:
the payment queue binds with routing key `order.created`
instead of `order.new`. The API still publishes `order.new`,
so every new order matches no binding.

Restart the stack and post an order:

```bash
docker compose up -d
curl -X POST http://127.0.0.1:8000/orders \
  -H 'Content-Type: application/json' \
  -d '{"customer": "Lost Order", "items": ["Widget"], "total": 12.5}'
```

Nothing happens. No worker logs, no error, no order. Open
the management UI: the `orders.dead` queue has one message,
and `payment` has none. The alternate exchange caught the
order — that is the safety net working — but the pipeline is
still broken, because the binding is wrong.

Now imagine the same mistake without the alternate exchange:
the order would have vanished with no trace anywhere. That is
the failure this lab exists to prevent.

## Fix it

Open `swiftparcel/topology.py` and find the payment binding.
Put the key back:

```python
channel.queue_bind(
    queue=PAYMENT_QUEUE, exchange=ORDERS_EXCHANGE, routing_key="order.new"
)
```

Restart the stack and post another order: it reaches
`payment`, and the management UI shows it flowing through
the four stages.

## Check your work

```bash
python labs/02-exchanges-routing/verify.py
```

The checks: `order.new` reaches the payment queue; a message
with a key nothing matches lands in the dead-letter queue;
the exchange declares its alternate; and a mandatory publish
with no route at all raises instead of vanishing. If you get
stuck, `python labs/02-exchanges-routing/fix_it.py` applies
the fix for you.

## What you learned

- Producers publish to exchanges, never to queues.
- Topic exchanges route by pattern; fanout copies to
  everything bound.
- A binding key is a contract: change one side and the
  message goes nowhere.
- An alternate exchange turns a silent loss into a visible
  dead letter; `mandatory=True` turns it into an error.
