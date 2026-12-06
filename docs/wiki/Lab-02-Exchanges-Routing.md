# Lab 02 — Exchanges and routing

A producer never sends a message to a queue. It sends it to
an exchange, with a routing key — and the exchange decides
which queues get a copy.

## The concept

The topology lives in `swiftparcel/topology.py`. The `orders`
exchange is a **topic** exchange: queues bind to it with a
routing key, and a message is copied to every queue whose
binding matches. `*` matches one word, `#` matches any
number of words. The `orders.dlx` exchange is a **fanout**
exchange: every message published to it goes to every queue
bound to it.

| Routing key | Queue |
| --- | --- |
| `order.new` | `payment` |
| `order.paid` | `packing` |
| `order.packed` | `dispatch` |
| `order.dispatched` | `notify` |

Two safety nets catch messages that match nothing. The
`orders` exchange declares `orders.dlx` as its **alternate
exchange**, so a message with no matching binding is
published to the alternate and lands in `orders.dead`. And
the API publishes with `mandatory=True`, so a mandatory
publish to an exchange with no alternate and no matching
binding fails loudly instead of vanishing.

## Break it

```bash
python labs/02-exchanges-routing/break_it.py
```

The script changes one thing in `swiftparcel/topology.py`:
the payment queue binds with routing key `order.created`
instead of `order.new`. Restart the stack and post an order:
nothing happens, no worker logs, no error — and the
management UI shows the order in `orders.dead`. The alternate
exchange caught it. Without the alternate exchange, the
order would have vanished with no trace anywhere.

## Fix it

Open `swiftparcel/topology.py` and find the payment binding.
Put the key back: `routing_key="order.new"`. Restart the
stack and post another order: it reaches `payment` and flows
through the four stages.

## Check your work

```bash
python labs/02-exchanges-routing/verify.py
```

The checks: `order.new` reaches the payment queue; a message
with a key nothing matches lands in the dead-letter queue;
the exchange declares its alternate; and a mandatory publish
with no route at all raises instead of vanishing.

Next: [Lab 03 — Acknowledgements](Lab-03-Acknowledgements)
