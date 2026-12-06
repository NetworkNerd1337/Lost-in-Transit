# Lab 06 — Durability and scale

Everything so far assumed the broker stays up. It will not.
This lab is about what survives a restart — and what a
second consumer does to your ordering.

## The concept

Durability is three promises, and all three must hold:

1. **The queue is durable.** Declared with `durable=True`.
   A non-durable queue is gone when the broker restarts, and
   its messages go with it.
2. **The message is persistent.** Published with
   `delivery_mode=2`. A transient message in a durable queue
   is still dropped on restart.
3. **The publisher waits for confirmation.** The channel is
   opened with `confirm_delivery()` (in
   `swiftparcel/broker.py`, `channel_for`), so a publish that
   returns True was accepted by the broker.

The payment queue gets one promise more: it is a **quorum
queue** (`x-queue-type: quorum`). Quorum queues replicate
their contents across the broker's nodes, so a single node's
failure does not lose the queue. Payment is the one stage
where a lost message is lost money.

Scale, briefly: a second payment worker is a **competing
consumer** — two workers on the same queue, each taking
messages as they are ready. Throughput doubles, and ordering
breaks: with two consumers, nothing promises that order 1002
is charged before order 1003. That is the trade, and it is
why prefetch matters — with prefetch 1, a slow worker cannot
hoard messages the fast one could be handling.

```bash
docker compose up -d --scale payment=2
```

## Break it

```bash
python labs/06-durability-scale/break_it.py
```

The script changes four things: the payment queue is no
longer durable and no longer a quorum queue, the API
publishes transient messages, and publisher confirms are off.
Restart the stack, post an order, and restart the broker:

```bash
docker compose up -d
curl -X POST http://127.0.0.1:8000/orders \
  -H 'Content-Type: application/json' \
  -d '{"customer": "Gone Order", "items": ["Widget"], "total": 12.5}'
docker compose restart rabbitmq
```

Wait for the broker to come back up, then look at the
queues: `payment` is gone entirely, and the order with it.
The API answered 201 — it believed the order was accepted —
and the broker has no record of it.

## Fix it

Three files, four lines: `swiftparcel/topology.py` (the
payment queue is `durable=True` again, and
`PAYMENT_QUEUE_ARGS` gets `"x-queue-type": "quorum"` back),
`swiftparcel/api.py` (the publish uses `delivery_mode=2`
again), and `swiftparcel/broker.py` (`channel_for` calls
`channel.confirm_delivery()` again). Restart the stack, post
an order, restart the broker: the queue is still there, the
message is still in it.

## Check your work

```bash
python labs/06-durability-scale/verify.py
```

The checks: the payment queue is durable and a quorum queue;
every work queue is durable; publisher confirms are on; an
order published through the API is persistent; and both the
queue and the message survive a broker restart.

Next: [Capstone — Black Friday](Capstone-Black-Friday)
